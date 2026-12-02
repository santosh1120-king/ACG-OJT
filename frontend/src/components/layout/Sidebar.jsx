import { useEffect } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  CheckCircle2, ChevronLeft, ChevronRight, Clock, Code2, FolderKanban, LayoutDashboard, ListTodo, PlayCircle, Settings, X,
} from 'lucide-react';
import { cn } from '../../lib/cn';
import { useLive } from '../../context/LiveContext';
import Tooltip from '../ui/Tooltip';
import IconButton from '../ui/IconButton';

const NAV = [
  { name: 'Dashboard', icon: LayoutDashboard, path: '/dashboard' },
  { name: 'Projects', icon: FolderKanban, path: '/projects' },
  { name: 'Requirements', icon: ListTodo, path: '/requirements' },
  { name: 'Agent Runs', icon: PlayCircle, path: '/runs' },
  { name: 'Workspace', icon: Code2, path: '/workspace' },
  { name: 'Reviews', icon: CheckCircle2, path: '/reviews', badge: true },
  { name: 'History', icon: Clock, path: '/history' },
];

function NavItem({ item, collapsed, badge, onNavigate }) {
  const link = (
    <NavLink
      to={item.path}
      onClick={onNavigate}
      className={({ isActive }) => cn(
        'group relative flex items-center gap-3 rounded-control px-3 py-2 text-body font-medium transition-colors',
        collapsed && 'justify-center px-0',
        isActive ? 'bg-white/10 text-nav-ink' : 'text-nav-muted hover:bg-white/5 hover:text-nav-ink',
      )}
    >
      {({ isActive }) => (
        <>
          {isActive ? <span className="absolute inset-y-1.5 left-0 w-0.5 rounded-full bg-brand" aria-hidden="true" /> : null}
          <item.icon className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
          <span className={cn('truncate', collapsed && 'sr-only')}>{item.name}</span>
          {badge > 0 ? (
            <span className={cn('ml-auto grid h-5 min-w-5 place-items-center rounded-full bg-warn px-1.5 text-[11px] font-bold text-slate-950', collapsed && 'absolute right-1 top-0.5 ml-0 h-4 min-w-4 px-1 text-[10px]')}
              aria-label={`${badge} pending`}>{badge}</span>
          ) : null}
        </>
      )}
    </NavLink>
  );
  return collapsed ? <Tooltip label={item.name} position="right" className="flex">{link}</Tooltip> : link;
}

/**
 * Left navigation. On desktop it can collapse to icons; below the `md` breakpoint it becomes a drawer
 * that the header's menu button opens and that closes when a link is chosen.
 */
export default function Sidebar({ collapsed, onToggle, mobileOpen, onCloseMobile }) {
  const { notifications } = useLive();
  const pending = notifications.filter((item) => item.kind === 'approval').length;
  const location = useLocation();

  // Close the drawer whenever the route changes.
  useEffect(() => { onCloseMobile(); }, [location.pathname]); // eslint-disable-line react-hooks/exhaustive-deps

  const body = (isCollapsed) => (
    <>
      <div className={cn('flex h-header shrink-0 items-center gap-3 px-4', isCollapsed && 'justify-center px-0')}>
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand text-on-brand shadow-lg shadow-brand/30"><Code2 className="h-5 w-5" aria-hidden="true" /></span>
        {!isCollapsed ? (
          <div className="min-w-0 leading-tight">
            <p className="truncate text-card-title text-nav-ink">AutoDev OS</p>
            <p className="truncate text-meta text-nav-muted">Autonomous coding agent</p>
          </div>
        ) : null}
      </div>
      <nav aria-label="Main navigation" className="flex-1 space-y-0.5 overflow-y-auto px-3 py-2">
        {NAV.map((item) => (
          <NavItem key={item.path} item={item} collapsed={isCollapsed} badge={item.badge ? pending : 0} onNavigate={onCloseMobile} />
        ))}
      </nav>
      <div className="space-y-0.5 border-t border-white/10 p-3">
        <NavItem item={{ name: 'Settings', icon: Settings, path: '/settings' }} collapsed={isCollapsed} onNavigate={onCloseMobile} />
      </div>
    </>
  );

  return (
    <>
      <aside
        aria-label="Sidebar"
        className={cn('sticky top-0 hidden h-screen shrink-0 flex-col border-r border-white/5 bg-nav transition-[width] duration-200 md:flex', collapsed ? 'w-sidebar-collapsed' : 'w-sidebar')}
      >
        {body(collapsed)}
        <button
          type="button"
          onClick={onToggle}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-expanded={!collapsed}
          className="absolute -right-3 top-[4.5rem] grid h-6 w-6 place-items-center rounded-full border border-line bg-surface text-ink-2 shadow-card hover:text-ink"
        >
          {collapsed ? <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" /> : <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />}
        </button>
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-slate-950/60" onClick={onCloseMobile} aria-hidden="true" />
          <aside aria-label="Navigation drawer" className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] animate-fade-in flex-col bg-nav shadow-pop">
            <div className="absolute right-2 top-3"><IconButton label="Close navigation" icon={X} className="text-nav-muted hover:bg-white/10 hover:text-nav-ink" onClick={onCloseMobile} tooltip="left" /></div>
            {body(false)}
          </aside>
        </div>
      ) : null}
    </>
  );
}
