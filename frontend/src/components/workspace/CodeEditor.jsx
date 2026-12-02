import { forwardRef, useImperativeHandle, useMemo, useRef } from 'react';
import { tokenize } from '../../lib/highlight';

const LINE_HEIGHT = 20;
const HIGHLIGHT_LIMIT = 200_000; // skip colouring very large files so typing stays instant
const font = { fontSize: '13px', lineHeight: `${LINE_HEIGHT}px`, tabSize: 2, fontVariantLigatures: 'none' };

/**
 * A lightweight code editor: a transparent <textarea> over a syntax-highlighted <pre>, with a line-number
 * gutter. Ctrl/Cmd+S calls `onSave`; Tab inserts two spaces. `ref.goToLine(n)` selects and scrolls to a line.
 */
const CodeEditor = forwardRef(function CodeEditor({ value, onChange, language, readOnly = false, onSave, label }, ref) {
  const area = useRef(null);
  const layer = useRef(null);
  const gutter = useRef(null);

  const tokens = useMemo(() => (value.length > HIGHLIGHT_LIMIT ? [{ text: value }] : tokenize(value, language)), [value, language]);
  const lineCount = useMemo(() => value.split('\n').length, [value]);

  useImperativeHandle(ref, () => ({
    goToLine(line) {
      const el = area.current;
      if (!el) return;
      const lines = value.split('\n');
      const index = Math.min(Math.max(line, 1), lines.length) - 1;
      const start = lines.slice(0, index).reduce((total, text) => total + text.length + 1, 0);
      el.focus();
      el.setSelectionRange(start, start + lines[index].length);
      el.scrollTop = Math.max(0, (index - 3) * LINE_HEIGHT);
    },
    focus: () => area.current?.focus(),
  }));

  const sync = () => {
    const el = area.current;
    if (layer.current) { layer.current.scrollTop = el.scrollTop; layer.current.scrollLeft = el.scrollLeft; }
    if (gutter.current) gutter.current.scrollTop = el.scrollTop;
  };

  const onKeyDown = (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
      event.preventDefault();
      onSave?.();
    } else if (event.key === 'Tab' && !readOnly && !event.shiftKey) {
      event.preventDefault();
      const el = event.target;
      const { selectionStart, selectionEnd } = el;
      onChange(`${value.slice(0, selectionStart)}  ${value.slice(selectionEnd)}`);
      requestAnimationFrame(() => el.setSelectionRange(selectionStart + 2, selectionStart + 2));
    }
  };

  return (
    <div className="flex h-full min-h-0 bg-surface font-mono">
      <div ref={gutter} aria-hidden="true" className="no-scrollbar w-12 shrink-0 select-none overflow-hidden border-r border-line bg-sunken py-3 pr-2 text-right text-ink-3" style={font}>
        {Array.from({ length: lineCount }, (_, index) => <div key={index}>{index + 1}</div>)}
      </div>
      <div className="relative min-w-0 flex-1">
        <pre ref={layer} aria-hidden="true" className="no-scrollbar pointer-events-none absolute inset-0 m-0 overflow-hidden whitespace-pre p-3 text-ink" style={font}>
          {tokens.map((token, index) => (token.type ? <span key={index} className={`tok-${token.type}`}>{token.text}</span> : token.text))}{'\n'}
        </pre>
        <textarea
          ref={area}
          value={value}
          readOnly={readOnly}
          onChange={(event) => onChange(event.target.value)}
          onScroll={sync}
          onKeyDown={onKeyDown}
          spellCheck={false}
          autoCapitalize="off"
          autoCorrect="off"
          wrap="off"
          aria-label={label || 'Code editor'}
          className="absolute inset-0 h-full w-full resize-none overflow-auto whitespace-pre border-0 bg-transparent p-3 text-transparent caret-ink outline-none selection:bg-brand/25 focus-visible:outline-none"
          style={font}
        />
      </div>
    </div>
  );
});

export default CodeEditor;
