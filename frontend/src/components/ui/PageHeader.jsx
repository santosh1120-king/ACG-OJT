import { ChevronRight } from 'lucide-react';
import { Link } from 'react-router-dom';

/** Title, description, optional breadcrumb trail and page-level actions. */
export default function PageHeader({ title, description, actions, breadcrumbs, children }) {
  return (
    <header className="mb-6">
      {breadcrumbs?.length ? (
        <nav aria-label="Breadcrumb" className="mb-2">
          <ol className="flex flex-wrap items-center gap-1 text-meta text-ink-3">
            {breadcrumbs.map((crumb, index) => (
              <li key={`${crumb.label}-${index}`} className="flex items-center gap-1">
                {index > 0 ? <ChevronRight className="h-3 w-3" aria-hidden="true" /> : null}
                {crumb.to ? <Link to={crumb.to} className="rounded hover:text-ink hover:underline">{crumb.label}</Link>
                  : <span aria-current="page" className="font-medium text-ink-2">{crumb.label}</span>}
              </li>
            ))}
          </ol>
        </nav>
      ) : null}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-page-title text-ink">{title}</h1>
          {description ? <p className="mt-1 max-w-2xl text-body text-ink-3">{description}</p> : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      {children}
    </header>
  );
}
