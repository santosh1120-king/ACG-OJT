import { cn } from '../../lib/cn';

/** A bordered surface. Use `padded={false}` when the content (a table, an editor) should touch the edges. */
export function Card({ className, padded = true, as: Tag = 'div', children, ...rest }) {
  return (
    <Tag className={cn('rounded-card border border-line bg-surface shadow-card', padded && 'p-5', className)} {...rest}>
      {children}
    </Tag>
  );
}

/** A title row for a card: heading, optional description, and optional actions on the right. */
export function CardHeader({ title, description, actions, className, icon: Icon }) {
  return (
    <div className={cn('flex items-start justify-between gap-3', className)}>
      <div className="min-w-0">
        <h2 className="flex items-center gap-2 text-card-title text-ink">
          {Icon ? <Icon className="h-4 w-4 text-ink-3" aria-hidden="true" /> : null}
          <span className="truncate">{title}</span>
        </h2>
        {description ? <p className="mt-0.5 text-secondary text-ink-3">{description}</p> : null}
      </div>
      {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
    </div>
  );
}
