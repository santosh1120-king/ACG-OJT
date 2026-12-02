import { Link } from 'react-router-dom';
import { ArrowRight, RotateCcw } from 'lucide-react';
import { cn } from '../../lib/cn';
import { plainTitle, timeAgo } from '../../lib/format';
import StatusBadge from '../ui/StatusBadge';

/** A run summary row with a task progress bar. Works with the list/summary shape from the API. */
export default function RunCard({ run, className }) {
  const total = run.tasks_total || 0;
  const percent = total ? Math.round(((run.tasks_passed || 0) / total) * 100) : 0;
  return (
    <Link to={`/runs/${run.id}`} className={cn('group block rounded-card border border-line bg-surface p-4 shadow-card transition-colors hover:border-line-strong', className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <StatusBadge status={run.status} />
          {run.project_name ? <span className="truncate text-meta font-medium text-ink-2">{run.project_name}</span> : null}
        </div>
        <span className="text-meta text-ink-3">{timeAgo(run.updated_at)}</span>
      </div>
      <p className="mt-2.5 text-body font-medium text-ink">{plainTitle(run.requirement, 140) || 'Untitled run'}</p>
      <div className="mt-3 flex items-center gap-3">
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-sunken" role="progressbar" aria-label="Task progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
          <div className={cn('h-full rounded-full transition-all', run.status === 'failed' ? 'bg-bad' : 'bg-brand')} style={{ width: `${percent}%` }} />
        </div>
        <span className="text-meta tabular-nums text-ink-3">{run.tasks_passed || 0}/{total} tasks</span>
      </div>
      <div className="mt-2.5 flex items-center justify-between text-meta text-ink-3">
        <span className="capitalize">Agent: {run.current_agent || '—'}{run.retry_count ? <span className="ml-2 inline-flex items-center gap-1 text-warn"><RotateCcw className="h-3 w-3" aria-hidden="true" />{run.retry_count} {run.retry_count === 1 ? 'retry' : 'retries'}</span> : null}</span>
        <span className="inline-flex items-center gap-1 font-medium text-brand opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">Open <ArrowRight className="h-3 w-3" aria-hidden="true" /></span>
      </div>
    </Link>
  );
}
