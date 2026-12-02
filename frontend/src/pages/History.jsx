import { useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Activity, Clock, History as HistoryIcon, Search } from 'lucide-react';
import { useAsync } from '../hooks/useAsync';
import { useDebouncedTick } from '../hooks/useDebouncedTick';
import { useLive } from '../context/LiveContext';
import { dashboardAPI, projectsAPI, runsAPI } from '../services/api';
import { eventMeta } from '../lib/workflow';
import { errorMessage, formatDateTime, plainTitle, timeAgo } from '../lib/format';
import { Card } from '../components/ui/Card';
import DataTable from '../components/ui/DataTable';
import { Input, Select } from '../components/ui/Field';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';
import StatusBadge from '../components/ui/StatusBadge';
import { Tabs } from '../components/ui/Tabs';

const STATUSES = ['planning', 'awaiting_approval', 'running', 'completed', 'failed', 'stopped'];

export default function History() {
  const navigate = useNavigate();
  const { tick } = useLive();
  const [params] = useSearchParams();
  const [tab, setTab] = useState('runs');
  const [project, setProject] = useState(params.get('project') || '');
  const [status, setStatus] = useState('');
  const [text, setText] = useState('');

  const data = useAsync(async () => {
    const [runs, projects, activity] = await Promise.all([runsAPI.list({ limit: 200 }), projectsAPI.list(), dashboardAPI.activity()]);
    return { runs, projects, activity };
  }, []);
  useDebouncedTick(tick, () => data.reload({ silent: true }));

  const rows = useMemo(() => (data.data?.runs || []).filter((run) => (
    (!project || run.project_id === project) && (!status || run.status === status)
    && (!text || `${run.requirement} ${run.project_name || ''}`.toLowerCase().includes(text.toLowerCase()))
  )), [data.data, project, status, text]);

  if (data.loading && !data.data) return <LoadingState label="Loading history…" />;
  if (data.error && !data.data) return <ErrorState title="Could not load history" message={errorMessage(data.error)} onRetry={() => data.reload()} />;
  const { runs, projects, activity } = data.data;

  const columns = [
    { key: 'status', header: 'Status', render: (run) => <StatusBadge status={run.status} /> },
    { key: 'requirement', header: 'Requirement', className: 'max-w-md', render: (run) => <span className="block truncate font-medium" title={run.requirement}>{plainTitle(run.requirement, 90) || 'Untitled run'}</span> },
    { key: 'project', header: 'Project', hideBelow: 'md', render: (run) => run.project_name || '—' },
    { key: 'tasks', header: 'Tasks', hideBelow: 'sm', render: (run) => <span className="tabular-nums">{run.tasks_passed}/{run.tasks_total}</span> },
    { key: 'retries', header: 'Retries', hideBelow: 'lg', render: (run) => <span className="tabular-nums">{run.retry_count}</span> },
    { key: 'started', header: 'Started', render: (run) => <time dateTime={run.created_at} title={formatDateTime(run.created_at)} className="whitespace-nowrap text-ink-2">{timeAgo(run.created_at)}</time> },
  ];

  return (
    <>
      <PageHeader title="History" description="Every run and the audit trail of what the agents did, kept in the database." />
      <Tabs value={tab} onChange={setTab} label="History views" tabs={[{ id: 'runs', label: 'Runs', icon: HistoryIcon, count: runs.length }, { id: 'activity', label: 'Audit log', icon: Activity, count: activity.length }]} />
      <div role="tabpanel" className="pt-5">
        {tab === 'runs' ? (
          <Card padded={false}>
            <div className="flex flex-wrap items-end gap-3 border-b border-line p-4">
              <div className="relative min-w-[12rem] flex-1">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden="true" />
                <Input aria-label="Filter runs by text" placeholder="Filter by requirement or project" value={text} onChange={(event) => setText(event.target.value)} className="pl-9" />
              </div>
              <div className="w-44"><Select aria-label="Filter by project" value={project} onChange={(event) => setProject(event.target.value)}><option value="">All projects</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</Select></div>
              <div className="w-44"><Select aria-label="Filter by status" value={status} onChange={(event) => setStatus(event.target.value)}><option value="">All statuses</option>{STATUSES.map((item) => <option key={item} value={item}>{item.replace('_', ' ')}</option>)}</Select></div>
            </div>
            <DataTable caption="Agent runs" columns={columns} rows={rows} onRowClick={(run) => navigate(`/runs/${run.id}`)}
              empty={<EmptyState icon={Clock} title={runs.length ? 'No runs match these filters' : 'No runs yet'} message={runs.length ? 'Clear a filter to see more.' : 'Runs you start will be listed here with their full detail.'} />} />
          </Card>
        ) : (
          <Card padded={false}>
            <DataTable caption="Recent agent events" rows={activity}
              columns={[
                { key: 'time', header: 'When', render: (item) => <time dateTime={item.created_at} title={formatDateTime(item.created_at)} className="whitespace-nowrap text-ink-2">{timeAgo(item.created_at)}</time> },
                { key: 'event', header: 'Event', render: (item) => <span className="font-medium">{eventMeta(item.event_type).label}</span> },
                { key: 'agent', header: 'Agent', hideBelow: 'sm', render: (item) => <span className="capitalize">{item.agent}</span> },
                { key: 'message', header: 'Detail', className: 'max-w-md', render: (item) => <span className="block truncate text-ink-2" title={item.message}>{item.message}</span> },
                { key: 'run', header: 'Run', hideBelow: 'md', render: (item) => <Link to={`/runs/${item.run_id}`} className="font-mono text-meta text-brand hover:underline" onClick={(event) => event.stopPropagation()}>{item.run_id.slice(0, 8)}</Link> },
              ]}
              empty={<EmptyState icon={Activity} title="No activity recorded" message="Events from your runs are stored here as they happen." />} />
          </Card>
        )}
      </div>
    </>
  );
}
