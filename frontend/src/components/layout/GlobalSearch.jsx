import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FolderKanban, PlayCircle, Search } from 'lucide-react';
import { projectsAPI, runsAPI } from '../../services/api';
import { cn } from '../../lib/cn';
import { plainTitle } from '../../lib/format';
import StatusBadge from '../ui/StatusBadge';

const MAX_RESULTS = 8;

/** Search the signed-in user's own projects and runs. Data is fetched the first time the box gets focus. */
export default function GlobalSearch({ className }) {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const [index, setIndex] = useState(0);
  const [data, setData] = useState({ projects: [], runs: [], loaded: false });
  const root = useRef(null);

  const load = async () => {
    if (data.loaded) return;
    try {
      const [projects, runs] = await Promise.all([projectsAPI.list(), runsAPI.list({ limit: 100 })]);
      setData({ projects, runs, loaded: true });
    } catch { /* leave empty; the search just has nothing to offer */ }
  };

  useEffect(() => {
    const onPointer = (event) => { if (!root.current?.contains(event.target)) setOpen(false); };
    document.addEventListener('mousedown', onPointer);
    return () => document.removeEventListener('mousedown', onPointer);
  }, []);

  const results = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return [];
    const projects = data.projects
      .filter((project) => `${project.name} ${project.description || ''}`.toLowerCase().includes(needle))
      .map((project) => ({ key: `p-${project.id}`, kind: 'project', title: project.name, subtitle: project.repository_path, to: `/projects/${project.id}` }));
    const runs = data.runs
      .filter((run) => `${run.requirement} ${run.project_name || ''}`.toLowerCase().includes(needle))
      .map((run) => ({ key: `r-${run.id}`, kind: 'run', title: plainTitle(run.requirement, 70), subtitle: run.project_name, status: run.status, to: `/runs/${run.id}` }));
    return [...projects, ...runs].slice(0, MAX_RESULTS);
  }, [query, data]);

  useEffect(() => setIndex(0), [query]);

  const choose = (result) => {
    setOpen(false);
    setQuery('');
    navigate(result.to);
  };

  const onKeyDown = (event) => {
    if (event.key === 'ArrowDown') { event.preventDefault(); setIndex((value) => Math.min(value + 1, results.length - 1)); }
    else if (event.key === 'ArrowUp') { event.preventDefault(); setIndex((value) => Math.max(value - 1, 0)); }
    else if (event.key === 'Enter' && results[index]) { event.preventDefault(); choose(results[index]); }
    else if (event.key === 'Escape') setOpen(false);
  };

  return (
    <div ref={root} className={cn('relative', className)}>
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" aria-hidden="true" />
      <input
        type="search"
        role="combobox"
        aria-label="Search projects and runs"
        aria-expanded={open && query.trim().length > 0}
        aria-controls="global-search-results"
        aria-autocomplete="list"
        placeholder="Search projects and runs"
        value={query}
        onChange={(event) => { setQuery(event.target.value); setOpen(true); }}
        onFocus={() => { setOpen(true); load(); }}
        onKeyDown={onKeyDown}
        className="h-9 w-full rounded-control border border-line bg-sunken pl-9 pr-3 text-secondary text-ink placeholder:text-ink-3 focus:border-brand focus:bg-surface focus:outline-none focus:ring-2 focus:ring-brand/25"
      />
      {open && query.trim() ? (
        <ul id="global-search-results" role="listbox" className="absolute left-0 right-0 z-40 mt-2 max-h-80 overflow-y-auto rounded-card border border-line bg-surface p-1.5 shadow-pop">
          {results.length === 0 ? (
            <li className="px-3 py-4 text-center text-secondary text-ink-3">{data.loaded ? 'No matching projects or runs' : 'Searching…'}</li>
          ) : results.map((result, position) => (
            <li key={result.key} role="option" aria-selected={position === index}>
              <button type="button" onMouseEnter={() => setIndex(position)} onClick={() => choose(result)}
                className={cn('flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left', position === index ? 'bg-sunken' : '')}>
                {result.kind === 'project' ? <FolderKanban className="h-4 w-4 shrink-0 text-ink-3" aria-hidden="true" /> : <PlayCircle className="h-4 w-4 shrink-0 text-ink-3" aria-hidden="true" />}
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-secondary font-medium text-ink">{result.title}</span>
                  {result.subtitle ? <span className="block truncate text-meta text-ink-3">{result.subtitle}</span> : null}
                </span>
                {result.status ? <StatusBadge status={result.status} /> : null}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
