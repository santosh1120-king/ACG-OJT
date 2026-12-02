import { useEffect, useRef } from 'react';

/** Call `callback` once, shortly after `tick` changes (skipping the first render), so bursts of events cause one refresh. */
export function useDebouncedTick(tick, callback, delay = 400) {
  const first = useRef(true);
  const latest = useRef(callback);
  latest.current = callback;
  useEffect(() => {
    if (first.current) { first.current = false; return undefined; }
    const timer = setTimeout(() => latest.current(), delay);
    return () => clearTimeout(timer);
  }, [tick, delay]);
}
