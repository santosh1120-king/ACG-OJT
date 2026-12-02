import { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, ExternalLink, FileDiff, ShieldQuestion } from 'lucide-react';
import { useAsync } from '../hooks/useAsync';
import { useDebouncedTick } from '../hooks/useDebouncedTick';
import { useLive } from '../context/LiveContext';
import { dashboardAPI, runsAPI } from '../services/api';
import { errorMessage, plainTitle, timeAgo } from '../lib/format';
import Button from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';
import StatusBadge from '../components/ui/StatusBadge';
import { Tabs } from '../components/ui/Tabs';
import ApprovalPanel from '../components/runs/ApprovalPanel';
import TaskList from '../components/runs/TaskList';

function PendingCard({ approval, onDecided }) {
  // The approvals endpoint returns a summary; the full run (with repository path) is what the panel needs.
  const run = { ...approval, repository_path: approval.repository_path || 'the project repository' };
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-meta font-semibold uppercase tracking-wide text-ink-3">{approval.project_name || 'Project'}</p>
          <h2 className="text-card-title text-ink">{plainTitle(approval.requirement, 160)}</h2>
          <p className="mt-0.5 text-meta text-ink-3">Planned {timeAgo(approval.created_at)} · {approval.plan_source === 'fallback' ? 'offline fallback plan (no AI key)' : `by ${approval.plan_source || 'the planner'}`}</p>
        </div>
        <Link to={`/runs/${approval.id}`} className="inline-flex items-center gap-1 text-secondary font-medium text-brand hover:underline">Open full run <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" /></Link>
      </div>
      <TaskList tasks={approval.tasks} />
      <ApprovalPanel run={run} onDecided={onDecided} />
    </Card>
  );
}

export default function Reviews() {
  const { tick } = useLive();
  const [tab, setTab] = useState('pending');
  const data = useAsync(async () => {
    const [approvals, runs] = await Promise.all([dashboardAPI.approvals(), runsAPI.list({ limit: 100 })]);
    return { approvals, decided: runs.filter((run) => ['completed', 'failed', 'stopped'].includes(run.status)) };
  }, []);
  useDebouncedTick(tick, () => data.reload({ silent: true }));

  if (data.loading && !data.data) return <LoadingState label="Loading reviews…" />;
  if (data.error && !data.data) return <ErrorState title="Could not load reviews" message={errorMessage(data.error)} onRetry={() => data.reload()} />;
  const { approvals, decided } = data.data;

  return (
    <>
      <PageHeader title="Reviews" description="Approve plans before the agents touch your code, and look back at what each run produced." />
      <Tabs value={tab} onChange={setTab} label="Review queues" tabs={[{ id: 'pending', label: 'Awaiting approval', icon: ShieldQuestion, count: approvals.length }, { id: 'decided', label: 'Finished runs', icon: CheckCircle2, count: decided.length }]} />
      <div role="tabpanel" className="pt-5">
        {tab === 'pending' ? (
          approvals.length === 0 ? (
            <Card padded={false}><EmptyState icon={CheckCircle2} title="You are all caught up" message="No plans are waiting for your decision. New plans appear here as soon as the planner finishes." /></Card>
          ) : (
            <div className="space-y-5">{approvals.map((approval) => <PendingCard key={approval.id} approval={approval} onDecided={() => data.reload({ silent: true })} />)}</div>
          )
        ) : decided.length === 0 ? (
          <Card padded={false}><EmptyState icon={FileDiff} title="Nothing to review yet" message="Completed, failed and rejected runs are listed here." /></Card>
        ) : (
          <ul className="space-y-3">
            {decided.map((run) => (
              <li key={run.id}>
                <Card className="flex flex-wrap items-center gap-4 !p-4">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2"><StatusBadge status={run.status} /><span className="text-meta text-ink-3">{run.project_name} · {timeAgo(run.updated_at)}</span></div>
                    <p className="mt-1.5 text-secondary font-medium text-ink">{plainTitle(run.requirement, 130)}</p>
                    <p className="text-secondary text-ink-3">{run.review_summary || run.error || `${run.tasks_passed}/${run.tasks_total} tasks passed`}</p>
                  </div>
                  <div className="flex gap-2">
                    <Link to={`/runs/${run.id}?tab=changes`}><Button size="sm" icon={FileDiff}>Review changes</Button></Link>
                    <Link to={`/runs/${run.id}`}><Button size="sm">Open</Button></Link>
                  </div>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
