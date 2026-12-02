import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { dashboardAPI } from '../services/api';
import { createSocket } from '../services/socket';

const LiveContext = createContext(null);

/**
 * One live connection per signed-in session. It carries events for all of the user's runs, so the
 * header, sidebar badge and dashboard update without each opening their own socket.
 * `tick` increases whenever a real event arrives; pages watch it to refresh their data.
 */
export function LiveProvider({ children }) {
  const [connection, setConnection] = useState('connecting');
  const [tick, setTick] = useState(0);
  const [lastEvent, setLastEvent] = useState(null);
  const [notifications, setNotifications] = useState([]);
  const alive = useRef(true);

  const refreshNotifications = useCallback(async () => {
    try {
      const items = await dashboardAPI.notifications();
      if (alive.current) setNotifications(items);
    } catch { /* the bell keeps its last known state; pages show their own errors */ }
  }, []);

  useEffect(() => {
    alive.current = true;
    refreshNotifications();
    const timer = setInterval(refreshNotifications, 60000);
    const socket = createSocket('/api/ws/dashboard/events', {
      onStatus: setConnection,
      onMessage: (event) => {
        setLastEvent(event);
        setTick((value) => value + 1);
        refreshNotifications();
      },
    });
    return () => {
      alive.current = false;
      clearInterval(timer);
      socket.close();
    };
  }, [refreshNotifications]);

  const value = useMemo(() => ({ connection, tick, lastEvent, notifications, refreshNotifications }), [connection, tick, lastEvent, notifications, refreshNotifications]);
  return <LiveContext.Provider value={value}>{children}</LiveContext.Provider>;
}

export function useLive() {
  const context = useContext(LiveContext);
  if (!context) throw new Error('useLive must be used inside <LiveProvider>');
  return context;
}
