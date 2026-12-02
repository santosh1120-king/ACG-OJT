import { useId } from 'react';
import { cn } from '../../lib/cn';

const positions = {
  top: 'bottom-full left-1/2 mb-1.5 -translate-x-1/2',
  bottom: 'top-full left-1/2 mt-1.5 -translate-x-1/2',
  right: 'left-full top-1/2 ml-2 -translate-y-1/2',
  left: 'right-full top-1/2 mr-2 -translate-y-1/2',
};

/** Shows `label` on hover and keyboard focus. The wrapped control keeps its own accessible name. */
export default function Tooltip({ label, position = 'bottom', children, className }) {
  const id = useId();
  if (!label) return children;
  return (
    <span className={cn('group/tip relative inline-flex', className)}>
      {children}
      <span
        id={id}
        role="tooltip"
        className={cn(
          // `hidden` (display: none) rather than opacity-0: an invisible tooltip would still widen the page.
          'pointer-events-none absolute z-50 hidden whitespace-nowrap rounded-md bg-code px-2 py-1 text-meta font-medium text-code-ink shadow-pop',
          'group-hover/tip:block group-focus-within/tip:block',
          positions[position],
        )}
      >
        {label}
      </span>
    </span>
  );
}
