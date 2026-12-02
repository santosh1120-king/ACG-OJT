import { AlertCircle, Ban, Check, CircleDashed, Hourglass, Loader2, RotateCcw, SkipForward } from 'lucide-react';
import { cn } from '../../lib/cn';

const STATE = {
  pending: { icon: CircleDashed, ring: 'border-line text-ink-3 bg-surface', text: 'text-ink-3', caption: 'Pending' },
  running: { icon: Loader2, ring: 'border-info bg-info-soft text-info', text: 'text-info', caption: 'Running', spin: true },
  waiting: { icon: Hourglass, ring: 'border-warn bg-warn-soft text-warn', text: 'text-warn', caption: 'Waiting for you' },
  retrying: { icon: RotateCcw, ring: 'border-warn bg-warn-soft text-warn', text: 'text-warn', caption: 'Retrying', spin: true },
  done: { icon: Check, ring: 'border-ok bg-ok text-on-brand', text: 'text-ok', caption: 'Done' },
  failed: { icon: AlertCircle, ring: 'border-bad bg-bad-soft text-bad', text: 'text-bad', caption: 'Failed' },
  skipped: { icon: SkipForward, ring: 'border-line text-ink-3 bg-sunken', text: 'text-ink-3', caption: 'Not needed' },
};

/** The agent pipeline: one node per stage, with a distinct look (and caption) for every state. */
export default function WorkflowPipeline({ stages, className }) {
  return (
    <ol className={cn('grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-8', className)} aria-label="Agent workflow stages">
      {stages.map((stage, index) => {
        const style = STATE[stage.state] || STATE.pending;
        const Icon = stage.state === 'failed' && stage.id === 'approval' ? Ban : style.icon;
        const caption = stage.state === 'failed' && stage.id === 'approval' ? 'Rejected' : style.caption;
        return (
          <li key={stage.id} className="relative flex flex-col items-center gap-2 text-center" aria-current={stage.state === 'running' || stage.state === 'waiting' ? 'step' : undefined}>
            {index > 0 ? <span aria-hidden="true" className={cn('absolute right-1/2 top-[1.1rem] hidden h-0.5 w-full xl:block', stage.state === 'pending' ? 'bg-line' : 'bg-ok/50')} /> : null}
            <span className={cn('relative z-10 grid h-9 w-9 place-items-center rounded-full border-2', style.ring)}>
              <Icon className={cn('h-4 w-4', style.spin && 'animate-spin')} aria-hidden="true" />
            </span>
            <span>
              <span className={cn('block text-secondary font-semibold', stage.state === 'pending' || stage.state === 'skipped' ? 'text-ink-3' : 'text-ink')}>{stage.label}</span>
              <span className={cn('block text-meta font-medium', style.text)}>{caption}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}
