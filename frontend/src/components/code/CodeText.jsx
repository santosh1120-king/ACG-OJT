import { memo } from 'react';
import { tokenize } from '../../lib/highlight';

/** Render source text with syntax-highlight spans. Pure presentation: no interaction. */
const CodeText = memo(function CodeText({ text, language }) {
  return tokenize(text, language).map((token, index) => (
    token.type ? <span key={index} className={`tok-${token.type}`}>{token.text}</span> : token.text
  ));
});

export default CodeText;
