// Pure helpers that turn a run and its events into what the monitor screen shows.

export const ACTIVE_STATUSES = ['planning', 'running', 'awaiting_approval'];
export const TERMINAL_STATUSES = ['completed', 'failed', 'stopped', 'cancelled'];
export const isActive = (status) => ACTIVE_STATUSES.includes(status);

/** How each backend event type is presented: a label, a tone (maps to a color) and an icon name. */
export const EVENT_META = {
  RUN_CREATED: { label: 'Run created', tone: 'neutral', icon: 'play' },
  CONTEXT_LOADED: { label: 'Context loaded', tone: 'neutral', icon: 'database' },
  PLANNING_STARTED: { label: 'Planning started', tone: 'info', icon: 'list' },
  PLAN_GENERATED: { label: 'Plan generated', tone: 'ok', icon: 'list' },
  ARCHITECTURE_INSPECTED: { label: 'Architecture inspected', tone: 'neutral', icon: 'layers' },
  REVIEW_REQUIRED: { label: 'Review required', tone: 'warn', icon: 'shield' },
  APPROVAL_GRANTED: { label: 'Approved', tone: 'ok', icon: 'check' },
  APPROVAL_REJECTED: { label: 'Rejected', tone: 'bad', icon: 'ban' },
  CHANGES_REQUESTED: { label: 'Changes requested', tone: 'warn', icon: 'message' },
  TASK_STARTED: { label: 'Task started', tone: 'info', icon: 'play' },
  TASK_COMPLETED: { label: 'Task completed', tone: 'ok', icon: 'check' },
  CODING_STARTED: { label: 'Coding', tone: 'info', icon: 'code' },
  CODING_COMPLETED: { label: 'Code prepared', tone: 'ok', icon: 'code' },
  CODING_FAILED: { label: 'Coding failed', tone: 'bad', icon: 'alert' },
  FILE_CREATED: { label: 'File created', tone: 'ok', icon: 'file-plus' },
  FILE_MODIFIED: { label: 'File modified', tone: 'info', icon: 'file' },
  EXECUTION_STARTED: { label: 'Executing in sandbox', tone: 'info', icon: 'terminal' },
  EXECUTION_COMPLETED: { label: 'Execution finished', tone: 'neutral', icon: 'terminal' },
  TEST_STARTED: { label: 'Tests started', tone: 'info', icon: 'flask' },
  TEST_PASSED: { label: 'Tests passed', tone: 'ok', icon: 'check' },
  TEST_FAILED: { label: 'Tests failed', tone: 'bad', icon: 'alert' },
  DEBUGGING_STARTED: { label: 'Debugging', tone: 'warn', icon: 'bug' },
  DEBUGGING_COMPLETED: { label: 'Diagnosis ready', tone: 'warn', icon: 'bug' },
  RETRY_STARTED: { label: 'Retrying', tone: 'warn', icon: 'retry' },
  REVIEW_STARTED: { label: 'Reviewing result', tone: 'info', icon: 'check' },
  RUN_COMPLETED: { label: 'Run completed', tone: 'ok', icon: 'check' },
  agent_transition: { label: 'Update', tone: 'neutral', icon: 'dot' },
  RUN_FAILED: { label: 'Run failed', tone: 'bad', icon: 'alert' },
  RUN_INTERRUPTED: { label: 'Run interrupted', tone: 'bad', icon: 'alert' },
};

export const eventMeta = (type) => EVENT_META[type] || { label: type || 'Event', tone: 'neutral', icon: 'dot' };

const timeOf = (event) => new Date(event.created_at).getTime() || 0;

/** Add new events to the list, ignoring any whose id is already present, keeping time order. */
export function mergeEvents(current, incoming) {
  const seen = new Set(current.map((event) => event.id));
  const fresh = [];
  for (const event of incoming) {
    if (!event || !event.id || seen.has(event.id)) continue;
    seen.add(event.id);
    fresh.push(event);
  }
  if (!fresh.length) return current;
  return [...current, ...fresh].sort((a, b) => timeOf(a) - timeOf(b));
}

const lastIndex = (events, predicate) => {
  for (let index = events.length - 1; index >= 0; index -= 1) if (predicate(events[index])) return index;
  return -1;
};

/**
 * The agent pipeline as a list of stages with a state each:
 * pending | running | waiting | done | failed | retrying | skipped.
 * Planning stages only look at events since the last "changes requested"; coding stages only look at
 * the latest attempt of the current task.
 */
export function deriveStages(run, events) {
  const status = run?.status;
  const replanFrom = lastIndex(events, (event) => event.event_type === 'CHANGES_REQUESTED') + 1;
  const planning = events.slice(replanFrom);
  const attemptFrom = Math.max(0, lastIndex(events, (event) => event.event_type === 'TASK_STARTED' || event.event_type === 'RETRY_STARTED'));
  const attempt = events.slice(attemptFrom);
  const hasIn = (list, type) => list.some((event) => event.event_type === type);
  const failed = status === 'failed';

  const stage = (id, label, agent, state, detail) => ({ id, label, agent, state, detail });
  const stages = [];

  // Planner
  let planner = 'pending';
  if (hasIn(planning, 'PLAN_GENERATED')) planner = 'done';
  else if (failed) planner = 'failed';
  else if (status === 'planning') planner = 'running';
  stages.push(stage('planner', 'Planner', 'planner', planner, 'Breaks the requirement into tasks'));

  // Architect
  let architect = 'pending';
  if (hasIn(planning, 'ARCHITECTURE_INSPECTED')) architect = 'done';
  else if (planner === 'done' && status === 'planning') architect = 'running';
  else if (failed && planner === 'done') architect = 'failed';
  stages.push(stage('architect', 'Architect', 'architect', architect, 'Inspects repository structure'));

  // Human approval
  let approval = 'pending';
  const granted = hasIn(events, 'APPROVAL_GRANTED');
  if (status === 'awaiting_approval') approval = 'waiting';
  else if (granted) approval = 'done';
  else if (status === 'stopped' || hasIn(events, 'APPROVAL_REJECTED')) approval = 'failed';
  stages.push(stage('approval', 'Approval', 'human', approval, 'A human approves the plan'));

  const executing = granted;
  const coding = (type) => hasIn(attempt, type);

  // Coder
  let coder = 'pending';
  if (executing) {
    if (coding('CODING_FAILED') && !coding('CODING_COMPLETED')) coder = 'failed';
    else if (coding('CODING_COMPLETED')) coder = 'done';
    else if (coding('CODING_STARTED') || coding('TASK_STARTED')) coder = 'running';
  }
  stages.push(stage('coder', 'Coder', 'coder', coder, 'Writes a patch for the task'));

  // Executor
  let executor = 'pending';
  if (executing && coder !== 'failed') {
    const done = [...attempt].reverse().find((event) => event.event_type === 'EXECUTION_COMPLETED' && !event.payload?.revert);
    if (done) executor = done.payload?.execution?.exit_code === 0 ? 'done' : 'failed';
    else if (coding('EXECUTION_STARTED')) executor = 'running';
  }
  stages.push(stage('executor', 'Executor', 'executor', executor, 'Applies the patch in Docker'));

  // Validator
  let validator = 'pending';
  if (executing) {
    if (coding('TEST_PASSED')) validator = 'done';
    else if (coding('TEST_FAILED')) validator = 'failed';
    else if (coding('TEST_STARTED')) validator = 'validating';
  }
  stages.push(stage('validator', 'Validator', 'validator', validator === 'validating' ? 'running' : validator, 'Runs tests and builds'));

  // Debugger: only active when something failed
  let debuggerState = 'pending';
  const lastEvent = events[events.length - 1];
  if (executing) {
    if (lastEvent?.event_type === 'RETRY_STARTED') debuggerState = 'retrying';
    else if (hasIn(attempt, 'DEBUGGING_STARTED') && !hasIn(attempt, 'DEBUGGING_COMPLETED')) debuggerState = 'running';
    else if (hasIn(attempt, 'DEBUGGING_COMPLETED')) debuggerState = failed ? 'failed' : 'done';
    // An earlier attempt failed and was fixed: the debugger did its job even though this attempt was clean.
    else if (hasIn(events, 'DEBUGGING_COMPLETED')) debuggerState = 'done';
    else if (validator === 'done' || status === 'completed') debuggerState = 'skipped';
  }
  stages.push(stage('debugger', 'Debugger', 'debugger', debuggerState, 'Diagnoses failures and retries (bounded)'));

  // Reviewer
  let reviewer = 'pending';
  if (status === 'completed' || hasIn(events, 'RUN_COMPLETED')) reviewer = 'done';
  else if (run?.current_agent === 'reviewer' && status === 'running') reviewer = 'running';
  stages.push(stage('reviewer', 'Reviewer', 'reviewer', reviewer, 'Summarises the result'));

  // A failed run with no failed stage still needs to show where it stopped.
  if (failed && !stages.some((item) => item.state === 'failed')) {
    const current = stages.find((item) => item.agent === run?.current_agent) || stages.find((item) => item.state === 'running');
    if (current) current.state = 'failed';
  }
  return stages;
}

/** Task completion numbers for a progress bar. */
export function taskProgress(run) {
  const tasks = run?.tasks || [];
  const done = tasks.filter((task) => task.status === 'passed').length;
  return { done, total: tasks.length, percent: tasks.length ? Math.round((done / tasks.length) * 100) : 0 };
}

/** Group validation results by task for the validation tab. */
export function validationsByTask(run) {
  const groups = {};
  for (const record of run?.validations || []) (groups[record.task_id] ||= []).push(record);
  return groups;
}
