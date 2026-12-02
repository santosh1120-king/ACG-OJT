import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Code2, FilePlus, FileDiff, FolderTree, PanelBottom, PanelRight, Plus, RefreshCw, Save, Search, Sparkles, X } from 'lucide-react';
import { useAsync } from '../hooks/useAsync';
import { useDebouncedTick } from '../hooks/useDebouncedTick';
import { useProjectSelection } from '../hooks/useProjectSelection';
import { useLive } from '../context/LiveContext';
import { runsAPI, workspaceAPI } from '../services/api';
import { cn } from '../lib/cn';
import { errorMessage, formatBytes } from '../lib/format';
import { languageOf } from '../lib/highlight';
import Button from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import ConfirmDialog from '../components/ui/ConfirmDialog';
import { Field, Input, Select } from '../components/ui/Field';
import IconButton from '../components/ui/IconButton';
import Modal from '../components/ui/Modal';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/States';
import { useToast } from '../components/ui/Toast';
import ChangesPanel from '../components/runs/ChangesPanel';
import AgentPanel from '../components/workspace/AgentPanel';
import CodeEditor from '../components/workspace/CodeEditor';
import ExecutionPanel from '../components/workspace/ExecutionPanel';
import FileTree from '../components/workspace/FileTree';

const CHANGES = '__changes__';
const isWide = () => window.matchMedia?.('(min-width: 1024px)').matches ?? true;

export default function Workspace() {
  const toast = useToast();
  const { tick } = useLive();
  const { projects, list, selected, select } = useProjectSelection();
  const projectId = selected?.id;

  const tree = useAsync(() => (projectId ? workspaceAPI.tree(projectId) : Promise.resolve(null)), [projectId]);
  const latest = useAsync(async () => {
    if (!projectId) return null;
    const runs = await runsAPI.list({ project_id: projectId, limit: 10 });
    if (!runs.length) return null;
    return { summary: runs[0], full: await runsAPI.get(runs[0].id) };
  }, [projectId]);

  const [tabs, setTabs] = useState([]);
  const [active, setActive] = useState(null);
  const [showExplorer, setShowExplorer] = useState(isWide);
  const [showAgent, setShowAgent] = useState(false);
  const [showOutput, setShowOutput] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [results, setResults] = useState(null);
  const [searching, setSearching] = useState(false);
  const [newFile, setNewFile] = useState({ open: false, path: '', error: '', busy: false });
  const [toDelete, setToDelete] = useState(null);
  const [toClose, setToClose] = useState(null);
  const [saving, setSaving] = useState(false);
  const editor = useRef(null);
  const pendingLine = useRef(null);

  // Starting over when the project changes: tabs belong to one repository.
  useEffect(() => { setTabs([]); setActive(null); setResults(null); setQuery(''); }, [projectId]);

  // Live updates: when agents change files, refresh the tree, the latest run, and any file with no unsaved edits.
  const tabsRef = useRef(tabs);
  tabsRef.current = tabs;
  useDebouncedTick(tick, () => {
    tree.reload({ silent: true });
    latest.reload({ silent: true });
    tabsRef.current.filter((tab) => !tab.binary && tab.content === tab.saved && tab.path !== CHANGES).forEach(async (tab) => {
      try {
        const fresh = await workspaceAPI.read(projectId, tab.path);
        setTabs((now) => now.map((item) => (item.path === tab.path && item.content === item.saved && item.saved !== fresh.content ? { ...item, content: fresh.content, saved: fresh.content } : item)));
      } catch { /* the file may have been deleted by the agent */ }
    });
  }, 900);

  useEffect(() => {
    const dirtyNow = tabs.some((tab) => tab.content !== tab.saved);
    const warn = (event) => { if (dirtyNow) { event.preventDefault(); event.returnValue = ''; } };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [tabs]);

  const dirty = useMemo(() => new Set(tabs.filter((tab) => tab.content !== tab.saved).map((tab) => tab.path)), [tabs]);
  const changed = useMemo(() => new Set((latest.data?.full?.patches || []).filter((patch) => patch.applied).flatMap((patch) => patch.modified_files)), [latest.data]);
  const activeTab = tabs.find((tab) => tab.path === active);
  const patches = latest.data?.full?.patches || [];

  const patchTab = (path, changes) => setTabs((current) => current.map((tab) => (tab.path === path ? { ...tab, ...changes } : tab)));

  const openFile = useCallback(async (path, line) => {
    if (!isWide()) setShowExplorer(false);
    pendingLine.current = line || null;
    setActive(path);
    if (tabs.some((tab) => tab.path === path)) {
      if (line) setTimeout(() => editor.current?.goToLine(line), 30);
      return;
    }
    setTabs((current) => [...current, { path, content: '', saved: '', loading: true }]);
    try {
      const file = await workspaceAPI.read(projectId, path);
      patchTab(path, { content: file.content, saved: file.content, binary: file.binary, size: file.size, loading: false });
      if (line) setTimeout(() => editor.current?.goToLine(line), 60);
    } catch (failure) {
      patchTab(path, { loading: false, error: errorMessage(failure, 'Could not open this file.') });
    }
  }, [projectId, tabs]);

  const save = async () => {
    if (!activeTab || activeTab.binary || activeTab.content === activeTab.saved) return;
    setSaving(true);
    try {
      await workspaceAPI.save(projectId, activeTab.path, activeTab.content);
      patchTab(activeTab.path, { saved: activeTab.content });
      toast.success('Saved', activeTab.path);
    } catch (failure) {
      toast.error('Could not save', errorMessage(failure));
    } finally {
      setSaving(false);
    }
  };

  const closeTab = (path, force = false) => {
    const tab = tabs.find((item) => item.path === path);
    if (!force && tab && tab.content !== tab.saved) { setToClose(path); return; }
    setTabs((current) => current.filter((item) => item.path !== path));
    if (active === path) { const rest = tabs.filter((item) => item.path !== path); setActive(rest.length ? rest[rest.length - 1].path : null); }
    setToClose(null);
  };

  const createFile = async (event) => {
    event.preventDefault();
    const path = newFile.path.trim().replace(/^\/+/, '');
    if (!path) { setNewFile((value) => ({ ...value, error: 'Enter a file path.' })); return; }
    setNewFile((value) => ({ ...value, busy: true, error: '' }));
    try {
      await workspaceAPI.create(projectId, path, '');
      setNewFile({ open: false, path: '', error: '', busy: false });
      await tree.reload({ silent: true });
      openFile(path);
      toast.success('File created', path);
    } catch (failure) {
      setNewFile((value) => ({ ...value, busy: false, error: errorMessage(failure, 'Could not create the file.') }));
    }
  };

  const deleteFile = async () => {
    try {
      await workspaceAPI.remove(projectId, toDelete);
      toast.success('File deleted', toDelete);
      closeTab(toDelete, true);
      setToDelete(null);
      tree.reload({ silent: true });
    } catch (failure) {
      toast.error('Could not delete', errorMessage(failure));
      setToDelete(null);
    }
  };

  const runSearch = async (event) => {
    event.preventDefault();
    if (query.trim().length < 2) return;
    setSearching(true);
    try { setResults(await workspaceAPI.search(projectId, query.trim())); } catch (failure) { toast.error('Search failed', errorMessage(failure)); } finally { setSearching(false); }
  };

  if (projects.loading && !projects.data) return <LoadingState label="Loading…" />;
  if (projects.error && !projects.data) return <ErrorState message={errorMessage(projects.error)} onRetry={() => projects.reload()} />;
  if (list.length === 0) {
    return (<><PageHeader title="Workspace" /><Card padded={false}><EmptyState icon={Code2} title="Create a project first" message="The workspace shows a project's repository files."
      action={<Link to="/projects/new"><Button variant="primary" icon={Plus}>Create project</Button></Link>} /></Card></>);
  }

  const entries = tree.data?.entries || [];
  const tabButton = (path, label, icon) => (
    <div key={path} role="tab" aria-selected={active === path} className={cn('group/tab flex shrink-0 items-center gap-1.5 border-r border-line px-3 py-2 text-secondary', active === path ? 'bg-surface font-medium text-ink' : 'bg-sunken text-ink-2 hover:text-ink')}>
      <button type="button" onClick={() => setActive(path)} className="flex items-center gap-1.5">{icon}<span className="max-w-[10rem] truncate">{label}</span>
        {dirty.has(path) ? <span className="h-2 w-2 rounded-full bg-warn" role="img" aria-label="unsaved changes" /> : null}</button>
      {path !== CHANGES ? <button type="button" aria-label={`Close ${label}`} onClick={() => closeTab(path)} className="rounded p-0.5 text-ink-3 hover:bg-line hover:text-ink"><X className="h-3 w-3" aria-hidden="true" /></button> : null}
    </div>
  );

  return (
    <>
      <PageHeader title="Workspace" description="Browse and edit the project's files. Changes made by the agents are highlighted." />
      <div className="relative flex h-[calc(100vh-13rem)] min-h-[36rem] flex-col overflow-hidden rounded-card border border-line bg-surface shadow-card">
        <div className="flex flex-wrap items-center gap-2 border-b border-line px-3 py-2">
          <IconButton label={showExplorer ? 'Hide explorer' : 'Show explorer'} icon={FolderTree} onClick={() => setShowExplorer((value) => !value)} className={showExplorer ? 'bg-sunken' : ''} />
          <div className="w-44 sm:w-56"><Select aria-label="Project" value={projectId || ''} onChange={(event) => select(event.target.value)}>{list.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</Select></div>
          <Button size="sm" icon={FilePlus} onClick={() => setNewFile({ open: true, path: '', error: '', busy: false })}>New file</Button>
          <IconButton label="Refresh files" icon={RefreshCw} onClick={() => { tree.reload({ silent: true }); latest.reload({ silent: true }); }} />
          <IconButton label="Search in files" icon={Search} onClick={() => { setSearchOpen((value) => !value); setShowExplorer(true); }} className={searchOpen ? 'bg-sunken' : ''} />
          <div className="ml-auto flex items-center gap-1">
            <Button size="sm" variant="primary" icon={Save} loading={saving} onClick={save} disabled={!activeTab || activeTab.binary || activeTab.content === activeTab.saved}>Save</Button>
            <IconButton label={showOutput ? 'Hide execution output' : 'Show execution output'} icon={PanelBottom} onClick={() => setShowOutput((value) => !value)} className={showOutput ? 'bg-sunken' : ''} />
            <IconButton label={showAgent ? 'Hide agent activity' : 'Show agent activity'} icon={PanelRight} onClick={() => setShowAgent((value) => !value)} className={showAgent ? 'bg-sunken' : ''} />
          </div>
        </div>

        <div className="relative flex min-h-0 flex-1">
          {showExplorer ? (
            <aside aria-label="Explorer" className="absolute inset-y-0 left-0 z-20 flex w-64 max-w-[85%] flex-col border-r border-line bg-surface shadow-pop lg:static lg:shadow-none">
              {searchOpen ? (
                <div className="border-b border-line p-2">
                  <form onSubmit={runSearch} className="flex gap-1.5">
                    <Input aria-label="Search text in files" placeholder="Search in files…" value={query} onChange={(event) => setQuery(event.target.value)} className="!h-8" />
                    <Button size="sm" type="submit" loading={searching} disabled={query.trim().length < 2}>Go</Button>
                  </form>
                  {results ? (
                    <div className="mt-2 max-h-56 overflow-y-auto" aria-live="polite">
                      <p className="px-1 pb-1 text-meta text-ink-3">{results.results.length} {results.results.length === 1 ? 'match' : 'matches'}{results.truncated ? ' (first 100)' : ''}</p>
                      <ul>{results.results.map((hit, index) => (
                        <li key={`${hit.path}:${hit.line}:${index}`}><button type="button" onClick={() => openFile(hit.path, hit.line)} className="w-full rounded px-1.5 py-1 text-left hover:bg-sunken">
                          <span className="block truncate font-mono text-meta text-brand">{hit.path}:{hit.line}</span><span className="block truncate text-meta text-ink-2">{hit.text}</span></button></li>
                      ))}</ul>
                    </div>
                  ) : null}
                </div>
              ) : null}
              <div className="min-h-0 flex-1 overflow-y-auto px-1">
                {tree.loading && !tree.data ? <LoadingState label="Loading files…" className="py-8" /> : null}
                {tree.error && !tree.data ? <ErrorState title="Could not load files" message={errorMessage(tree.error)} onRetry={() => tree.reload()} className="m-2" /> : null}
                {tree.data ? <FileTree entries={entries} openFile={openFile} activePath={active} dirty={dirty} changed={changed} onDelete={setToDelete} /> : null}
                {tree.data?.truncated ? <p className="px-3 py-2 text-meta text-warn">Only the first 5,000 entries are shown.</p> : null}
              </div>
              {changed.size ? <p className="flex items-center gap-1.5 border-t border-line px-3 py-2 text-meta text-ink-3"><Sparkles className="h-3.5 w-3.5 text-brand" aria-hidden="true" />{changed.size} file{changed.size === 1 ? '' : 's'} changed by the latest run</p> : null}
            </aside>
          ) : null}

          <div className="flex min-w-0 flex-1 flex-col">
            <div role="tablist" aria-label="Open files" className="no-scrollbar flex shrink-0 overflow-x-auto border-b border-line bg-sunken">
              {tabs.map((tab) => tabButton(tab.path, tab.path.split('/').pop(), null))}
              {tabButton(CHANGES, `Changes${patches.length ? ` (${patches.length})` : ''}`, <FileDiff className="h-3.5 w-3.5 text-brand" aria-hidden="true" />)}
            </div>
            <div className="min-h-0 flex-1" role="tabpanel">
              {active === CHANGES ? (
                <div className="h-full overflow-auto p-4"><ChangesPanel patches={patches} tasks={latest.data?.full?.tasks || []} /></div>
              ) : !activeTab ? (
                <EmptyState icon={Code2} title="Open a file" message="Choose a file from the explorer, search for text, or create a new file." className="h-full justify-center" />
              ) : activeTab.loading ? <LoadingState label="Opening file…" />
                : activeTab.error ? <ErrorState title="Could not open file" message={activeTab.error} className="m-4" />
                  : activeTab.binary ? <EmptyState title="Binary file" message={`${activeTab.path} (${formatBytes(activeTab.size)}) cannot be shown in the editor.`} className="h-full justify-center" />
                    : <CodeEditor ref={editor} label={`Editing ${activeTab.path}`} value={activeTab.content} language={languageOf(activeTab.path)} onChange={(content) => patchTab(activeTab.path, { content })} onSave={save} />}
            </div>
            {showOutput ? <div className="h-60 shrink-0 border-t border-line bg-surface"><ExecutionPanel runId={latest.data?.summary.id} /></div> : null}
          </div>

          {showAgent ? (
            <aside aria-label="Agent activity" className="absolute inset-y-0 right-0 z-20 w-80 max-w-[90%] overflow-y-auto border-l border-line bg-surface shadow-pop xl:static xl:shadow-none">
              <div className="border-b border-line px-4 py-2.5 text-card-title text-ink">Agent activity</div>
              <AgentPanel runId={latest.data?.summary.id} projectId={projectId} />
            </aside>
          ) : null}
        </div>
      </div>

      <Modal open={newFile.open} onClose={() => setNewFile({ open: false, path: '', error: '', busy: false })} dismissible={!newFile.busy} size="sm" title="New file" description="Paths are relative to the repository root. Missing folders are created."
        footer={<><Button onClick={() => setNewFile({ open: false, path: '', error: '', busy: false })} disabled={newFile.busy}>Cancel</Button><Button variant="primary" type="submit" form="new-file-form" loading={newFile.busy}>Create file</Button></>}>
        <form id="new-file-form" onSubmit={createFile}>
          <Field label="File path" error={newFile.error} required>{(props) => <Input {...props} data-autofocus className="font-mono" placeholder="src/utils/helpers.py" value={newFile.path} onChange={(event) => setNewFile((value) => ({ ...value, path: event.target.value, error: '' }))} />}</Field>
        </form>
      </Modal>
      <ConfirmDialog open={Boolean(toDelete)} onClose={() => setToDelete(null)} onConfirm={deleteFile} title="Delete this file?" confirmLabel="Delete file" message={`${toDelete} will be permanently deleted from the repository folder.`} />
      <ConfirmDialog open={Boolean(toClose)} onClose={() => setToClose(null)} onConfirm={() => closeTab(toClose, true)} title="Discard unsaved changes?" confirmLabel="Discard changes" message={`${toClose} has changes that have not been saved.`} />
    </>
  );
}
