// Join class names, ignoring anything falsy, so conditional styling stays readable.
export const cn = (...parts) => parts.flat(Infinity).filter(Boolean).join(' ');
