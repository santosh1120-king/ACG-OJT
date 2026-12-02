import { useMemo, useState } from 'react';
import { ChevronDown, ChevronRight, File, FileCode, Folder, FolderOpen, Lock, Sparkles, Trash2 } from 'lucide-react';
import { cn } from '../../lib/cn';
import { languageOf } from '../../lib/highlight';
import IconButton from '../ui/IconButton';

/** Turn the server's flat list of paths into nested folders, folders first, each sorted by name. */
export function buildTree(entries) {
  const root = { name: '', path: '', type: 'dir', children: [] };
  const folders = new Map([['', root]]);
  const sorted = [...entries].sort((a, b) => a.path.localeCompare(b.path));
  for (const entry of sorted) {
    const parentPath = entry.path.includes('/') ? entry.path.slice(0, entry.path.lastIndexOf('/')) : '';
    const parent = folders.get(parentPath) || root;
    const node = { ...entry, children: [] };
    parent.children.push(node);
    if (entry.type === 'dir') folders.set(entry.path, node);
  }
  const order = (node) => {
    node.children.sort((a, b) => (a.type === b.type ? a.name.localeCompare(b.name) : a.type === 'dir' ? -1 : 1));
    node.children.forEach(order);
  };
  order(root);
  return root;
}

function Node({ node, depth, expanded, toggle, openFile, activePath, dirty, changed, onDelete }) {
  const pad = { paddingLeft: `${depth * 14 + 8}px` };
  if (node.type === 'dir') {
    const open = expanded.has(node.path);
    return (
      <li>
        <button type="button" style={pad} aria-expanded={open} onClick={() => toggle(node.path)}
          className="flex w-full items-center gap-1.5 rounded-md py-1 pr-2 text-left text-secondary text-ink hover:bg-sunken">
          {open ? <ChevronDown className="h-3.5 w-3.5 shrink-0 text-ink-3" aria-hidden="true" /> : <ChevronRight className="h-3.5 w-3.5 shrink-0 text-ink-3" aria-hidden="true" />}
          {open ? <FolderOpen className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" /> : <Folder className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />}
          <span className="truncate">{node.name}</span>
        </button>
        {open ? <ul role="group">{node.children.map((child) => <Node key={child.path} node={child} depth={depth + 1} expanded={expanded} toggle={toggle} openFile={openFile} activePath={activePath} dirty={dirty} changed={changed} onDelete={onDelete} />)}</ul> : null}
      </li>
    );
  }
  const active = node.path === activePath;
  const Icon = node.protected ? Lock : languageOf(node.path) === 'plain' ? File : FileCode;
  return (
    <li className="group/file relative">
      <button type="button" style={{ ...pad, paddingLeft: `${depth * 14 + 26}px` }} disabled={node.protected} aria-current={active ? 'true' : undefined}
        title={node.protected ? 'Protected file (secrets and git internals are not accessible)' : node.path}
        onClick={() => openFile(node.path)}
        className={cn('flex w-full items-center gap-1.5 rounded-md py-1 pr-8 text-left text-secondary', active ? 'bg-brand-soft text-brand-ink' : 'text-ink hover:bg-sunken', node.protected && 'cursor-not-allowed opacity-50')}>
        <Icon className="h-4 w-4 shrink-0 text-ink-3" aria-hidden="true" />
        <span className="truncate">{node.name}</span>
        {dirty.has(node.path) ? <span className="ml-auto h-2 w-2 shrink-0 rounded-full bg-warn" role="img" aria-label="unsaved changes" /> : null}
        {changed.has(node.path) ? <Sparkles className="ml-auto h-3.5 w-3.5 shrink-0 text-brand" role="img" aria-label="changed by the agent" /> : null}
      </button>
      {!node.protected ? (
        <span className="absolute right-1 top-0.5 hidden group-hover/file:block group-focus-within/file:block">
          <IconButton label={`Delete ${node.name}`} icon={Trash2} size="sm" className="!h-6 !w-6" onClick={() => onDelete(node.path)} />
        </span>
      ) : null}
    </li>
  );
}

/** The explorer. `dirty` is a Set of unsaved paths; `changed` a Set of paths the latest agent run touched. */
export default function FileTree({ entries, openFile, activePath, dirty, changed, onDelete }) {
  const tree = useMemo(() => buildTree(entries), [entries]);
  const [expanded, setExpanded] = useState(() => new Set(entries.filter((entry) => entry.type === 'dir' && !entry.path.includes('/')).map((entry) => entry.path).slice(0, 4)));
  const toggle = (path) => setExpanded((current) => { const next = new Set(current); if (next.has(path)) next.delete(path); else next.add(path); return next; });

  if (!entries.length) return <p className="px-3 py-6 text-center text-secondary text-ink-3">This folder is empty. Create a file to get started.</p>;
  return <ul role="tree" aria-label="Project files" className="py-1">{tree.children.map((node) => <Node key={node.path} node={node} depth={0} expanded={expanded} toggle={toggle} openFile={openFile} activePath={activePath} dirty={dirty} changed={changed} onDelete={onDelete} />)}</ul>;
}
