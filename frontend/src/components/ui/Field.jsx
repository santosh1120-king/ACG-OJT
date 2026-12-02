import { forwardRef, useId } from 'react';
import { cn } from '../../lib/cn';

const control = 'w-full rounded-control border border-line-strong bg-surface px-3 text-body text-ink placeholder:text-ink-3 transition-colors focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/25 disabled:cursor-not-allowed disabled:bg-sunken disabled:opacity-70 aria-[invalid=true]:border-bad';

/** A labelled form control with optional hint and error text, wired up with the right aria attributes. */
export function Field({ label, hint, error, required, children, className }) {
  const id = useId();
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined;
  return (
    <div className={cn('space-y-1.5', className)}>
      {label ? (
        <label htmlFor={id} className="block text-secondary font-medium text-ink">
          {label}{required ? <span className="text-bad" aria-hidden="true"> *</span> : null}
        </label>
      ) : null}
      {children({ id, 'aria-describedby': describedBy, 'aria-invalid': error ? true : undefined, required })}
      {hint && !error ? <p id={`${id}-hint`} className="text-meta text-ink-3">{hint}</p> : null}
      {error ? <p id={`${id}-error`} role="alert" className="text-meta font-medium text-bad">{error}</p> : null}
    </div>
  );
}

export const Input = forwardRef(function Input({ className, ...rest }, ref) {
  return <input ref={ref} className={cn(control, 'h-9', className)} {...rest} />;
});

export const Textarea = forwardRef(function Textarea({ className, ...rest }, ref) {
  return <textarea ref={ref} className={cn(control, 'min-h-[5rem] py-2 leading-relaxed', className)} {...rest} />;
});

export const Select = forwardRef(function Select({ className, children, ...rest }, ref) {
  return <select ref={ref} className={cn(control, 'h-9 pr-8', className)} {...rest}>{children}</select>;
});
