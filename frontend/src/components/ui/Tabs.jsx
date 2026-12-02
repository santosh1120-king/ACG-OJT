import { useId } from 'react';
import { cn } from '../../lib/cn';

/** Accessible tab bar (arrow keys move between tabs). Render the selected panel yourself with role="tabpanel". */
export function Tabs({ tabs, value, onChange, className, label = 'Sections' }) {
  const group = useId();
  const onKeyDown = (event, index) => {
    const delta = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!delta) return;
    event.preventDefault();
    const next = tabs[(index + delta + tabs.length) % tabs.length];
    onChange(next.id);
    document.getElementById(`${group}-tab-${next.id}`)?.focus();
  };
  return (
    <div role="tablist" aria-label={label} className={cn('no-scrollbar flex gap-1 overflow-x-auto border-b border-line', className)}>
      {tabs.map((tab, index) => {
        const active = tab.id === value;
        return (
          <button
            key={tab.id}
            id={`${group}-tab-${tab.id}`}
            role="tab"
            type="button"
            aria-selected={active}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(tab.id)}
            onKeyDown={(event) => onKeyDown(event, index)}
            className={cn(
              '-mb-px flex shrink-0 items-center gap-2 border-b-2 px-3.5 py-2.5 text-secondary font-medium transition-colors',
              active ? 'border-brand text-brand' : 'border-transparent text-ink-3 hover:text-ink',
            )}
          >
            {tab.icon ? <tab.icon className="h-4 w-4" aria-hidden="true" /> : null}
            {tab.label}
            {tab.count != null ? (
              <span className={cn('rounded-full px-1.5 py-px text-meta font-semibold tabular-nums', active ? 'bg-brand-soft text-brand' : 'bg-sunken text-ink-3')}>{tab.count}</span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
