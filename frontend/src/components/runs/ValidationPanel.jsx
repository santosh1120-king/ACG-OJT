import { CheckCircle2, XCircle } from 'lucide-react';
import { cn } from '../../lib/cn';
import { formatDuration } from '../../lib/format';
import { EmptyState } from '../ui/States';
import { FlaskConical } from 'lucide-react';

/** Every validation attempt with each command's exit code, duration and captured output. */
export default function ValidationPanel({ validations, tasks }) {
  if (!validations.length) {
    return <EmptyState icon={FlaskConical} title="No validation results yet" message="Results appear here once the validator has run commands in the sandbox." />;
  }
  const titleOf = (taskId) => tasks.find((task) => task.task_id === taskId)?.title || taskId;
  return (
    <div className="space-y-4">
      {validations.map((record, index) => (
        <section key={`${record.task_id}-${record.attempt}-${index}`} className="overflow-hidden rounded-card border border-line">
          <header className="flex flex-wrap items-center gap-2 bg-sunken px-4 py-2.5">
            {record.passed ? <CheckCircle2 className="h-4 w-4 text-ok" aria-hidden="true" /> : <XCircle className="h-4 w-4 text-bad" aria-hidden="true" />}
            <h3 className="text-secondary font-semibold text-ink">{titleOf(record.task_id)}</h3>
            <span className="text-meta text-ink-3">attempt {record.attempt + 1}</span>
            <span className={cn('ml-auto text-meta font-semibold', record.passed ? 'text-ok' : 'text-bad')}>{record.passed ? 'Passed' : 'Failed'}</span>
          </header>
          <div className="space-y-3 p-4">
            <p className="text-secondary text-ink-2">{record.summary}</p>
            {record.results.length === 0 ? <p className="text-meta text-ink-3">No commands ran for this attempt.</p> : null}
            {record.results.map((result, resultIndex) => (
              <div key={resultIndex} className="overflow-hidden rounded-control bg-code">
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-white/10 px-3 py-2 font-mono text-code text-code-ink">
                  <span className="text-nav-muted">$</span><span className="break-all">{result.command}</span>
                  <span className={cn('ml-auto rounded px-1.5 py-px text-meta font-bold', result.exit_code === 0 ? 'bg-ok/20 text-ok' : 'bg-bad/20 text-bad')}>
                    {result.timed_out ? 'timed out' : `exit ${result.exit_code}`}
                  </span>
                  <span className="text-meta text-nav-muted">{formatDuration(result.duration_ms)}</span>
                </div>
                {result.stdout || result.stderr ? (
                  <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words p-3 font-mono text-code text-code-ink">
                    {result.stdout}{result.stderr ? <span className="text-bad">{result.stderr}</span> : null}
                  </pre>
                ) : <p className="p-3 text-meta text-nav-muted">No output.</p>}
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
