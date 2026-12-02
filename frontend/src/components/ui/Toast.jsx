import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';
import { cn } from '../../lib/cn';

const ToastContext = createContext(null);

const tones = {
  success: { icon: CheckCircle2, className: 'text-ok' },
  error: { icon: AlertCircle, className: 'text-bad' },
  info: { icon: Info, className: 'text-info' },
};

/** Provides `useToast()` so any component can show a short, auto-dismissing notification. */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const counter = useRef(0);

  const dismiss = useCallback((id) => setToasts((current) => current.filter((toast) => toast.id !== id)), []);
  const push = useCallback((toast) => {
    counter.current += 1;
    const id = counter.current;
    setToasts((current) => [...current.slice(-3), { id, tone: 'info', ...toast }]);
    // Errors stay longer because people need time to read what went wrong.
    setTimeout(() => dismiss(id), toast.tone === 'error' ? 8000 : 4500);
  }, [dismiss]);

  const api = useMemo(() => ({
    push,
    success: (title, message) => push({ tone: 'success', title, message }),
    error: (title, message) => push({ tone: 'error', title, message }),
    info: (title, message) => push({ tone: 'info', title, message }),
  }), [push]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2">
        {toasts.map((toast) => {
          const { icon: Icon, className } = tones[toast.tone] || tones.info;
          return (
            <div key={toast.id} role={toast.tone === 'error' ? 'alert' : 'status'}
              className="pointer-events-auto flex animate-fade-in items-start gap-3 rounded-card border border-line bg-surface p-3.5 shadow-pop">
              <Icon className={cn('mt-0.5 h-5 w-5 shrink-0', className)} aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <p className="text-secondary font-semibold text-ink">{toast.title}</p>
                {toast.message ? <p className="mt-0.5 break-words text-secondary text-ink-2">{toast.message}</p> : null}
              </div>
              <button type="button" aria-label="Dismiss notification" onClick={() => dismiss(toast.id)} className="rounded p-0.5 text-ink-3 hover:text-ink">
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const context = useContext(ToastContext);
  if (!context) throw new Error('useToast must be used inside <ToastProvider>');
  return context;
}
