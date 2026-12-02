import { useEffect, useId, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { cn } from '../../lib/cn';

/**
 * A menu opened from any trigger. `trigger` receives the props the button must spread
 * (aria attributes, onClick, ref); `items` are { label, icon, onClick | to, danger, disabled } or { divider: true }.
 * `children` may be a function `(close) => node` for richer content such as a notification list.
 */
export default function Dropdown({ trigger, items = [], align = 'right', width = 'w-56', header, children }) {
  const [open, setOpen] = useState(false);
  const root = useRef(null);
  const menuId = useId();

  useEffect(() => {
    if (!open) return undefined;
    const onPointer = (event) => { if (!root.current?.contains(event.target)) setOpen(false); };
    const onKey = (event) => { if (event.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('mousedown', onPointer); document.removeEventListener('keydown', onKey); };
  }, [open]);

  const itemClass = (item) => cn(
    'flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-secondary transition-colors',
    item.danger ? 'text-bad hover:bg-bad-soft' : 'text-ink hover:bg-sunken',
    item.disabled && 'pointer-events-none opacity-50',
  );

  return (
    <div ref={root} className="relative">
      {trigger({ 'aria-haspopup': 'menu', 'aria-expanded': open, 'aria-controls': open ? menuId : undefined, onClick: () => setOpen((value) => !value) })}
      {open ? (
        <div id={menuId} role="menu" className={cn('absolute z-40 mt-2 animate-fade-in rounded-card border border-line bg-surface p-1.5 shadow-pop', width, align === 'right' ? 'right-0' : 'left-0')}>
          {header ? <div className="border-b border-line px-2.5 pb-2 pt-1.5">{header}</div> : null}
          {items.map((item, index) => {
            if (item.divider) return <div key={`d${index}`} role="separator" className="my-1 h-px bg-line" />;
            const content = (<>{item.icon ? <item.icon className="h-4 w-4 text-ink-3" aria-hidden="true" /> : null}{item.label}</>);
            return item.to ? (
              <Link key={item.label} role="menuitem" to={item.to} className={itemClass(item)} onClick={() => setOpen(false)}>{content}</Link>
            ) : (
              <button key={item.label} type="button" role="menuitem" disabled={item.disabled} className={itemClass(item)}
                onClick={() => { setOpen(false); item.onClick?.(); }}>{content}</button>
            );
          })}
          {typeof children === 'function' ? children(() => setOpen(false)) : children}
        </div>
      ) : null}
    </div>
  );
}
