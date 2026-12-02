// Parse a unified diff (the format `git diff` and the Coder Agent produce) into files, hunks and numbered lines.

const HUNK = /^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@(.*)$/;

export function parseUnifiedDiff(text) {
  const files = [];
  let file = null;
  let hunk = null;
  let oldNo = 0;
  let newNo = 0;

  const start = (path) => {
    file = { path, change: 'modified', additions: 0, deletions: 0, hunks: [] };
    files.push(file);
    hunk = null;
  };

  for (const raw of (text || '').split('\n')) {
    const header = raw.match(/^diff --git a\/(.+?) b\/(.+)$/);
    if (header) { start(header[2]); continue; }
    if (!file && raw.startsWith('--- ')) continue;
    if (raw.startsWith('new file mode')) { if (file) file.change = 'created'; continue; }
    if (raw.startsWith('deleted file mode')) { if (file) file.change = 'deleted'; continue; }
    if (raw.startsWith('+++ ') || raw.startsWith('--- ')) {
      // Diffs without a `diff --git` header announce the file with `+++ b/path`.
      if (!file && raw.startsWith('+++ ') && !raw.includes('/dev/null')) start(raw.slice(4).replace(/^b\//, '').trim());
      continue;
    }
    const at = raw.match(HUNK);
    if (at && file) {
      oldNo = Number(at[1]);
      newNo = Number(at[2]);
      hunk = { header: raw, lines: [] };
      file.hunks.push(hunk);
      continue;
    }
    if (!hunk) continue;
    if (raw.startsWith('+')) { hunk.lines.push({ type: 'add', newNo: newNo++, text: raw.slice(1) }); file.additions += 1; }
    else if (raw.startsWith('-')) { hunk.lines.push({ type: 'del', oldNo: oldNo++, text: raw.slice(1) }); file.deletions += 1; }
    else if (raw.startsWith('\\')) continue;
    else if (raw !== '' || hunk.lines.length) { hunk.lines.push({ type: 'ctx', oldNo: oldNo++, newNo: newNo++, text: raw.slice(1) }); }
  }
  return files;
}
