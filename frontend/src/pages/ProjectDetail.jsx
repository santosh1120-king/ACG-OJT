import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Code2, FolderOpen, ListTodo, Pencil, PlayCircle, Trash2 } from 'lucide-react';
import { useAsync } from '../hooks/useAsync';
import { projectsAPI, requirementsAPI, runsAPI } from '../services/api';
import { errorMessage, timeAgo, truncate } from '../lib/format';
import Button from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import ConfirmDialog from '../components/ui/ConfirmDialog';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';
import { useToast } from '../components/ui/Toast';
import ProjectFormModal from '../components/projects/ProjectFormModal';
import RunCard from '../components/runs/RunCard';

export default function ProjectDetail() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const data = useAsync(async () => {
    const [project, requirements, runs] = await Promise.all([projectsAPI.get(projectId), requirementsAPI.list(projectId), runsAPI.list({ project_id: projectId, limit: 5 })]);
    return { project, requirements, runs };
  }, [projectId]);

  if (data.loading && !data.data) return <LoadingState label="Loading project…" />;
  if (data.error && !data.data) {
    const missing = data.error.response?.status === 404;
    return <ErrorState title={missing ? 'Project not found' : 'Could not load the project'} message={missing ? 'It may have been deleted, or it belongs to another account.' : errorMessage(data.error)} onRetry={missing ? undefined : () => data.reload()} />;
  }

  const { project, requirements, runs } = data.data;

  const remove = async () => {
    setDeleting(true);
    try {
      await projectsAPI.remove(project.id);
      toast.success('Project deleted', project.name);
      navigate('/projects', { replace: true });
    } catch (failure) {
      toast.error('Could not delete the project', errorMessage(failure));
      setDeleting(false);
    }
  };

  return (
    <>
      <PageHeader
        breadcrumbs={[{ label: 'Projects', to: '/projects' }, { label: project.name }]}
        title={project.name}
        description={project.description || 'No description yet.'}
        actions={(
          <>
            <Button icon={Pencil} onClick={() => setEditing(true)}>Edit</Button>
            <Button icon={Code2} onClick={() => navigate(`/workspace?project=${project.id}`)}>Open workspace</Button>
            <Button variant="primary" icon={PlayCircle} onClick={() => navigate(`/runs?project=${project.id}`)}>Start run</Button>
          </>
        )}
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-6 lg:col-span-2">
          <Card>
            <CardHeader icon={PlayCircle} title="Recent runs" actions={<Link to={`/history?project=${project.id}`} className="text-secondary font-medium text-brand hover:underline">All history</Link>} />
            <div className="mt-4 space-y-3">
              {runs.length === 0 ? <EmptyState icon={PlayCircle} title="No runs yet" message="Start a run to have the agents plan and implement a requirement." /> : runs.map((run) => <RunCard key={run.id} run={run} />)}
            </div>
          </Card>
        </div>

        <div className="min-w-0 space-y-6">
          <Card>
            <CardHeader icon={FolderOpen} title="Repository" />
            <p className="mt-3 break-all rounded-md bg-sunken px-3 py-2 font-mono text-meta text-ink-2">{project.repository_path}</p>
            <dl className="mt-4 grid grid-cols-2 gap-3 text-secondary">
              <div><dt className="text-meta text-ink-3">Runs</dt><dd className="font-semibold text-ink tabular-nums">{project.run_count}</dd></div>
              <div><dt className="text-meta text-ink-3">Created</dt><dd className="font-semibold text-ink">{timeAgo(project.created_at)}</dd></div>
            </dl>
          </Card>

          <Card>
            <CardHeader icon={ListTodo} title="Requirements" actions={<Link to={`/requirements?project=${project.id}`} className="text-secondary font-medium text-brand hover:underline">Manage</Link>} />
            {requirements.length === 0 ? (
              <p className="mt-3 text-secondary text-ink-3">No requirements saved yet.</p>
            ) : (
              <ul className="mt-3 divide-y divide-line">
                {requirements.slice(0, 4).map((item) => (
                  <li key={item.id} className="py-2 first:pt-0 last:pb-0">
                    <p className="truncate text-secondary font-medium text-ink">{item.title}</p>
                    <p className="truncate text-meta text-ink-3">{truncate(item.content, 80)}</p>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card className="border-bad/30">
            <CardHeader title="Danger zone" description="Deleting removes the project and its run history, not your files." />
            <Button className="mt-3" variant="danger-soft" icon={Trash2} onClick={() => setConfirmDelete(true)}>Delete project</Button>
          </Card>
        </div>
      </div>

      <ProjectFormModal open={editing} project={project} onClose={() => setEditing(false)}
        onSaved={() => { setEditing(false); toast.success('Project updated', ''); data.reload({ silent: true }); }} />
      <ConfirmDialog open={confirmDelete} onClose={() => setConfirmDelete(false)} onConfirm={remove} loading={deleting}
        title="Delete this project?" confirmLabel="Delete project"
        message={`"${project.name}", its requirements and all run history will be permanently deleted. Files on disk stay.`} />
    </>
  );
}
