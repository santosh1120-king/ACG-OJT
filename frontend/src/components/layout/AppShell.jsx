import { useCallback, useState } from 'react';
import { Outlet } from 'react-router-dom';
import { LiveProvider } from '../../context/LiveContext';
import Header from './Header';
import Sidebar from './Sidebar';

const KEY = 'sidebar-collapsed';
const readCollapsed = () => {
  try { return localStorage.getItem(KEY) === '1'; } catch { return false; }
};

/** The signed-in layout: sidebar, header and the routed page. Owns the single live connection. */
export default function AppShell() {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [mobileOpen, setMobileOpen] = useState(false);

  const toggle = () => {
    setCollapsed((value) => {
      try { localStorage.setItem(KEY, value ? '0' : '1'); } catch { /* preference simply is not remembered */ }
      return !value;
    });
  };
  const closeMobile = useCallback(() => setMobileOpen(false), []);

  return (
    <LiveProvider>
      <a href="#main" className="sr-only z-[70] rounded-control bg-surface px-3 py-2 text-secondary font-medium text-brand focus:not-sr-only focus:fixed focus:left-3 focus:top-3">Skip to content</a>
      <div className="flex min-h-screen bg-canvas">
        <Sidebar collapsed={collapsed} onToggle={toggle} mobileOpen={mobileOpen} onCloseMobile={closeMobile} />
        <div className="flex min-w-0 flex-1 flex-col">
          <Header onOpenMobile={() => setMobileOpen(true)} />
          <main id="main" tabIndex={-1} className="min-w-0 flex-1 px-4 py-6 focus:outline-none sm:px-6 lg:px-8">
            <div className="mx-auto w-full max-w-[84rem]"><Outlet /></div>
          </main>
        </div>
      </div>
    </LiveProvider>
  );
}
