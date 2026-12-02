import { useCallback, useEffect, useRef, useState } from 'react';
import { runsAPI } from '../services/api';
import { createSocket } from '../services/socket';
import { mergeEvents } from '../lib/workflow';

const TERMINAL = new Set(['completed', 'failed', 'stopped', 'cancelled']);

/**
 * Load a run, its stored event history, and follow it live over a WebSocket.
 * Events are de-duplicated by id (the server replays history on connect), and the run itself is
 * re-fetched shortly after events arrive so tasks, patches and validations stay current.
 * Finished runs never open a socket.
 */
export function useLiveRun(runId) {
  const [run, setRun] = useState(null);
  const [events, setEvents] = useState([]);
  const [connection, setConnection] = useState('closed');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const refreshTimer = useRef(null);
  const alive = useRef(true);
  const socketRef = useRef(null);

  const refresh = useCallback(async () => {
    try {
      const latest = await runsAPI.get(runId);
      if (alive.current) setRun(latest);
      return latest;
    } catch (failure) {
      if (alive.current) setError(failure);
      return null;
    }
  }, [runId]);

  // Refresh immediately on the first event of a burst, then at most every 300 ms while events keep coming,
  // so the status badge never lags behind the pipeline.
  const throttle = useRef({ waiting: false, queued: false });
  const scheduleRefresh = useCallback(() => {
    const state = throttle.current;
    if (state.waiting) { state.queued = true; return; }
    state.waiting = true;
    refresh();
    refreshTimer.current = setTimeout(() => {
      state.waiting = false;
      if (state.queued) { state.queued = false; scheduleRefresh(); }
    }, 300);
  }, [refresh]);

  useEffect(() => {
    alive.current = true;
    let socket = null;
    setRun(null);
    setEvents([]);
    setError(null);
    setLoading(true);

    (async () => {
      const [loaded, history] = await Promise.all([refresh(), runsAPI.history(runId).catch(() => [])]);
      if (!alive.current) return;
      setEvents((current) => mergeEvents(current, history));
      setLoading(false);
      // A run that already finished has nothing more to stream.
      if (!loaded || TERMINAL.has(loaded.status)) return;
      socket = createSocket(`/agent-runs/${runId}/events`, {
        onStatus: (status) => { if (alive.current) setConnection(status); },
        onMessage: (event) => {
          setEvents((current) => mergeEvents(current, [event]));
          scheduleRefresh();
        },
      });
      socketRef.current = socket;
    })();

    return () => {
      alive.current = false;
      clearTimeout(refreshTimer.current);
      socket?.close();
      socketRef.current = null;
    };
  }, [runId, refresh, scheduleRefresh]);

  // Once the run reaches a final state, the stream is no longer needed.
  const finished = run ? TERMINAL.has(run.status) : false;
  useEffect(() => {
    if (finished) socketRef.current?.close();
  }, [finished]);
  return { run, setRun, events, connection: finished ? 'closed' : connection, loading, error, reload: refresh, finished };
}
