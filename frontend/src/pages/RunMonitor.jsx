import { useMemo, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { AlertCircle, Ban, CheckCircle2, Code2, FileDiff, FlaskConical, ListTodo, RefreshCw, ScrollText, Wifi, WifiOff, Workflow } from 'lucide-react';
import { useLiveRun } from '../hooks/useLiveRun';
import { cn } from '../lib/cn';
import { errorMessage, formatDateTime, plainTitle } from '../lib/format';
import { deriveStages, taskProgress } from '../lib/workflow';
import Button from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import PageHeader from '../components/ui/PageHeader';
import { ErrorState, LoadingState } from '../components/ui/States';
import StatusBadge from '../components/ui/StatusBadge';
import { Tabs } from '../components/ui/Tabs';
import ApprovalPanel from '../components/runs/ApprovalPanel';
import ChangesPanel from '../components/runs/ChangesPanel';
import EventTimeline from '../components/runs/EventTimeline';
import RunLog from '../components/runs/RunLog';
import TaskList from '../components/runs/TaskList';
import ValidationPanel from '../components/runs/ValidationPanel';
import WorkflowPipeline from '../components/runs/WorkflowPipeline';

const CONNECTION = {
  open: { label: 'Live', className: 'bg-ok-soft text-ok', icon: Wifi },
  connecting: { label: 'Connecting…', className: 'bg-warn-soft text-warn', icon: Wifi },
  reconnecting: { label: 'Reconnecting…', className: 'bg-warn-soft text-warn', icon: WifiOff },
  denied: { label: 'Not authorised', className: 'bg-bad-soft text-bad', icon: WifiOff },
  closed: { label: 'Not streaming', className: 'bg-sunken text-ink-2', icon: Wifi },
};

function hintFor(error) {
  const text = (error || '').toLowerCase();
  if (text.includes('docker')) return 'Start Docker and build the sandbox image, then start a new run.';
  if (text.includes('api key')) return 'Add GROQ_API_KEY, GEMINI_API_KEY or OPENAI_API_KEY to backend/.env and restart the backend.';
  if (text.includes('retry limit')) return 'The agents could not fix the failure automatically. Check the Validation tab for the test output, then adjust the requirement or fix it by hand in the workspace.';
  if (text.includes('restarted')) return 'The server restarted while this run was in progress. Start a new run to continue.';
  return 'Open the Validation and Timeline tabs to see where it stopped.';
}

function ResultBanner({ run, onShowChanges }) {
  if (run.status === 'completed') {
    return (
      <div role="status" className="flex flex-wrap items-center gap-3 rounded-card border border-ok/40 bg-ok-soft p-4">
        <CheckCircle2 className="h-5 w-5 shrink-0 text-ok" aria-hidden="true" />
        <div className="min-w-0 flex-1"><p className="text-card-title text-ink">Run completed</p><p className="text-secondary text-ink-2">{run.review_summary}</p></div>
        {run.patches.length ? <Button size="sm" icon={FileDiff} onClick={onShowChanges}>Review changes</Button> : null}
      </div>
    );
  }
  if (run.status === 'failed') {
    return (
      <div role="alert" className="flex gap-3 rounded-card border border-bad/40 bg-bad-soft p-4">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-bad" aria-hidden="true" />
        <div className="min-w-0"><p className="text-card-title text-ink">Run failed</p><p className="break-words text-secondary text-ink-2">{run.error || 'The run stopped before finishing.'}</p><p className="mt-1 text-secondary text-ink-3">{hintFor(run.error)}</p></div>
      </div>
    );
  }
  if (run.status === 'stopped' || run.status === 'cancelled') {
    const decision = run.approvals[run.approvals.length - 1];
    return (
      <div role="status" className="flex gap-3 rounded-card border border-line bg-sunken p-4">
        <Ban className="mt-0.5 h-5 w-5 shrink-0 text-ink-3" aria-hidden="true" />
        <div><p className="text-card-title text-ink">Run stopped</p><p className="text-secondary text-ink-2">The plan was rejected, so nothing was executed.{decision?.notes ? ` Reviewer note: ${decision.notes}` : ''}</p></div>
      </div>
    );
  }
  return null;
}

export default function RunMonitor() {
  const { runId } = useParams();
  const navigate = useNavigate();
  const { run, setRun, events, connection, loading, error, reload, finished } = useLiveRun(runId);
  const [params] = useSearchParams();
  const [tab, setTab] = useState(['plan', 'timeline', 'changes', 'validation', 'logs'].includes(params.get('tab')) ? params.get('tab') : 'plan');

  const stages = useMemo(() => (run ? deriveStages(run, events) : []), [run, events]);

  if (loading && !run) return <LoadingState label="Loading run…" />;
  if (error && !run) {
    const missing = error.response?.status === 404;
    return <ErrorState title={missing ? 'Run not found' : 'Could not load the run'} message={missing ? 'It may belong to another account or has been deleted.' : errorMessage(error)}
      onRetry={missing ? undefined : reload} />;
  }
  if (!run) return null;

  const progress = taskProgress(run);
  const conn = CONNECTION[connection] || CONNECTION.closed;
  const currentTask = run.tasks.find((task) => task.task_id === run.current_task_id);
  const failures = run.validations.filter((record) => !record.passed).length;

  const tabs = [
    { id: 'plan', label: 'Plan & tasks', icon: ListTodo, count: run.tasks.length },
    { id: 'timeline', label: 'Timeline', icon: Workflow, count: events.length },
    { id: 'changes', label: 'Changes', icon: FileDiff, count: run.patches.length },
    { id: 'validation', label: 'Validation', icon: FlaskConical, count: run.validations.length },
    { id: 'logs', label: 'Logs', icon: ScrollText },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumbs={[{ label: 'Agent runs', to: '/runs' }, { label: `Run ${run.id.slice(0, 8)}` }]}
        title={plainTitle(run.requirement, 90) || 'Agent run'}
        description={`Started ${formatDateTime(run.created_at)}${run.plan_source ? ` · plan by ${run.plan_source === 'fallback' ? 'offline fallback (no AI key)' : run.plan_source}` : ''}`}
        actions={(
          <>
            <span className={cn('inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-meta font-semibold', conn.className)} role="status"><conn.icon className="h-3.5 w-3.5" aria-hidden="true" />{finished ? 'Run finished' : conn.label}</span>
            <StatusBadge status={run.status} />
            <Button size="sm" icon={RefreshCw} onClick={reload}>Refresh</Button>
            {run.project_id ? <Button size="sm" icon={Code2} onClick={() => navigate(`/workspace?project=${run.project_id}`)}>Workspace</Button> : null}
          </>
        )}
      />

      {run.plan_source === 'fallback' ? (
        <div role="note" className="flex gap-3 rounded-card border border-warn/40 bg-warn-soft p-3.5 text-secondary text-ink-2">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden="true" />
          <p>No AI provider key is configured, so this plan is a single placeholder task, not an AI-generated plan, and the coder cannot write code. Set <code className="font-mono">GEMINI_API_KEY</code> or <code className="font-mono">OPENAI_API_KEY</code> in <code className="font-mono">backend/.env</code>.</p>
        </div>
      ) : null}

      <Card>
        <CardHeader icon={Workflow} title="Agent workflow"
          description={run.status === 'running' ? `${run.current_agent} is working${currentTask ? ` on “${currentTask.title}”` : ''}` : run.status === 'awaiting_approval' ? 'Waiting for your decision' : undefined}
          actions={(
            <div className="hidden items-center gap-3 sm:flex" aria-label="Task progress">
              <div className="h-2 w-40 overflow-hidden rounded-full bg-sunken" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress.percent} aria-label="Tasks completed">
                <div className={cn('h-full rounded-full transition-all', run.status === 'failed' ? 'bg-bad' : 'bg-ok')} style={{ width: `${progress.percent}%` }} />
              </div>
              <span className="text-secondary tabular-nums text-ink-2">{progress.done}/{progress.total} tasks</span>
            </div>
          )}
        />
        <WorkflowPipeline stages={stages} className="mt-5" />
        {run.retry_count > 0 ? <p className="mt-4 border-t border-line pt-3 text-secondary text-warn">{run.retry_count} {run.retry_count === 1 ? 'retry' : 'retries'} so far{failures ? ` · ${failures} failed validation ${failures === 1 ? 'attempt' : 'attempts'}` : ''}. Retries are limited, and each attempt starts from the original files.</p> : null}
      </Card>

      {run.status === 'awaiting_approval' ? <ApprovalPanel run={run} onDecided={setRun} /> : null}
      <ResultBanner run={run} onShowChanges={() => setTab('changes')} />

      <div>
        <Tabs tabs={tabs} value={tab} onChange={setTab} label="Run details" />
        <div role="tabpanel" className="pt-5">
          {tab === 'plan' ? (
            <div className="space-y-4">
              <TaskList tasks={run.tasks} currentTaskId={run.current_task_id} expandAll={run.status === 'awaiting_approval'} />
              {run.approvals.length ? (
                <Card>
                  <CardHeader title="Review history" />
                  <ul className="mt-3 divide-y divide-line">
                    {run.approvals.map((approval, index) => (
                      <li key={index} className="flex flex-wrap items-center gap-3 py-2.5 first:pt-0 last:pb-0">
                        <StatusBadge status={approval.decision === 'approved' ? 'completed' : approval.decision === 'rejected' ? 'failed' : 'awaiting_approval'} label={approval.decision.replace('_', ' ')} />
                        <span className="min-w-0 flex-1 text-secondary text-ink-2">{approval.notes || 'No notes'}</span>
                        <time className="text-meta text-ink-3" dateTime={approval.created_at}>{formatDateTime(approval.created_at)}</time>
                      </li>
                    ))}
                  </ul>
                </Card>
              ) : null}
            </div>
          ) : null}
          {tab === 'timeline' ? <Card><EventTimeline events={events} emptyText="No events recorded for this run." /></Card> : null}
          {tab === 'changes' ? <ChangesPanel patches={run.patches} tasks={run.tasks} /> : null}
          {tab === 'validation' ? <ValidationPanel validations={run.validations} tasks={run.tasks} /> : null}
          {tab === 'logs' ? <RunLog events={events} /> : null}
        </div>
      </div>
      {run.project_id ? <p className="text-meta text-ink-3">Project: <Link to={`/projects/${run.project_id}`} className="font-medium text-brand hover:underline">open project</Link></p> : null}
    </div>
  );
}
