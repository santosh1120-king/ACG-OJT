// A small, dependency-free syntax tokenizer used by the editor and diff viewer.
// It is deliberately simple (comments, strings, numbers, keywords) and never throws on odd input.

const JS_KEYWORDS = 'async await break case catch class const continue default delete do else export extends finally for from function if import in instanceof let new of return static super switch this throw try typeof var void while with yield interface type enum implements public private protected';
const PY_KEYWORDS = 'and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield self';
const LITERALS = 'true false null undefined None True False NaN Infinity';

const word = (list) => `\\b(?:${list.trim().split(/\s+/).join('|')})\\b`;
const DQ = '"(?:\\\\.|[^"\\\\\\n])*"';
const SQ = "'(?:\\\\.|[^'\\\\\\n])*'";
const NUMBER = '\\b\\d+(?:\\.\\d+)?(?:e[+-]?\\d+)?\\b';

const LANGUAGES = {
  js: [['comment', '//[^\\n]*|/\\*[\\s\\S]*?\\*/'], ['string', `${DQ}|${SQ}|\`(?:\\\\.|[^\`\\\\])*\``], ['number', NUMBER], ['keyword', word(JS_KEYWORDS)], ['literal', word(LITERALS)]],
  python: [['comment', '#[^\\n]*'], ['string', `"""[\\s\\S]*?"""|'''[\\s\\S]*?'''|${DQ}|${SQ}`], ['number', NUMBER], ['keyword', word(PY_KEYWORDS)], ['literal', word(LITERALS)]],
  json: [['string', DQ], ['number', NUMBER], ['literal', word('true false null')]],
  css: [['comment', '/\\*[\\s\\S]*?\\*/'], ['string', `${DQ}|${SQ}`], ['number', '\\b\\d+(?:\\.\\d+)?(?:px|rem|em|%|vh|vw|s|ms)?\\b'], ['keyword', '@[a-z-]+']],
  html: [['comment', '<!--[\\s\\S]*?-->'], ['keyword', '</?[a-zA-Z][^>\\s]*'], ['string', `${DQ}|${SQ}`]],
  shell: [['comment', '#[^\\n]*'], ['string', `${DQ}|${SQ}`], ['number', NUMBER]],
  plain: [],
};

const BY_EXTENSION = {
  js: 'js', jsx: 'js', mjs: 'js', cjs: 'js', ts: 'js', tsx: 'js', java: 'js', go: 'js', rs: 'js', c: 'js', cpp: 'js', cs: 'js',
  py: 'python', rb: 'python',
  json: 'json',
  css: 'css', scss: 'css',
  html: 'html', htm: 'html', xml: 'html', svg: 'html', vue: 'html',
  sh: 'shell', bash: 'shell', yml: 'shell', yaml: 'shell', toml: 'shell', env: 'shell', dockerfile: 'shell',
};

/** Pick a tokenizer from a file name. */
export function languageOf(path = '') {
  const name = path.split('/').pop().toLowerCase();
  if (name === 'dockerfile') return 'shell';
  return BY_EXTENSION[name.includes('.') ? name.split('.').pop() : ''] || 'plain';
}

const compiled = {};
function patternFor(language) {
  if (!compiled[language]) {
    const rules = LANGUAGES[language] || [];
    compiled[language] = rules.length ? new RegExp(rules.map(([, source]) => `(${source})`).join('|'), 'gi') : null;
  }
  return compiled[language];
}

/** Split code into [{ text, type }] tokens; `type` is undefined for plain text. */
export function tokenize(code, language = 'plain') {
  const regex = patternFor(language);
  if (!regex || !code) return [{ text: code || '' }];
  const rules = LANGUAGES[language];
  const tokens = [];
  let cursor = 0;
  regex.lastIndex = 0;
  let match;
  while ((match = regex.exec(code)) !== null) {
    if (match[0] === '') { regex.lastIndex += 1; continue; }
    if (match.index > cursor) tokens.push({ text: code.slice(cursor, match.index) });
    const group = match.slice(1).findIndex((value) => value !== undefined);
    tokens.push({ text: match[0], type: rules[group][0] });
    cursor = match.index + match[0].length;
  }
  if (cursor < code.length) tokens.push({ text: code.slice(cursor) });
  return tokens;
}
