import { useEffect, useRef, useState } from 'react';
import { cn } from '../../lib/cn';
import { eventMeta } from '../../lib/workflow';

const TONE = { ok: 'text-ok', bad: 'text-bad', warn: 'text-warn', info: 'text-info', neutral: 'text-code-ink' };
const pad = (value) => String(value).padStart(2, '0');
const clock = (iso) => { const date = new Date(iso); return `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`; };

/** A terminal-style log of every event, following new lines as they arrive unless the user scrolls up. */
export default function RunLog({ events, className }) {
  const box = useRef(null);
  const [follow, setFollow] = useState(true);

  useEffect(() => {
    if (follow && box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [events, follow]);

  const onScroll = () => {
    const el = box.current;
    if (!el) return;
    setFollow(el.scrollHeight - el.scrollTop - el.clientHeight < 24);
  };

  return (
    <div className={cn('relative overflow-hidden rounded-card bg-code', className)}>
      <div ref={box} onScroll={onScroll} role="log" aria-label="Execution log" aria-live="off" tabIndex={0} className="h-[26rem] overflow-auto p-4 font-mono text-code text-code-ink">
        {events.length === 0 ? <p className="text-nav-muted">Waiting for agent activity…</p> : null}
        {events.map((event) => {
          const meta = eventMeta(event.event_type);
          return (
            <div key={event.id} className="whitespace-pre-wrap break-words">
              <span className="text-nav-muted">{clock(event.created_at)} </span>
              <span className={cn('font-semibold uppercase', TONE[meta.tone])}>[{event.agent}] </span>
              <span>{event.message}</span>
            </div>
          );
        })}
      </div>
      {!follow ? (
        <button type="button" onClick={() => setFollow(true)} className="absolute bottom-3 right-4 rounded-full bg-brand px-3 py-1 text-meta font-semibold text-on-brand shadow-pop">Jump to latest</button>
      ) : null}
    </div>
  );
}
