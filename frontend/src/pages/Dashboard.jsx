import { Link, useNavigate } from 'react-router-dom';
import { Activity, AlertCircle, CheckCircle2, FolderKanban, ListTodo, Plus, PlayCircle, ShieldQuestion, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLive } from '../context/LiveContext';
import { useAsync } from '../hooks/useAsync';
import { useDebouncedTick } from '../hooks/useDebouncedTick';
import { dashboardAPI, projectsAPI, systemAPI } from '../services/api';
import { errorMessage, greeting, plainTitle, timeAgo } from '../lib/format';
import Button from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import MetricCard from '../components/ui/MetricCard';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';
import EventTimeline from '../components/runs/EventTimeline';
import RunCard from '../components/runs/RunCard';
import ProjectCard from '../components/projects/ProjectCard';
import SetupChecklist from '../components/dashboard/SetupChecklist';
import StatusBadge from '../components/ui/StatusBadge';

const AGENTS = ['planner', 'architect', 'coder', 'executor', 'validator', 'debugger', 'reviewer'];

/** Real numbers only: everything comes from the backend, scoped to the signed-in user. */
export default function Dashboard() {
  const { user } = useAuth();
  const { tick } = useLive();
  const navigate = useNavigate();

  const overview = useAsync(async () => {
    const [summary, active, approvals, activity, errors, projects] = await Promise.all([
      dashboardAPI.summary(), dashboardAPI.activeRuns(), dashboardAPI.approvals(), dashboardAPI.activity(), dashboardAPI.errors(), projectsAPI.list(),
    ]);
    return { summary, active, approvals, activity, errors, projects };
  }, []);
  // The status probe can take a few seconds (it checks Docker), so it loads separately and never blocks the page.
  const system = useAsync(() => systemAPI.status(), []);

  useDebouncedTick(tick, () => overview.reload({ silent: true }));

  if (overview.loading && !overview.data) return <LoadingState label="Loading your dashboard…" />;
  if (overview.error && !overview.data) {
    return <ErrorState title="Could not load the dashboard" message={errorMessage(overview.error)} onRetry={() => overview.reload()} />;
  }

  const { summary, active, approvals, activity, errors, projects } = overview.data;
  const first = (user?.name || '').split(' ')[0];
  const currentAgent = active.find((run) => run.status === 'running')?.current_agent;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${greeting()}${first ? `, ${first}` : ''}`}
        description="Here is what your agents are working on."
        actions={(
          <>
            <Button icon={Plus} onClick={() => navigate('/projects/new')}>New project</Button>
            <Button variant="primary" icon={PlayCircle} onClick={() => navigate('/runs')}>Start agent run</Button>
          </>
        )}
      />

      <SetupChecklist status={system.data} />

      <section aria-label="Key metrics" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard icon={FolderKanban} label="Projects" value={summary.projects} hint={`${summary.runs_total} total ${summary.runs_total === 1 ? 'run' : 'runs'}`} to="/projects" />
        <MetricCard icon={Activity} tone="info" label="Active runs" value={summary.active_runs} hint={summary.active_runs ? 'Planning, running or waiting' : 'Nothing running right now'} to="/runs" />
        <MetricCard icon={ShieldQuestion} tone="warn" label="Awaiting approval" value={summary.awaiting_approval} hint="Plans that need your decision" to="/reviews" />
        <MetricCard icon={CheckCircle2} tone="ok" label="Tasks completed" value={summary.tasks_completed} hint={`of ${summary.tasks_total} planned · ${summary.failed_runs} failed ${summary.failed_runs === 1 ? 'run' : 'runs'}`} to="/history" />
      </section>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="min-w-0 space-y-6 xl:col-span-2">
          {approvals.length > 0 ? (
            <section aria-labelledby="approvals-heading">
              <h2 id="approvals-heading" className="mb-3 flex items-center gap-2 text-section-title text-ink">
                <ShieldQuestion className="h-5 w-5 text-warn" aria-hidden="true" /> Waiting for your approval
                <span className="rounded-full bg-warn-soft px-2 py-0.5 text-meta font-bold text-warn">{approvals.length}</span>
              </h2>
              <ul className="space-y-3">
                {approvals.map((approval) => (
                  <li key={approval.id}>
                    <Card className="flex flex-wrap items-center justify-between gap-3 !p-4">
                      <div className="min-w-0">
                        <p className="text-secondary font-semibold text-ink">{approval.project_name} <span className="font-normal text-ink-3">· {approval.tasks.length} planned {approval.tasks.length === 1 ? 'task' : 'tasks'}</span></p>
                        <p className="truncate text-secondary text-ink-2">{plainTitle(approval.requirement, 110)}</p>
                      </div>
                      <Button variant="primary" size="sm" onClick={() => navigate(`/runs/${approval.id}`)}>Review plan</Button>
                    </Card>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          <section aria-labelledby="active-heading">
            <div className="mb-3 flex items-center justify-between">
              <h2 id="active-heading" className="text-section-title text-ink">Active agent runs</h2>
              <Link to="/runs" className="text-secondary font-medium text-brand hover:underline">All runs</Link>
            </div>
            {active.length === 0 ? (
              <Card padded={false}><EmptyState icon={PlayCircle} title="No active runs" message="Start a run to have the agents plan and implement a requirement."
                action={<Button variant="primary" size="sm" onClick={() => navigate('/runs')}>Start agent run</Button>} /></Card>
            ) : (
              <div className="space-y-3">{active.map((run) => <RunCard key={run.id} run={run} />)}</div>
            )}
          </section>

          <section aria-labelledby="projects-heading">
            <div className="mb-3 flex items-center justify-between">
              <h2 id="projects-heading" className="text-section-title text-ink">Projects</h2>
              <Link to="/projects" className="text-secondary font-medium text-brand hover:underline">View all</Link>
            </div>
            {projects.length === 0 ? (
              <Card padded={false}><EmptyState icon={FolderKanban} title="No projects yet" message="Register a repository folder to give the agents something to work on."
                action={<Button variant="primary" size="sm" icon={Plus} onClick={() => navigate('/projects/new')}>Create project</Button>} /></Card>
            ) : (
              <div className="grid gap-4 md:grid-cols-2 [&>*]:min-w-0">{projects.slice(0, 4).map((project) => <ProjectCard key={project.id} project={project} />)}</div>
            )}
          </section>
        </div>

        <div className="min-w-0 space-y-6">
          <Card>
            <CardHeader icon={Sparkles} title="Agent pipeline" description={currentAgent ? `Now working: ${currentAgent}` : 'Idle'} />
            <ol className="mt-4 flex flex-wrap gap-1.5" aria-label="Agents">
              {AGENTS.map((agent) => (
                <li key={agent} className={`rounded-full border px-2.5 py-1 text-meta font-medium capitalize ${agent === currentAgent ? 'border-info bg-info-soft text-info' : 'border-line text-ink-3'}`}>{agent}</li>
              ))}
            </ol>
          </Card>

          <Card>
            <CardHeader icon={ListTodo} title="Quick actions" />
            <div className="mt-3 grid gap-2">
              <Button className="justify-start" icon={Plus} onClick={() => navigate('/projects/new')}>New project</Button>
              <Button className="justify-start" icon={ListTodo} onClick={() => navigate('/requirements')}>Add requirements</Button>
              <Button className="justify-start" icon={ShieldQuestion} onClick={() => navigate('/reviews')}>Review plans</Button>
            </div>
          </Card>

          {errors.length > 0 ? (
            <Card className="border-bad/30">
              <CardHeader icon={AlertCircle} title="Failed runs" description="These stopped and need attention." />
              <ul className="mt-3 divide-y divide-line">
                {errors.map((failure) => (
                  <li key={failure.id} className="py-2.5 first:pt-0 last:pb-0">
                    <Link to={`/runs/${failure.id}`} className="block rounded hover:bg-sunken">
                      <p className="flex items-center justify-between gap-2 text-secondary font-medium text-ink">{failure.project_name || 'Run'} <StatusBadge status="failed" /></p>
                      <p className="truncate text-meta text-ink-3">{failure.message}</p>
                      <p className="text-meta text-ink-3">{timeAgo(failure.updated_at)}</p>
                    </Link>
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}

          <Card>
            <CardHeader icon={Activity} title="Recent activity" />
            <div className="mt-4"><EventTimeline events={activity} newestFirst={false} compact emptyText="Activity from your runs will appear here." /></div>
          </Card>
        </div>
      </div>
    </div>
  );
}
