import {
  LayoutDashboard, FolderKanban, ListTodo, 
  PlayCircle, Code2, CheckCircle2, Clock, 
  Settings, LogOut, Sparkles, CircleDot
} from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';

export default function Sidebar() {
  // The sidebar uses one data list so each navigation link is created consistently.
  const { logout } = useAuth();

  const navItems = [
    { name: 'Dashboard', icon: LayoutDashboard, path: '/dashboard' },
    { name: 'Projects', icon: FolderKanban, path: '/projects' },
    { name: 'Requirements', icon: ListTodo, path: '/requirements' },
    { name: 'Agent Runs', icon: PlayCircle, path: '/runs' },
    { name: 'Workspace', icon: Code2, path: '/workspace' },
    { name: 'Reviews', icon: CheckCircle2, path: '/reviews' },
    { name: 'History', icon: Clock, path: '/history' },
  ];

  return (
    <aside className="w-[17rem] bg-slate-950 text-slate-300 flex flex-col hidden md:flex h-screen sticky top-0 border-r border-white/10 shadow-2xl shadow-slate-950/30">
      <div className="p-6 pb-5">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-indigo-500 via-violet-500 to-cyan-400 shadow-lg shadow-indigo-500/30">
            <Code2 className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-white">AutoDev OS</h1>
            <p className="text-[10px] uppercase tracking-[0.18em] text-indigo-300">Build control center</p>
          </div>
        </div>
        <div className="mt-6 flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2 text-xs text-slate-400">
          <CircleDot className="h-3.5 w-3.5 text-emerald-400" />
          Workspace online
        </div>
      </div>
      
      {/* Create one visible navigation link for every item in the list above. */}
      <nav className="flex-1 px-4 space-y-1 overflow-y-auto">
        <p className="px-3 pb-2 text-[10px] font-bold uppercase tracking-[0.18em] text-slate-500">Workspace</p>
        {navItems.map((item) => (
          <NavLink
            key={item.name}
            to={item.path}
            className={({ isActive }) => 
              `flex items-center gap-3 px-3 py-2 rounded-lg transition-colors ${
                isActive
                  ? 'bg-gradient-to-r from-indigo-600 to-violet-600 text-white shadow-lg shadow-indigo-950/40'
                  : 'text-slate-400 hover:bg-white/[0.06] hover:text-white'
              }`
            }
          >
            <item.icon className="w-5 h-5" />
            {item.name}
          </NavLink>
        ))}
      </nav>

      <div className="p-4 border-t border-white/10 space-y-1">
        <NavLink to="/settings" className="flex items-center gap-3 px-3 py-2 rounded-lg text-slate-400 hover:bg-white/[0.06] hover:text-white transition-colors">
          <Settings className="w-5 h-5" />
          Settings
        </NavLink>
        <button onClick={logout} className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-rose-300 hover:bg-rose-500/10 transition-colors">
          <LogOut className="w-5 h-5" />
          Logout
        </button>
      </div>
    </aside>
  );
}
