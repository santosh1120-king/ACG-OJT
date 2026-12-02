import { AlertTriangle, Inbox, Loader2, RefreshCw } from 'lucide-react';
import { cn } from '../../lib/cn';
import Button from './Button';

export function Spinner({ className }) {
  return <Loader2 className={cn('h-4 w-4 animate-spin', className)} aria-hidden="true" />;
}

/** A placeholder block shown while content loads. */
export function Skeleton({ className }) {
  return <div aria-hidden="true" className={cn('animate-pulse-soft rounded-md bg-sunken', className)} />;
}

/** Centered spinner with a label, for a region or whole page that is loading. */
export function LoadingState({ label = 'Loading…', className }) {
  return (
    <div role="status" className={cn('flex flex-col items-center justify-center gap-3 py-16 text-ink-3', className)}>
      <Loader2 className="h-6 w-6 animate-spin text-brand" aria-hidden="true" />
      <p className="text-secondary">{label}</p>
    </div>
  );
}

/** Explains that something failed and, when possible, offers a retry. */
export function ErrorState({ title = 'Something went wrong', message, onRetry, className }) {
  return (
    <div role="alert" className={cn('flex flex-col items-center gap-3 rounded-card border border-bad/30 bg-bad-soft px-6 py-10 text-center', className)}>
      <AlertTriangle className="h-6 w-6 text-bad" aria-hidden="true" />
      <div>
        <p className="text-card-title text-ink">{title}</p>
        {message ? <p className="mx-auto mt-1 max-w-md text-secondary text-ink-2">{message}</p> : null}
      </div>
      {onRetry ? <Button size="sm" icon={RefreshCw} onClick={onRetry}>Try again</Button> : null}
    </div>
  );
}

/** Friendly message for a list or page with nothing in it yet, with the next step as an action. */
export function EmptyState({ icon: Icon = Inbox, title, message, action, className }) {
  return (
    <div className={cn('flex flex-col items-center gap-3 px-6 py-12 text-center', className)}>
      <span className="grid h-12 w-12 place-items-center rounded-full bg-sunken text-ink-3"><Icon className="h-6 w-6" aria-hidden="true" /></span>
      <div>
        <p className="text-card-title text-ink">{title}</p>
        {message ? <p className="mx-auto mt-1 max-w-md text-secondary text-ink-3">{message}</p> : null}
      </div>
      {action}
    </div>
  );
}
