import { Link } from 'react-router-dom';
import { cn } from '../../lib/cn';

const tones = {
  brand: 'bg-brand-soft text-brand',
  ok: 'bg-ok-soft text-ok',
  warn: 'bg-warn-soft text-warn',
  bad: 'bg-bad-soft text-bad',
  info: 'bg-info-soft text-info',
};

/** A key number with an icon. When `to` is given the whole card links to the page that explains it. */
export default function MetricCard({ icon: Icon, label, value, hint, tone = 'brand', to }) {
  const body = (
    <>
      <div className="flex items-center justify-between">
        <span className="text-secondary font-medium text-ink-2">{label}</span>
        <span className={cn('grid h-8 w-8 place-items-center rounded-lg', tones[tone])}>
          <Icon className="h-4 w-4" aria-hidden="true" />
        </span>
      </div>
      <p className="mt-3 text-3xl font-semibold tracking-tight text-ink tabular-nums">{value}</p>
      {hint ? <p className="mt-1 text-meta text-ink-3">{hint}</p> : null}
    </>
  );
  const shell = 'block rounded-card border border-line bg-surface p-5 shadow-card';
  return to ? (
    <Link to={to} className={cn(shell, 'transition-colors hover:border-line-strong hover:bg-sunken/60')}>{body}</Link>
  ) : (
    <div className={shell}>{body}</div>
  );
}
