import { Link } from 'react-router-dom';
import { ExternalLink, PlayCircle } from 'lucide-react';
import { useLiveRun } from '../../hooks/useLiveRun';
import { deriveStages, taskProgress } from '../../lib/workflow';
import { plainTitle } from '../../lib/format';
import { EmptyState, LoadingState } from '../ui/States';
import StatusBadge from '../ui/StatusBadge';
import EventTimeline from '../runs/EventTimeline';

/** Live view of the project's most recent run: its status, active agent, progress and latest events. */
export default function AgentPanel({ runId, projectId }) {
  if (!runId) {
    return (
      <EmptyState icon={PlayCircle} title="No agent activity" message="Runs for this project will show up here as they happen."
        action={<Link to={`/runs?project=${projectId}`} className="text-secondary font-medium text-brand hover:underline">Start a run</Link>} />
    );
  }
  return <Live runId={runId} />;
}

function Live({ runId }) {
  const { run, events, loading } = useLiveRun(runId);
  if (loading || !run) return <LoadingState label="Loading run…" className="py-8" />;
  const progress = taskProgress(run);
  const active = deriveStages(run, events).find((stage) => ['running', 'waiting', 'retrying'].includes(stage.state));
  return (
    <div className="space-y-4 p-4">
      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2"><StatusBadge status={run.status} /><Link to={`/runs/${run.id}`} className="inline-flex items-center gap-1 text-meta font-medium text-brand hover:underline">Open monitor <ExternalLink className="h-3 w-3" aria-hidden="true" /></Link></div>
        <p className="text-secondary font-medium text-ink">{plainTitle(run.requirement, 100)}</p>
        <p className="text-meta text-ink-3">{active ? `Active: ${active.label}` : run.status === 'completed' ? 'Finished' : `Agent: ${run.current_agent}`} · {progress.done}/{progress.total} tasks</p>
        <div className="h-1.5 overflow-hidden rounded-full bg-sunken" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress.percent} aria-label="Task progress"><div className="h-full rounded-full bg-brand transition-all" style={{ width: `${progress.percent}%` }} /></div>
      </div>
      <EventTimeline events={events.slice(-12)} compact emptyText="No events yet." />
    </div>
  );
}
