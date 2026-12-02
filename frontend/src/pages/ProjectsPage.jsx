import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { FolderKanban, Plus } from 'lucide-react';
import { useAsync } from '../hooks/useAsync';
import { projectsAPI } from '../services/api';
import { errorMessage } from '../lib/format';
import Button from '../components/ui/Button';
import ConfirmDialog from '../components/ui/ConfirmDialog';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';
import { useToast } from '../components/ui/Toast';
import ProjectCard from '../components/projects/ProjectCard';
import ProjectFormModal from '../components/projects/ProjectFormModal';
import { Card } from '../components/ui/Card';

export default function ProjectsPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const toast = useToast();
  const projects = useAsync(() => projectsAPI.list(), []);
  const [form, setForm] = useState({ open: false, project: null });
  const [toDelete, setToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  // The /projects/new route opens the create dialog straight away.
  useEffect(() => {
    if (location.pathname === '/projects/new') setForm({ open: true, project: null });
  }, [location.pathname]);

  const closeForm = () => {
    setForm({ open: false, project: null });
    if (location.pathname === '/projects/new') navigate('/projects', { replace: true });
  };

  const saved = (project, wasEditing) => {
    closeForm();
    toast.success(wasEditing ? 'Project updated' : 'Project created', project.name);
    projects.reload({ silent: true });
  };

  const confirmDelete = async () => {
    setDeleting(true);
    try {
      await projectsAPI.remove(toDelete.id);
      toast.success('Project deleted', `${toDelete.name} and its run history were removed. Files on disk were not touched.`);
      setToDelete(null);
      projects.reload({ silent: true });
    } catch (failure) {
      toast.error('Could not delete the project', errorMessage(failure));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Projects"
        description="Each project points at a repository folder the agents can plan, edit and test."
        actions={<Button variant="primary" icon={Plus} onClick={() => setForm({ open: true, project: null })}>New project</Button>}
      />

      {projects.loading && !projects.data ? <LoadingState label="Loading projects…" /> : null}
      {projects.error && !projects.data ? <ErrorState title="Could not load projects" message={errorMessage(projects.error)} onRetry={() => projects.reload()} /> : null}
      {projects.data && projects.data.length === 0 ? (
        <Card padded={false}>
          <EmptyState icon={FolderKanban} title="No projects yet" message="Create a project to link a repository folder, save requirements and run the agents against it."
            action={<Button variant="primary" icon={Plus} onClick={() => setForm({ open: true, project: null })}>Create your first project</Button>} />
        </Card>
      ) : null}
      {projects.data?.length ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 [&>*]:min-w-0">
          {projects.data.map((project) => (
            <ProjectCard key={project.id} project={project} onEdit={(item) => setForm({ open: true, project: item })} onDelete={setToDelete} />
          ))}
        </div>
      ) : null}

      <ProjectFormModal open={form.open} project={form.project} onClose={closeForm} onSaved={saved} />
      <ConfirmDialog
        open={Boolean(toDelete)}
        onClose={() => setToDelete(null)}
        onConfirm={confirmDelete}
        loading={deleting}
        title="Delete this project?"
        confirmLabel="Delete project"
        message={toDelete ? `"${toDelete.name}", its requirements and all of its run history will be permanently deleted. The repository folder and its files stay on disk.` : ''}
      />
    </>
  );
}
