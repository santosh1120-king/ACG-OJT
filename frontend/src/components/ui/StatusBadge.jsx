import { AlertCircle, Ban, CheckCircle2, CircleDashed, Hourglass, Loader2, RotateCcw, ShieldQuestion } from 'lucide-react';
import { cn } from '../../lib/cn';

// One table drives the look of every run/task status, so a status reads the same on every screen.
export const STATUS_STYLES = {
  pending: { label: 'Pending', tone: 'bg-sunken text-ink-2', icon: CircleDashed },
  planning: { label: 'Planning', tone: 'bg-info-soft text-info', icon: Loader2, spin: true },
  running: { label: 'Running', tone: 'bg-info-soft text-info', icon: Loader2, spin: true },
  retrying: { label: 'Retrying', tone: 'bg-warn-soft text-warn', icon: RotateCcw, spin: true },
  awaiting_approval: { label: 'Awaiting approval', tone: 'bg-warn-soft text-warn', icon: ShieldQuestion },
  completed: { label: 'Completed', tone: 'bg-ok-soft text-ok', icon: CheckCircle2 },
  passed: { label: 'Passed', tone: 'bg-ok-soft text-ok', icon: CheckCircle2 },
  failed: { label: 'Failed', tone: 'bg-bad-soft text-bad', icon: AlertCircle },
  stopped: { label: 'Stopped', tone: 'bg-sunken text-ink-2', icon: Ban },
  cancelled: { label: 'Cancelled', tone: 'bg-sunken text-ink-2', icon: Ban },
  paused: { label: 'Paused', tone: 'bg-sunken text-ink-2', icon: Hourglass },
};

/** A small pill showing a run or task status with an icon, so state is never conveyed by color alone. */
export default function StatusBadge({ status, className, label }) {
  const style = STATUS_STYLES[status] || { label: status || 'Unknown', tone: 'bg-sunken text-ink-2', icon: CircleDashed };
  const Icon = style.icon;
  return (
    <span className={cn('inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-meta font-semibold', style.tone, className)}>
      <Icon className={cn('h-3.5 w-3.5', style.spin && 'animate-spin')} aria-hidden="true" />
      {label || style.label}
    </span>
  );
}
