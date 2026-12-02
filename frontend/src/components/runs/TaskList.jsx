import { useState } from 'react';
import { ChevronDown, ChevronRight, GitBranch, ListChecks, Terminal } from 'lucide-react';
import { cn } from '../../lib/cn';
import StatusBadge from '../ui/StatusBadge';

const COMPLEXITY = { low: 'text-ok', medium: 'text-warn', high: 'text-bad' };

function Task({ task, index, current, defaultOpen }) {
  const [open, setOpen] = useState(defaultOpen);
  const dependencies = task.dependencies || [];
  return (
    <li className={cn('rounded-card border bg-surface', current ? 'border-info shadow-card ring-1 ring-info/30' : 'border-line')}>
      <button type="button" aria-expanded={open} onClick={() => setOpen((value) => !value)} className="flex w-full items-start gap-3 px-4 py-3 text-left">
        <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-sunken text-meta font-bold tabular-nums text-ink-2">{index + 1}</span>
        <span className="min-w-0 flex-1">
          <span className="block text-secondary font-semibold text-ink">{task.title}</span>
          <span className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-meta text-ink-3">
            <span className="font-mono">{task.task_id}</span>
            <span>Priority {task.priority}</span>
            <span className={cn('font-medium capitalize', COMPLEXITY[task.estimated_complexity])}>{task.estimated_complexity} complexity</span>
            {dependencies.length ? <span className="inline-flex items-center gap-1"><GitBranch className="h-3 w-3" aria-hidden="true" />after {dependencies.join(', ')}</span> : null}
          </span>
        </span>
        <StatusBadge status={task.status} />
        {open ? <ChevronDown className="mt-1 h-4 w-4 shrink-0 text-ink-3" aria-hidden="true" /> : <ChevronRight className="mt-1 h-4 w-4 shrink-0 text-ink-3" aria-hidden="true" />}
      </button>
      {open ? (
        <div className="space-y-4 border-t border-line px-4 py-3.5 pl-[3.25rem]">
          <p className="whitespace-pre-line text-secondary text-ink-2">{task.description}</p>
          {task.acceptance_criteria?.length ? (
            <div>
              <p className="mb-1.5 flex items-center gap-1.5 text-label uppercase text-ink-3"><ListChecks className="h-3.5 w-3.5" aria-hidden="true" />Acceptance criteria</p>
              <ul className="list-disc space-y-1 pl-5 text-secondary text-ink-2">{task.acceptance_criteria.map((criterion) => <li key={criterion}>{criterion}</li>)}</ul>
            </div>
          ) : null}
          {task.validation_commands?.length ? (
            <div>
              <p className="mb-1.5 flex items-center gap-1.5 text-label uppercase text-ink-3"><Terminal className="h-3.5 w-3.5" aria-hidden="true" />Validation commands (run in Docker)</p>
              <ul className="space-y-1">{task.validation_commands.map((command) => <li key={command}><code className="inline-block rounded bg-code px-2 py-1 font-mono text-code text-code-ink">{command}</code></li>)}</ul>
            </div>
          ) : null}
        </div>
      ) : null}
    </li>
  );
}

/** The plan as expandable task cards. The task currently being worked on is highlighted. */
export default function TaskList({ tasks, currentTaskId, expandAll = false }) {
  if (!tasks.length) return <p className="py-6 text-center text-secondary text-ink-3">The planner has not produced tasks yet.</p>;
  return <ol className="space-y-2.5">{tasks.map((task, index) => <Task key={task.task_id} task={task} index={index} current={task.task_id === currentTaskId} defaultOpen={expandAll || task.task_id === currentTaskId} />)}</ol>;
}
