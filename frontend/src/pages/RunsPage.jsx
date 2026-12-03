import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, PlayCircle, Plus } from 'lucide-react';
import { useAsync } from '../hooks/useAsync';
import { useDebouncedTick } from '../hooks/useDebouncedTick';
import { useProjectSelection } from '../hooks/useProjectSelection';
import { useLive } from '../context/LiveContext';
import { requirementsAPI, runsAPI, systemAPI } from '../services/api';
import { errorMessage } from '../lib/format';
import Button from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import { Field, Select, Textarea } from '../components/ui/Field';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';
import { useToast } from '../components/ui/Toast';
import ProjectSelect from '../components/projects/ProjectSelect';
import RunCard from '../components/runs/RunCard';
import { HOSTED_DOCKER_NOTE, isHostedSite } from '../components/dashboard/SetupChecklist';

const FILTERS = [
  { value: '', label: 'All runs' },
  { value: 'planning,running', label: 'In progress' },
  { value: 'awaiting_approval', label: 'Awaiting approval' },
  { value: 'completed', label: 'Completed' },
  { value: 'failed', label: 'Failed' },
  { value: 'stopped', label: 'Stopped' },
];

export default function RunsPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();
  const { tick } = useLive();
  const { projects, list, selected, select } = useProjectSelection();
  const [requirement, setRequirement] = useState(location.state?.requirement || '');
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('');

  const saved = useAsync(() => (selected ? requirementsAPI.list(selected.id) : Promise.resolve([])), [selected?.id]);
  const runs = useAsync(() => runsAPI.list({ project_id: selected?.id, limit: 100 }), [selected?.id]);
  const system = useAsync(() => systemAPI.status(), []);
  useDebouncedTick(tick, () => runs.reload({ silent: true }));

  // A requirement handed over from the Requirements page fills the form once.
  useEffect(() => {
    if (location.state?.requirement) {
      setRequirement(location.state.requirement);
      window.history.replaceState({}, '');
    }
  }, [location.state]);

  const start = async (event) => {
    event.preventDefault();
    setError('');
    setStarting(true);
    try {
      const run = await runsAPI.start({ project_id: selected.id, requirement: requirement.trim() });
      toast.success('Agent run started', 'The planner is working on a plan for your review.');
      navigate(`/runs/${run.id}`);
    } catch (failure) {
      setError(errorMessage(failure, 'Could not start the run.'));
      setStarting(false);
    }
  };

  const visible = (runs.data || []).filter((run) => !filter || filter.split(',').includes(run.status));
  const status = system.data;
  const canStart = selected && requirement.trim().length >= 10 && !starting;

  if (projects.loading && !projects.data) return <LoadingState label="Loading…" />;
  if (projects.error && !projects.data) return <ErrorState message={errorMessage(projects.error)} onRetry={() => projects.reload()} />;

  return (
    <>
      <PageHeader title="Agent runs" description="Describe a change. The agents plan it, you approve, then they code, execute and validate it in a sandbox." />

      {list.length === 0 ? (
        <Card padded={false}><EmptyState icon={PlayCircle} title="Create a project first" message="Agent runs work inside a project's repository folder."
          action={<Link to="/projects/new"><Button variant="primary" icon={Plus}>Create project</Button></Link>} /></Card>
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader icon={PlayCircle} title="Start a run" description="The planner will turn this into tasks and wait for your approval before anything is changed." />
            <form onSubmit={start} className="mt-4 space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <ProjectSelect projects={list} value={selected?.id} onChange={select} />
                <Field label="Use a saved requirement" hint={saved.data?.length ? undefined : 'No saved requirements for this project yet.'}>
                  {(props) => (
                    <Select {...props} value="" disabled={!saved.data?.length} onChange={(event) => { const item = saved.data.find((entry) => entry.id === event.target.value); if (item) setRequirement(item.content); }}>
                      <option value="">Choose to fill the box below…</option>
                      {(saved.data || []).map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
                    </Select>
                  )}
                </Field>
              </div>
              <Field label="Requirement" required hint={`${requirement.trim().length} characters (minimum 10)`}>
                {(props) => <Textarea {...props} rows={5} value={requirement} onChange={(event) => setRequirement(event.target.value)} maxLength={20000}
                  placeholder="e.g. Add an endpoint that returns the current user's profile, with validation and a unit test." />}
              </Field>
              {status && !status.llm.configured ? (
                <p role="note" className="flex gap-2 rounded-control bg-warn-soft p-3 text-secondary text-ink-2"><AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden="true" />No AI key is configured on the server, so the plan will be a single placeholder task and no code can be written.</p>
              ) : null}
              {status && !status.docker.available ? (
                <p role="note" className="flex gap-2 rounded-control bg-warn-soft p-3 text-secondary text-ink-2"><AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden="true" />{isHostedSite() ? HOSTED_DOCKER_NOTE : 'Docker is not available, so approved plans cannot be executed or validated yet.'}</p>
              ) : null}
              {error ? <p role="alert" className="rounded-control bg-bad-soft p-3 text-secondary text-bad">{error}</p> : null}
              <Button type="submit" variant="primary" icon={PlayCircle} loading={starting} disabled={!canStart}>Start agent run</Button>
            </form>
          </Card>

          <section aria-labelledby="runs-heading">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
              <h2 id="runs-heading" className="text-section-title text-ink">Runs{selected ? ` in ${selected.name}` : ''}</h2>
              <div className="w-48"><Select aria-label="Filter runs by status" value={filter} onChange={(event) => setFilter(event.target.value)}>{FILTERS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</Select></div>
            </div>
            {runs.loading && !runs.data ? <LoadingState label="Loading runs…" /> : null}
            {runs.error && !runs.data ? <ErrorState title="Could not load runs" message={errorMessage(runs.error)} onRetry={() => runs.reload()} /> : null}
            {runs.data && visible.length === 0 ? <Card padded={false}><EmptyState icon={PlayCircle} title={filter ? 'No runs match this filter' : 'No runs yet'} message={filter ? 'Try a different status.' : 'Start your first run above.'} /></Card> : null}
            <div className="grid gap-3 lg:grid-cols-2">{visible.map((run) => <RunCard key={run.id} run={run} />)}</div>
          </section>
        </div>
      )}
    </>
  );
}
