import {
  AlertCircle, Ban, Bug, Check, Circle, Code2, Database, FilePlus, FileText, FlaskConical, Layers, ListTodo, MessageSquare, Play, RotateCcw, ShieldQuestion, Terminal,
} from 'lucide-react';
import { cn } from '../../lib/cn';
import { eventMeta } from '../../lib/workflow';
import { formatDateTime, timeAgo } from '../../lib/format';

const ICONS = {
  play: Play, database: Database, list: ListTodo, layers: Layers, shield: ShieldQuestion, check: Check, ban: Ban, message: MessageSquare,
  code: Code2, alert: AlertCircle, 'file-plus': FilePlus, file: FileText, terminal: Terminal, flask: FlaskConical, bug: Bug, retry: RotateCcw, dot: Circle,
};
const TONES = {
  ok: 'bg-ok-soft text-ok', bad: 'bg-bad-soft text-bad', warn: 'bg-warn-soft text-warn', info: 'bg-info-soft text-info', neutral: 'bg-sunken text-ink-2',
};

/** A vertical timeline of workflow events. `compact` hides the long messages (used in the dashboard feed). */
export default function EventTimeline({ events, newestFirst = true, compact = false, emptyText = 'No activity yet.', className }) {
  const ordered = newestFirst ? [...events].reverse() : events;
  if (!ordered.length) return <p className="py-6 text-center text-secondary text-ink-3">{emptyText}</p>;
  return (
    <ol className={cn('relative space-y-4', className)}>
      <span aria-hidden="true" className="absolute bottom-2 left-[0.9rem] top-2 w-px bg-line" />
      {ordered.map((event) => {
        const meta = eventMeta(event.event_type);
        const Icon = ICONS[meta.icon] || Circle;
        return (
          <li key={event.id} className="relative flex gap-3">
            <span className={cn('relative z-10 grid h-[1.85rem] w-[1.85rem] shrink-0 place-items-center rounded-full', TONES[meta.tone])}><Icon className="h-3.5 w-3.5" aria-hidden="true" /></span>
            <div className="min-w-0 flex-1 pt-0.5">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                <p className="text-secondary font-medium text-ink">{meta.label}{event.agent && !compact ? <span className="font-normal text-ink-3"> · {event.agent}</span> : null}</p>
                <time dateTime={event.created_at} title={formatDateTime(event.created_at)} className="text-meta text-ink-3">{timeAgo(event.created_at)}</time>
              </div>
              {event.message && !compact ? <p className="break-words text-secondary text-ink-2">{event.message}</p> : null}
              {compact && event.message ? <p className="truncate text-meta text-ink-3">{event.message}</p> : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
