import { useEffect, useState } from 'react';
import { projectsAPI, systemAPI } from '../../services/api';
import { errorMessage } from '../../lib/format';
import Button from '../ui/Button';
import { Field, Input, Textarea } from '../ui/Field';
import Modal from '../ui/Modal';

/** Create a project, or edit one when `project` is given. Server-side validation errors are shown inline. */
export default function ProjectFormModal({ open, project, onClose, onSaved }) {
  const editing = Boolean(project);
  const [values, setValues] = useState({ name: '', description: '', repository_path: '' });
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const [root, setRoot] = useState('');

  useEffect(() => {
    if (!open) return;
    setValues({ name: project?.name || '', description: project?.description || '', repository_path: project?.repository_path || '' });
    setError('');
    systemAPI.status().then((status) => setRoot(status.agent.workspace_root)).catch(() => setRoot(''));
  }, [open, project]);

  const set = (key) => (event) => setValues((current) => ({ ...current, [key]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault();
    setError('');
    setSaving(true);
    try {
      const payload = { name: values.name.trim(), description: values.description.trim(), repository_path: values.repository_path.trim() };
      const saved = editing ? await projectsAPI.update(project.id, payload) : await projectsAPI.create(payload);
      onSaved(saved, editing);
    } catch (failure) {
      setError(errorMessage(failure, 'Could not save the project.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      dismissible={!saving}
      title={editing ? 'Edit project' : 'Create project'}
      description={editing ? 'Update the project details.' : 'Register a repository folder for the agents to work in.'}
      footer={(
        <>
          <Button onClick={onClose} disabled={saving}>Cancel</Button>
          <Button variant="primary" type="submit" form="project-form" loading={saving}>{editing ? 'Save changes' : 'Create project'}</Button>
        </>
      )}
    >
      <form id="project-form" onSubmit={submit} className="space-y-4">
        <Field label="Project name" required>
          {(props) => <Input {...props} data-autofocus value={values.name} onChange={set('name')} maxLength={140} placeholder="e.g. Inventory service" />}
        </Field>
        <Field label="Description" hint="Optional. Helps you tell projects apart.">
          {(props) => <Textarea {...props} rows={3} value={values.description} onChange={set('description')} maxLength={4000} />}
        </Field>
        <Field label="Repository folder" required hint={root ? `Must be an existing folder inside ${root}` : 'Must be an existing folder inside the server workspace root.'}>
          {(props) => <Input {...props} className="font-mono" value={values.repository_path} onChange={set('repository_path')} placeholder={root ? `${root}/my-repo` : '/srv/agent-workspaces/my-repo'} />}
        </Field>
        {error ? <p role="alert" className="rounded-control bg-bad-soft p-3 text-secondary text-bad">{error}</p> : null}
      </form>
    </Modal>
  );
}
