import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, Bell, CheckCircle2, LogOut, Menu, Monitor, Moon, Settings, ShieldQuestion, Sun, User, Wifi, WifiOff } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useLive } from '../../context/LiveContext';
import { useTheme } from '../../context/ThemeContext';
import { cn } from '../../lib/cn';
import { timeAgo } from '../../lib/format';
import Dropdown from '../ui/Dropdown';
import IconButton from '../ui/IconButton';
import GlobalSearch from './GlobalSearch';

const CONNECTION = {
  open: { label: 'Live', className: 'bg-ok-soft text-ok', icon: Wifi, title: 'Receiving live updates' },
  connecting: { label: 'Connecting', className: 'bg-warn-soft text-warn', icon: Wifi, title: 'Connecting to live updates' },
  reconnecting: { label: 'Reconnecting', className: 'bg-warn-soft text-warn', icon: WifiOff, title: 'Connection lost; retrying' },
  denied: { label: 'Offline', className: 'bg-bad-soft text-bad', icon: WifiOff, title: 'The server refused the live connection; sign in again' },
  closed: { label: 'Offline', className: 'bg-bad-soft text-bad', icon: WifiOff, title: 'Not connected' },
};

function ConnectionPill() {
  const { connection } = useLive();
  const state = CONNECTION[connection] || CONNECTION.closed;
  return (
    <span title={state.title} role="status" className={cn('hidden items-center gap-1.5 rounded-full px-2.5 py-1 text-meta font-semibold sm:inline-flex', state.className)}>
      <state.icon className="h-3.5 w-3.5" aria-hidden="true" />
      {state.label}
    </span>
  );
}

const THEME_CYCLE = { light: 'dark', dark: 'system', system: 'light' };
const THEME_ICON = { light: Sun, dark: Moon, system: Monitor };

function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const next = THEME_CYCLE[theme];
  return <IconButton label={`Theme: ${theme}. Switch to ${next}`} icon={THEME_ICON[theme]} onClick={() => setTheme(next)} />;
}

function Notifications() {
  const { notifications } = useLive();
  const count = notifications.length;
  return (
    <Dropdown
      width="w-[22rem] max-w-[calc(100vw-1.5rem)]"
      header={<p className="text-card-title text-ink">Needs your attention</p>}
      trigger={(props) => (
        <IconButton label={count ? `Notifications, ${count} need attention` : 'Notifications'} icon={Bell} badge={count || null} {...props} />
      )}
    >
      {(close) => (count === 0 ? (
        <div className="px-3 py-8 text-center">
          <CheckCircle2 className="mx-auto h-6 w-6 text-ok" aria-hidden="true" />
          <p className="mt-2 text-secondary font-medium text-ink">You are all caught up</p>
          <p className="text-meta text-ink-3">No plans are waiting and no runs have failed.</p>
        </div>
      ) : (
        <ul className="max-h-80 overflow-y-auto py-1">
          {notifications.map((item) => (
            <li key={item.id}>
              <Link to={`/runs/${item.run_id}`} onClick={close} className="flex gap-3 rounded-md px-2.5 py-2 hover:bg-sunken">
                {item.kind === 'approval'
                  ? <ShieldQuestion className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden="true" />
                  : <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-bad" aria-hidden="true" />}
                <span className="min-w-0">
                  <span className="block text-secondary font-medium text-ink">{item.title}{item.project_name ? ` · ${item.project_name}` : ''}</span>
                  <span className="block truncate text-meta text-ink-3">{item.message}</span>
                  <span className="block text-meta text-ink-3">{timeAgo(item.created_at)}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      ))}
    </Dropdown>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const initial = (user?.name || user?.email || '?').charAt(0).toUpperCase();
  return (
    <Dropdown
      width="w-60"
      header={(
        <div className="min-w-0">
          <p className="truncate text-secondary font-semibold text-ink">{user?.name}</p>
          <p className="truncate text-meta text-ink-3">{user?.email}</p>
        </div>
      )}
      trigger={(props) => (
        <button type="button" aria-label="Account menu" className="flex items-center gap-2 rounded-full p-0.5 pr-2 transition-colors hover:bg-sunken" {...props}>
          <span className="grid h-8 w-8 place-items-center overflow-hidden rounded-full bg-brand-soft text-secondary font-semibold text-brand-ink">
            {user?.avatar ? <img src={user.avatar} alt="" referrerPolicy="no-referrer" className="h-full w-full object-cover" /> : initial}
          </span>
        </button>
      )}
      items={[
        { label: 'Profile', icon: User, to: '/settings?tab=profile' },
        { label: 'Settings', icon: Settings, to: '/settings' },
        { divider: true },
        { label: 'Sign out', icon: LogOut, danger: true, onClick: () => { logout(); navigate('/login'); } },
      ]}
    />
  );
}

export default function Header({ onOpenMobile }) {
  return (
    <header className="sticky top-0 z-30 flex h-header items-center gap-3 border-b border-line bg-surface/85 px-4 backdrop-blur-md sm:px-6">
      <div className="md:hidden"><IconButton label="Open navigation" icon={Menu} onClick={onOpenMobile} /></div>
      <GlobalSearch className="w-full max-w-md" />
      <div className="ml-auto flex items-center gap-1.5">
        <ConnectionPill />
        <ThemeToggle />
        <Notifications />
        <UserMenu />
      </div>
    </header>
  );
}

