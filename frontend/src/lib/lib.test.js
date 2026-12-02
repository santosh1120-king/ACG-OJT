import { describe, expect, it } from 'vitest';
import { deriveStages, mergeEvents, taskProgress, eventMeta } from './workflow';
import { parseUnifiedDiff } from './diff';
import { languageOf, tokenize } from './highlight';
import { errorMessage, greeting, timeAgo, truncate, formatBytes } from './format';

let counter = 0;
const ev = (event_type, extra = {}) => ({ id: `e${++counter}`, event_type, created_at: new Date(1700000000000 + counter * 1000).toISOString(), payload: {}, ...extra });
const states = (stages) => Object.fromEntries(stages.map((stage) => [stage.id, stage.state]));

describe('mergeEvents', () => {
  it('ignores duplicates by id and keeps time order', () => {
    const a = ev('RUN_CREATED');
    const b = ev('PLAN_GENERATED');
    const merged = mergeEvents(mergeEvents([], [b]), [a, b, a]);
    expect(merged.map((event) => event.id)).toEqual([a.id, b.id]);
  });

  it('returns the same array when nothing is new (no needless re-render)', () => {
    const list = [ev('RUN_CREATED')];
    expect(mergeEvents(list, [list[0]])).toBe(list);
  });
});

describe('deriveStages', () => {
  it('shows planning in progress', () => {
    const stages = states(deriveStages({ status: 'planning' }, [ev('RUN_CREATED'), ev('PLANNING_STARTED')]));
    expect(stages).toMatchObject({ planner: 'running', architect: 'pending', approval: 'pending' });
  });

  it('shows the approval gate as waiting', () => {
    const events = [ev('PLAN_GENERATED'), ev('ARCHITECTURE_INSPECTED'), ev('REVIEW_REQUIRED')];
    expect(states(deriveStages({ status: 'awaiting_approval' }, events))).toMatchObject({ planner: 'done', architect: 'done', approval: 'waiting', coder: 'pending' });
  });

  it('follows the latest attempt through coder, executor and validator', () => {
    const events = [ev('PLAN_GENERATED'), ev('ARCHITECTURE_INSPECTED'), ev('APPROVAL_GRANTED'), ev('TASK_STARTED'), ev('CODING_STARTED'), ev('CODING_COMPLETED'),
      ev('EXECUTION_STARTED'), ev('EXECUTION_COMPLETED', { payload: { execution: { exit_code: 0 } } }), ev('TEST_STARTED')];
    expect(states(deriveStages({ status: 'running' }, events))).toMatchObject({ approval: 'done', coder: 'done', executor: 'done', validator: 'running' });
  });

  it('marks a failed test and a retry, then resets the attempt', () => {
    const base = [ev('APPROVAL_GRANTED'), ev('TASK_STARTED'), ev('CODING_COMPLETED'), ev('TEST_FAILED'), ev('DEBUGGING_STARTED'), ev('DEBUGGING_COMPLETED'), ev('RETRY_STARTED')];
    const stages = states(deriveStages({ status: 'running' }, base));
    expect(stages.debugger).toBe('retrying');
    // The new attempt starts clean: the previous failure no longer colors the validator.
    expect(stages.validator).toBe('pending');
    expect(stages.coder).toBe('pending');
  });

  it('a rejected plan shows approval as failed and never reaches execution', () => {
    const stages = states(deriveStages({ status: 'stopped' }, [ev('PLAN_GENERATED'), ev('APPROVAL_REJECTED')]));
    expect(stages.approval).toBe('failed');
    expect(stages.coder).toBe('pending');
  });

  it('requested changes send planning back to running', () => {
    const events = [ev('PLAN_GENERATED'), ev('ARCHITECTURE_INSPECTED'), ev('CHANGES_REQUESTED')];
    expect(states(deriveStages({ status: 'planning' }, events))).toMatchObject({ planner: 'running', architect: 'pending' });
  });

  it('a completed run shows the reviewer done and the debugger skipped', () => {
    const events = [ev('APPROVAL_GRANTED'), ev('TASK_STARTED'), ev('TEST_PASSED'), ev('RUN_COMPLETED')];
    expect(states(deriveStages({ status: 'completed' }, events))).toMatchObject({ reviewer: 'done', debugger: 'skipped' });
  });

  it('a run that needed a retry shows the debugger as done, not "not needed"', () => {
    const events = [ev('APPROVAL_GRANTED'), ev('TASK_STARTED'), ev('TEST_FAILED'), ev('DEBUGGING_STARTED'), ev('DEBUGGING_COMPLETED'), ev('RETRY_STARTED'),
      ev('CODING_COMPLETED'), ev('TEST_PASSED'), ev('RUN_COMPLETED')];
    expect(states(deriveStages({ status: 'completed' }, events))).toMatchObject({ debugger: 'done', validator: 'done', reviewer: 'done' });
  });

  it('a failed run always marks some stage failed', () => {
    const stages = deriveStages({ status: 'failed', current_agent: 'executor' }, [ev('APPROVAL_GRANTED'), ev('TASK_STARTED'), ev('CODING_COMPLETED'), ev('EXECUTION_STARTED')]);
    expect(stages.some((stage) => stage.state === 'failed')).toBe(true);
  });
});

describe('taskProgress', () => {
  it('counts passed tasks and handles empty plans', () => {
    expect(taskProgress({ tasks: [{ status: 'passed' }, { status: 'pending' }] })).toEqual({ done: 1, total: 2, percent: 50 });
    expect(taskProgress({ tasks: [] }).percent).toBe(0);
    expect(taskProgress(null).total).toBe(0);
  });
});

describe('eventMeta', () => {
  it('has a label for every event the backend emits and a safe fallback', () => {
    for (const type of ['RUN_CREATED', 'PLAN_GENERATED', 'TASK_STARTED', 'FILE_CREATED', 'TEST_FAILED', 'RETRY_STARTED', 'RUN_FAILED', 'APPROVAL_GRANTED', 'APPROVAL_REJECTED', 'REVIEW_REQUIRED']) {
      expect(eventMeta(type).label).not.toBe(type);
    }
    expect(eventMeta('SOMETHING_NEW').label).toBe('SOMETHING_NEW');
  });
});

describe('parseUnifiedDiff', () => {
  const text = [
    'diff --git a/app.py b/app.py', '--- a/app.py', '+++ b/app.py', '@@ -1,3 +1,3 @@', ' keep', '-old', '+new', ' tail',
    'diff --git a/new.py b/new.py', 'new file mode 100644', '--- /dev/null', '+++ b/new.py', '@@ -0,0 +1,2 @@', '+a', '+b', '',
  ].join('\n');

  it('parses files, counts and line numbers', () => {
    const [first, second] = parseUnifiedDiff(text);
    expect(first).toMatchObject({ path: 'app.py', change: 'modified', additions: 1, deletions: 1 });
    expect(first.hunks[0].lines.map((line) => line.type)).toEqual(['ctx', 'del', 'add', 'ctx']);
    expect(first.hunks[0].lines[2]).toMatchObject({ newNo: 2, text: 'new' });
    expect(second).toMatchObject({ path: 'new.py', change: 'created', additions: 2 });
  });

  it('returns nothing for empty or non-diff text', () => {
    expect(parseUnifiedDiff('')).toEqual([]);
    expect(parseUnifiedDiff('hello world')).toEqual([]);
  });
});

describe('tokenize', () => {
  it('finds comments, strings, numbers and keywords without losing text', () => {
    const code = "const x = 42; // note\nlet s = 'hi';";
    const tokens = tokenize(code, 'js');
    expect(tokens.map((token) => token.text).join('')).toBe(code);
    const types = Object.fromEntries(tokens.filter((token) => token.type).map((token) => [token.text, token.type]));
    expect(types).toMatchObject({ const: 'keyword', 42: 'number', '// note': 'comment', "'hi'": 'string', let: 'keyword' });
  });

  it('handles python triple-quoted strings spanning lines and never throws on unterminated input', () => {
    const code = 'def f():\n    """doc\n    more"""\n    return "oops';
    expect(tokenize(code, 'python').map((token) => token.text).join('')).toBe(code);
    expect(() => tokenize('"unterminated', 'js')).not.toThrow();
  });

  it('picks a language from the file name', () => {
    expect(languageOf('src/App.jsx')).toBe('js');
    expect(languageOf('a/b/main.py')).toBe('python');
    expect(languageOf('Dockerfile')).toBe('shell');
    expect(languageOf('README')).toBe('plain');
  });
});

describe('format helpers', () => {
  it('timeAgo', () => {
    const now = 1_700_000_000_000;
    expect(timeAgo(new Date(now - 5000).toISOString(), now)).toBe('just now');
    expect(timeAgo(new Date(now - 5 * 60000).toISOString(), now)).toBe('5 min ago');
    expect(timeAgo(new Date(now - 3 * 3600000).toISOString(), now)).toBe('3 h ago');
    expect(timeAgo('not a date')).toBe('');
  });

  it('greeting follows the hour', () => {
    expect(greeting(9)).toBe('Good morning');
    expect(greeting(14)).toBe('Good afternoon');
    expect(greeting(20)).toBe('Good evening');
  });

  it('errorMessage prefers the server detail and explains network failures', () => {
    expect(errorMessage({ response: { data: { detail: 'Project not found' } } })).toBe('Project not found');
    expect(errorMessage({ response: { data: { detail: [{ msg: 'too short' }] } } })).toBe('too short');
    expect(errorMessage({ code: 'ERR_NETWORK' })).toMatch(/Cannot reach the server/);
    expect(errorMessage(new Error('x'), 'fallback')).toBe('fallback');
  });

  it('truncate and formatBytes', () => {
    expect(truncate('abcdef', 4)).toBe('abc…');
    expect(formatBytes(2048)).toBe('2.0 KB');
  });
});
