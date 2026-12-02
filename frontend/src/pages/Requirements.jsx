import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { FileText, ListTodo, Pencil, PenLine, PlayCircle, Plus, Trash2, Upload } from 'lucide-react';
import { useAsync } from '../hooks/useAsync';
import { useProjectSelection } from '../hooks/useProjectSelection';
import { requirementsAPI } from '../services/api';
import { cn } from '../lib/cn';
import { errorMessage, timeAgo, truncate } from '../lib/format';
import Button from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import ConfirmDialog from '../components/ui/ConfirmDialog';
import { Field, Input, Textarea } from '../components/ui/Field';
import IconButton from '../components/ui/IconButton';
import Modal from '../components/ui/Modal';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';
import { useToast } from '../components/ui/Toast';
import ProjectSelect from '../components/projects/ProjectSelect';

const ACCEPT = '.txt,.md,.markdown,.rst,.json,.csv,.yaml,.yml,.docx,.pdf';
const MAX_CONTENT = 50000;

function RequirementEditor({ open, requirement, projectId, onClose, onSaved }) {
  const editing = Boolean(requirement);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const [seed, setSeed] = useState(null);

  // Reset the form each time the dialog opens for a different requirement.
  if (open && seed !== (requirement?.id ?? 'new')) {
    setSeed(requirement?.id ?? 'new');
    setTitle(requirement?.title || '');
    setContent(requirement?.content || '');
    setError('');
  }
  if (!open && seed !== null) setSeed(null);

  const submit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      const payload = { title: title.trim(), content: content.trim() };
      const saved = editing ? await requirementsAPI.update(projectId, requirement.id, payload) : await requirementsAPI.create(projectId, payload);
      onSaved(saved, editing);
    } catch (failure) {
      setError(errorMessage(failure, 'Could not save the requirement.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} dismissible={!saving} size="lg" title={editing ? 'Edit requirement' : 'New requirement'}
      description="Describe what should be built. The planner turns this into tasks."
      footer={<><Button onClick={onClose} disabled={saving}>Cancel</Button><Button variant="primary" type="submit" form="requirement-form" loading={saving}>{editing ? 'Save changes' : 'Save requirement'}</Button></>}>
      <form id="requirement-form" onSubmit={submit} className="space-y-4">
        <Field label="Title" required>{(props) => <Input {...props} data-autofocus value={title} onChange={(event) => setTitle(event.target.value)} maxLength={200} placeholder="e.g. Password reset flow" />}</Field>
        <Field label="Requirement" required hint={`${content.length.toLocaleString()} / ${MAX_CONTENT.toLocaleString()} characters. At least 10.`}>
          {(props) => <Textarea {...props} rows={12} value={content} onChange={(event) => setContent(event.target.value)} maxLength={MAX_CONTENT} className="font-mono text-code" placeholder="As a user I can reset my password by email…" />}
        </Field>
        {error ? <p role="alert" className="rounded-control bg-bad-soft p-3 text-secondary text-bad">{error}</p> : null}
      </form>
    </Modal>
  );
}

export default function Requirements() {
  const navigate = useNavigate();
  const toast = useToast();
  const { projects, list, selected, select } = useProjectSelection();
  const items = useAsync(() => (selected ? requirementsAPI.list(selected.id) : Promise.resolve([])), [selected?.id]);
  const [editor, setEditor] = useState({ open: false, requirement: null });
  const [toDelete, setToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef(null);

  const upload = async (file) => {
    if (!file || !selected) return;
    setUploading(true);
    try {
      const created = await requirementsAPI.upload(selected.id, file);
      toast.success('Document processed', created.truncated ? `Saved "${created.title}". It was longer than ${MAX_CONTENT.toLocaleString()} characters, so the end was cut off.` : `Saved "${created.title}" as a requirement.`);
      items.reload({ silent: true });
    } catch (failure) {
      toast.error('Upload failed', errorMessage(failure, 'The document could not be processed.'));
    } finally {
      setUploading(false);
      if (fileInput.current) fileInput.current.value = '';
    }
  };

  const remove = async () => {
    setDeleting(true);
    try {
      await requirementsAPI.remove(selected.id, toDelete.id);
      toast.success('Requirement deleted', toDelete.title);
      setToDelete(null);
      items.reload({ silent: true });
    } catch (failure) {
      toast.error('Could not delete', errorMessage(failure));
    } finally {
      setDeleting(false);
    }
  };

  const planWithAgent = (requirement) => navigate(`/runs?project=${selected.id}`, { state: { requirement: requirement.content, title: requirement.title } });

  if (projects.loading && !projects.data) return <LoadingState label="Loading…" />;
  if (projects.error && !projects.data) return <ErrorState message={errorMessage(projects.error)} onRetry={() => projects.reload()} />;

  return (
    <>
      <PageHeader
        title="Requirements"
        description="Write requirements or upload a product document. Each one can be handed to the planner."
        actions={selected ? (
          <>
            <Button icon={Upload} loading={uploading} onClick={() => fileInput.current?.click()}>Upload document</Button>
            <Button variant="primary" icon={Plus} onClick={() => setEditor({ open: true, requirement: null })}>New requirement</Button>
          </>
        ) : null}
      />

      {list.length === 0 ? (
        <Card padded={false}><EmptyState icon={ListTodo} title="Create a project first" message="Requirements belong to a project."
          action={<Link to="/projects/new"><Button variant="primary" icon={Plus}>Create project</Button></Link>} /></Card>
      ) : (
        <div className="space-y-5">
          <ProjectSelect projects={list} value={selected?.id} onChange={select} className="max-w-xs" />

          <input ref={fileInput} type="file" accept={ACCEPT} className="sr-only" aria-label="Upload a requirements document" tabIndex={-1}
            onChange={(event) => upload(event.target.files?.[0])} />
          <div
            onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => { event.preventDefault(); setDragging(false); upload(event.dataTransfer.files?.[0]); }}
            className={cn('flex flex-wrap items-center justify-between gap-3 rounded-card border-2 border-dashed px-5 py-4 transition-colors', dragging ? 'border-brand bg-brand-soft' : 'border-line-strong bg-surface')}
          >
            <div className="flex items-center gap-3">
              <span className="grid h-10 w-10 place-items-center rounded-lg bg-sunken text-ink-2"><FileText className="h-5 w-5" aria-hidden="true" /></span>
              <div>
                <p className="text-secondary font-medium text-ink">Drop a document here to extract its text</p>
                <p className="text-meta text-ink-3">.txt, .md, .docx or .pdf up to 2 MB. The text is stored as a requirement you can edit.</p>
              </div>
            </div>
            <Button size="sm" icon={Upload} loading={uploading} onClick={() => fileInput.current?.click()}>Choose file</Button>
          </div>

          {items.loading && !items.data ? <LoadingState label="Loading requirements…" /> : null}
          {items.error && !items.data ? <ErrorState title="Could not load requirements" message={errorMessage(items.error)} onRetry={() => items.reload()} /> : null}
          {items.data && items.data.length === 0 ? (
            <Card padded={false}><EmptyState icon={ListTodo} title="No requirements yet" message="Write one, or upload a document and edit the extracted text."
              action={<Button variant="primary" icon={PenLine} onClick={() => setEditor({ open: true, requirement: null })}>Write a requirement</Button>} /></Card>
          ) : null}
          {items.data?.length ? (
            <ul className="grid gap-4 lg:grid-cols-2">
              {items.data.map((requirement) => (
                <li key={requirement.id}>
                  <Card className="flex h-full flex-col">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="truncate text-card-title text-ink">{requirement.title}</h3>
                        <p className="text-meta text-ink-3">
                          {requirement.source === 'upload' ? `Uploaded${requirement.filename ? ` · ${requirement.filename}` : ''}` : 'Written in app'} · updated {timeAgo(requirement.updated_at || requirement.created_at)}
                        </p>
                      </div>
                      <div className="flex shrink-0">
                        <IconButton label={`Edit ${requirement.title}`} icon={Pencil} size="sm" onClick={() => setEditor({ open: true, requirement })} />
                        <IconButton label={`Delete ${requirement.title}`} icon={Trash2} size="sm" onClick={() => setToDelete(requirement)} />
                      </div>
                    </div>
                    <p className="mt-3 line-clamp-4 flex-1 whitespace-pre-line text-secondary text-ink-2">{truncate(requirement.content, 360)}</p>
                    <div className="mt-4 flex items-center justify-between">
                      <span className="text-meta text-ink-3">{requirement.content.length.toLocaleString()} characters</span>
                      <Button size="sm" variant="primary" icon={PlayCircle} onClick={() => planWithAgent(requirement)}>Plan with agent</Button>
                    </div>
                  </Card>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      )}

      <RequirementEditor open={editor.open} requirement={editor.requirement} projectId={selected?.id} onClose={() => setEditor({ open: false, requirement: null })}
        onSaved={(saved, wasEditing) => { setEditor({ open: false, requirement: null }); toast.success(wasEditing ? 'Requirement updated' : 'Requirement saved', saved.title); items.reload({ silent: true }); }} />
      <ConfirmDialog open={Boolean(toDelete)} onClose={() => setToDelete(null)} onConfirm={remove} loading={deleting} title="Delete this requirement?" confirmLabel="Delete"
        message={toDelete ? `"${toDelete.title}" will be permanently deleted. Runs that already used it are not affected.` : ''} />
    </>
  );
}
