import { forwardRef } from 'react';
import { cn } from '../../lib/cn';
import Tooltip from './Tooltip';

const sizes = { sm: 'h-8 w-8', md: 'h-9 w-9' };

/**
 * A button that shows only an icon. `label` is required: it becomes the accessible name (aria-label)
 * and the tooltip, so an icon-only control is never unlabeled.
 */
const IconButton = forwardRef(function IconButton(
  { label, icon: Icon, size = 'md', tooltip = 'bottom', className, badge, children, ...rest },
  ref,
) {
  if (!label) throw new Error('IconButton requires a label');
  return (
    <Tooltip label={label} position={tooltip}>
      <button
        ref={ref}
        type="button"
        aria-label={label}
        className={cn(
          'relative inline-flex items-center justify-center rounded-control text-ink-2 transition-colors hover:bg-sunken hover:text-ink',
          'disabled:pointer-events-none disabled:opacity-50',
          sizes[size], className,
        )}
        {...rest}
      >
        {Icon ? <Icon className="h-[18px] w-[18px]" aria-hidden="true" /> : children}
        {badge ? (
          <span className="absolute -right-0.5 -top-0.5 grid h-4 min-w-4 place-items-center rounded-full bg-bad px-1 text-[10px] font-bold leading-none text-on-brand">
            {badge}
          </span>
        ) : null}
      </button>
    </Tooltip>
  );
});

export default IconButton;
