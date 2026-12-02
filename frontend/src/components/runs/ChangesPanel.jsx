import { FileDiff } from 'lucide-react';
import { cn } from '../../lib/cn';
import DiffViewer from '../code/DiffViewer';
import { EmptyState } from '../ui/States';

/** The code the Coder Agent produced, per task attempt, with whether it was applied in the sandbox. */
export default function ChangesPanel({ patches, tasks }) {
  if (!patches.length) {
    return <EmptyState icon={FileDiff} title="No code changes yet" message="Patches appear here once the Coder Agent has prepared them." />;
  }
  const titleOf = (taskId) => tasks.find((task) => task.task_id === taskId)?.title || taskId;
  return (
    <div className="space-y-6">
      {patches.map((patch, index) => (
        <section key={`${patch.task_id}-${patch.attempt}-${index}`}>
          <header className="mb-2.5 flex flex-wrap items-center gap-2">
            <h3 className="text-secondary font-semibold text-ink">{titleOf(patch.task_id)}</h3>
            <span className="text-meta text-ink-3">attempt {patch.attempt + 1}</span>
            <span className={cn('rounded-full px-2 py-0.5 text-meta font-semibold', patch.applied === true ? 'bg-ok-soft text-ok' : patch.applied === false ? 'bg-bad-soft text-bad' : 'bg-sunken text-ink-3')}>
              {patch.applied === true ? 'Applied in sandbox' : patch.applied === false ? 'Could not be applied' : 'Not applied yet'}
            </span>
          </header>
          {patch.summary ? <p className="mb-2.5 text-secondary text-ink-2">{patch.summary}</p> : null}
          <DiffViewer patch={patch.patch} />
        </section>
      ))}
    </div>
  );
}
