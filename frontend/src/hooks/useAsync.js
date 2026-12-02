import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Run an async function and track its loading and error state.
 * Responses from an older call are ignored if a newer call (or unmount) happened meanwhile.
 * `reload({ silent: true })` refreshes without flipping back to the loading state.
 */
export function useAsync(fn, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const latest = useRef(0);
  const fnRef = useRef(fn);
  fnRef.current = fn;

  const run = useCallback(async ({ silent = false } = {}) => {
    const id = ++latest.current;
    if (!silent) setState((current) => ({ ...current, loading: true, error: null }));
    try {
      const data = await fnRef.current();
      if (id === latest.current) setState({ data, error: null, loading: false });
    } catch (error) {
      if (id === latest.current) setState((current) => ({ data: silent ? current.data : null, error, loading: false }));
    }
  }, []);

  useEffect(() => {
    run();
    return () => { latest.current += 1; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  const setData = useCallback((updater) => setState((current) => ({ ...current, data: typeof updater === 'function' ? updater(current.data) : updater })), []);
  return { ...state, reload: run, setData };
}
