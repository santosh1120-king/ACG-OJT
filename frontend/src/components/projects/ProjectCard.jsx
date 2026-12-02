import { Link } from 'react-router-dom';
import { Code2, Folder, MoreHorizontal, Pencil, PlayCircle, Trash2 } from 'lucide-react';
import { timeAgo } from '../../lib/format';
import Dropdown from '../ui/Dropdown';
import IconButton from '../ui/IconButton';
import StatusBadge from '../ui/StatusBadge';

/** A project summary with real run statistics and a menu of actions (open, edit, delete). */
export default function ProjectCard({ project, onEdit, onDelete }) {
  return (
    <article className="flex min-w-0 flex-col rounded-card border border-line bg-surface p-5 shadow-card transition-colors hover:border-line-strong">
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-3">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-brand-soft text-brand"><Folder className="h-5 w-5" aria-hidden="true" /></span>
          <h3 className="min-w-0 text-card-title text-ink">
            <Link to={`/projects/${project.id}`} className="block truncate rounded hover:text-brand hover:underline">{project.name}</Link>
          </h3>
        </div>
        <Dropdown
          width="w-48"
          trigger={(props) => <IconButton label={`Actions for ${project.name}`} icon={MoreHorizontal} size="sm" {...props} />}
          items={[
            { label: 'Open project', icon: Folder, to: `/projects/${project.id}` },
            { label: 'Open workspace', icon: Code2, to: `/workspace?project=${project.id}` },
            { label: 'Start agent run', icon: PlayCircle, to: `/runs?project=${project.id}` },
            { divider: true },
            { label: 'Edit', icon: Pencil, onClick: () => onEdit?.(project) },
            { label: 'Delete', icon: Trash2, danger: true, onClick: () => onDelete?.(project) },
          ]}
        />
      </div>
      <p className="mt-3 line-clamp-2 min-h-[2.5rem] text-secondary text-ink-2">{project.description || 'No description yet.'}</p>
      <p title={project.repository_path} className="mt-3 truncate rounded-md bg-sunken px-2.5 py-1.5 font-mono text-meta text-ink-2">{project.repository_path || 'No repository path'}</p>
      <dl className="mt-4 flex items-center justify-between border-t border-line pt-3 text-secondary">
        <div>
          <dt className="sr-only">Runs</dt>
          <dd className="text-ink-2"><span className="font-semibold text-ink tabular-nums">{project.run_count ?? 0}</span> {project.run_count === 1 ? 'run' : 'runs'}{project.active_runs ? <span className="text-info"> · {project.active_runs} active</span> : null}</dd>
        </div>
        <div className="text-right">
          <dt className="sr-only">Latest run</dt>
          <dd>{project.last_run_status ? <StatusBadge status={project.last_run_status} /> : <span className="text-meta text-ink-3">No runs yet</span>}
            {project.last_run_at ? <span className="mt-0.5 block text-meta text-ink-3">{timeAgo(project.last_run_at)}</span> : null}</dd>
        </div>
      </dl>
    </article>
  );
}
