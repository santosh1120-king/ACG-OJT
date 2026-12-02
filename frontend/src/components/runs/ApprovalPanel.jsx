import { useState } from 'react';
import { Check, MessageSquare, ShieldQuestion, X } from 'lucide-react';
import { runsAPI } from '../../services/api';
import { errorMessage } from '../../lib/format';
import Button from '../ui/Button';
import ConfirmDialog from '../ui/ConfirmDialog';
import { Field, Textarea } from '../ui/Field';
import { useToast } from '../ui/Toast';

/**
 * The human-in-the-loop gate. Approving starts real execution (it changes files), so it asks first.
 * Requesting changes needs notes, because the planner uses them to revise the plan.
 */
export default function ApprovalPanel({ run, onDecided, compact = false }) {
  const toast = useToast();
  const [notes, setNotes] = useState('');
  const [pending, setPending] = useState(null); // 'approve' | 'reject'
  const [busy, setBusy] = useState(null);
  const [notesError, setNotesError] = useState('');

  const send = async (kind) => {
    setBusy(kind);
    try {
      const decision = kind === 'approve' ? { approved: true } : kind === 'changes' ? { request_changes: true } : { approved: false };
      const updated = await runsAPI.decide(run.id, decision, notes.trim());
      toast.success(kind === 'approve' ? 'Plan approved' : kind === 'changes' ? 'Changes requested' : 'Run rejected',
        kind === 'approve' ? 'The agents are now executing in the sandbox.' : kind === 'changes' ? 'The planner is revising the plan.' : 'The run was stopped. Nothing was executed.');
      setPending(null);
      setNotes('');
      onDecided?.(updated);
    } catch (failure) {
      toast.error('Could not record your decision', errorMessage(failure));
      setPending(null);
    } finally {
      setBusy(null);
    }
  };

  const requestChanges = () => {
    if (!notes.trim()) { setNotesError('Describe the changes you want so the planner can revise the plan.'); return; }
    setNotesError('');
    send('changes');
  };

  return (
    <section aria-label="Plan approval" className="rounded-card border border-warn/40 bg-warn-soft/50 p-5">
      <div className="flex items-start gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-warn-soft text-warn"><ShieldQuestion className="h-5 w-5" aria-hidden="true" /></span>
        <div>
          <h2 className="text-card-title text-ink">Your approval is needed</h2>
          <p className="text-secondary text-ink-2">
            The planner proposed {run.tasks.length} {run.tasks.length === 1 ? 'task' : 'tasks'}. Nothing has been changed yet. Approving lets the agents write code and run commands in the Docker sandbox against <span className="font-mono text-ink">{run.repository_path}</span>.
          </p>
        </div>
      </div>
      {!compact ? (
        <div className="mt-4">
          <Field label="Reviewer notes" error={notesError} hint="Optional when approving or rejecting. Required to request changes.">
            {(props) => <Textarea {...props} rows={3} value={notes} onChange={(event) => { setNotes(event.target.value); setNotesError(''); }} placeholder="e.g. Split the database change into its own task and add a migration test." />}
          </Field>
        </div>
      ) : null}
      <div className="mt-4 flex flex-wrap gap-2">
        <Button variant="success" icon={Check} onClick={() => setPending('approve')} disabled={Boolean(busy)}>Approve and run</Button>
        {!compact ? <Button icon={MessageSquare} onClick={requestChanges} loading={busy === 'changes'} disabled={Boolean(busy) && busy !== 'changes'}>Request changes</Button> : null}
        <Button variant="danger-soft" icon={X} onClick={() => setPending('reject')} disabled={Boolean(busy)}>Reject</Button>
      </div>

      <ConfirmDialog open={pending === 'approve'} onClose={() => setPending(null)} onConfirm={() => send('approve')} loading={busy === 'approve'} tone="primary"
        title="Approve and run this plan?" confirmLabel="Approve and run"
        message="The agents will modify files in the project repository and execute commands in Docker. You can review every change afterwards." />
      <ConfirmDialog open={pending === 'reject'} onClose={() => setPending(null)} onConfirm={() => send('reject')} loading={busy === 'reject'}
        title="Reject this run?" confirmLabel="Reject run" message="The run will stop and nothing will be executed. You can start a new run at any time." />
    </section>
  );
}
