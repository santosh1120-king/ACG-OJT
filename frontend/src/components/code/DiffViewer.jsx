import { useMemo, useState } from 'react';
import { ChevronDown, ChevronRight, FilePlus, FileText, FileX } from 'lucide-react';
import { cn } from '../../lib/cn';
import { parseUnifiedDiff } from '../../lib/diff';
import { languageOf } from '../../lib/highlight';
import CodeText from './CodeText';

const CHANGE = {
  created: { label: 'New file', icon: FilePlus, className: 'bg-ok-soft text-ok' },
  deleted: { label: 'Deleted', icon: FileX, className: 'bg-bad-soft text-bad' },
  modified: { label: 'Modified', icon: FileText, className: 'bg-info-soft text-info' },
};
const LINE = {
  add: { row: 'bg-ok/10', sign: '+', signClass: 'text-ok' },
  del: { row: 'bg-bad/10', sign: '-', signClass: 'text-bad' },
  ctx: { row: '', sign: ' ', signClass: 'text-ink-3' },
};

function FileDiff({ file, defaultOpen }) {
  const [open, setOpen] = useState(defaultOpen);
  const change = CHANGE[file.change] || CHANGE.modified;
  const language = languageOf(file.path);
  return (
    <section className="overflow-hidden rounded-card border border-line">
      <button type="button" onClick={() => setOpen((value) => !value)} aria-expanded={open}
        className="flex w-full items-center gap-2.5 bg-sunken px-3.5 py-2 text-left hover:bg-sunken/70">
        {open ? <ChevronDown className="h-4 w-4 text-ink-3" aria-hidden="true" /> : <ChevronRight className="h-4 w-4 text-ink-3" aria-hidden="true" />}
        <span className="min-w-0 flex-1 truncate font-mono text-code text-ink">{file.path}</span>
        <span className={cn('inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-meta font-semibold', change.className)}><change.icon className="h-3 w-3" aria-hidden="true" />{change.label}</span>
        <span className="font-mono text-meta tabular-nums"><span className="text-ok">+{file.additions}</span> <span className="text-bad">-{file.deletions}</span></span>
      </button>
      {open ? (
        <div className="overflow-x-auto bg-surface">
          {file.hunks.length === 0 ? <p className="px-4 py-3 text-secondary text-ink-3">No textual changes.</p> : null}
          {file.hunks.map((hunk, hunkIndex) => (
            <table key={hunkIndex} className="w-full border-collapse font-mono text-code">
              <tbody>
                <tr className="bg-brand-soft/60 text-brand-ink"><td colSpan={4} className="px-3 py-1 text-meta">{hunk.header}</td></tr>
                {hunk.lines.map((line, index) => {
                  const style = LINE[line.type];
                  return (
                    <tr key={index} className={style.row}>
                      <td className="w-10 select-none px-2 text-right text-meta text-ink-3 tabular-nums">{line.oldNo ?? ''}</td>
                      <td className="w-10 select-none px-2 text-right text-meta text-ink-3 tabular-nums">{line.newNo ?? ''}</td>
                      <td className={cn('w-4 select-none text-center', style.signClass)} aria-label={line.type === 'add' ? 'added' : line.type === 'del' ? 'removed' : 'unchanged'}>{style.sign}</td>
                      <td className="whitespace-pre pr-4 text-ink"><CodeText text={line.text} language={language} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          ))}
        </div>
      ) : null}
    </section>
  );
}

/** Show a unified diff as per-file, collapsible, line-numbered, syntax-highlighted changes. */
export default function DiffViewer({ patch, defaultOpen = true }) {
  const files = useMemo(() => parseUnifiedDiff(patch), [patch]);
  if (!files.length) return <p className="rounded-control bg-sunken p-3 text-secondary text-ink-3">This patch contains no readable file changes.</p>;
  return <div className="space-y-3">{files.map((file) => <FileDiff key={file.path} file={file} defaultOpen={defaultOpen} />)}</div>;
}
