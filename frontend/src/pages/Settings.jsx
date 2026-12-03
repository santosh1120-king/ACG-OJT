import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Cpu, Database, KeyRound, Monitor, Moon, Palette, RefreshCw, ShieldCheck, Sun, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useAsync } from '../hooks/useAsync';
import { authAPI, systemAPI } from '../services/api';
import { cn } from '../lib/cn';
import { errorMessage } from '../lib/format';
import Button from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import { Field, Input } from '../components/ui/Field';
import PageHeader from '../components/ui/PageHeader';
import { ErrorState, LoadingState } from '../components/ui/States';
import { Tabs } from '../components/ui/Tabs';
import { useToast } from '../components/ui/Toast';
import { setupIssues } from '../components/dashboard/SetupChecklist';

function ProfileTab() {
  const { user, updateUser } = useAuth();
  const toast = useToast();
  const [name, setName] = useState(user?.name || '');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const changed = name.trim() !== (user?.name || '');

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      updateUser(await authAPI.updateMe(name.trim()));
      toast.success('Profile updated', 'Your display name was saved.');
    } catch (failure) {
      setError(errorMessage(failure, 'Could not update your profile.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className="max-w-2xl">
      <CardHeader icon={User} title="Profile" description="Your email and photo come from your Google account and cannot be edited here." />
      <div className="mt-5 flex items-center gap-4">
        <span className="grid h-14 w-14 place-items-center overflow-hidden rounded-full bg-brand-soft text-section-title text-brand-ink">
          {user?.avatar ? <img src={user.avatar} alt="" referrerPolicy="no-referrer" className="h-full w-full object-cover" /> : (user?.name || '?').charAt(0).toUpperCase()}
        </span>
        <div className="min-w-0"><p className="truncate text-card-title text-ink">{user?.name}</p><p className="truncate text-secondary text-ink-3">{user?.email}</p></div>
      </div>
      <form onSubmit={save} className="mt-6 space-y-4">
        <Field label="Display name" error={error} required>{(props) => <Input {...props} value={name} onChange={(event) => setName(event.target.value)} maxLength={120} />}</Field>
        <Field label="Email" hint="Managed by Google.">{(props) => <Input {...props} value={user?.email || ''} readOnly disabled />}</Field>
        <Button type="submit" variant="primary" loading={saving} disabled={!changed || !name.trim()}>Save changes</Button>
      </form>
    </Card>
  );
}

const THEMES = [
  { id: 'light', label: 'Light', icon: Sun, description: 'Bright surfaces' },
  { id: 'dark', label: 'Dark', icon: Moon, description: 'Easier on the eyes at night' },
  { id: 'system', label: 'System', icon: Monitor, description: 'Match your device' },
];

function AppearanceTab() {
  const { theme, setTheme } = useTheme();
  return (
    <Card className="max-w-2xl">
      <CardHeader icon={Palette} title="Appearance" description="Saved in this browser and applied immediately." />
      <div role="radiogroup" aria-label="Theme" className="mt-5 grid gap-3 sm:grid-cols-3">
        {THEMES.map(({ id, label, icon: Icon, description }) => (
          <button key={id} type="button" role="radio" aria-checked={theme === id} onClick={() => setTheme(id)}
            className={cn('rounded-card border p-4 text-left transition-colors', theme === id ? 'border-brand bg-brand-soft ring-1 ring-brand' : 'border-line hover:bg-sunken')}>
            <Icon className="h-5 w-5 text-brand" aria-hidden="true" />
            <p className="mt-2 text-secondary font-semibold text-ink">{label}</p>
            <p className="text-meta text-ink-3">{description}</p>
          </button>
        ))}
      </div>
    </Card>
  );
}

function Row({ icon: Icon, title, ok, detail, fix }) {
  return (
    <li className="flex gap-3 py-3.5 first:pt-0 last:pb-0">
      <span className={cn('mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg', ok ? 'bg-ok-soft text-ok' : 'bg-warn-soft text-warn')}><Icon className="h-4 w-4" aria-hidden="true" /></span>
      <div className="min-w-0 flex-1">
        <p className="flex items-center gap-2 text-secondary font-semibold text-ink">{title}
          {ok ? <span className="inline-flex items-center gap-1 text-meta font-medium text-ok"><CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />Ready</span>
            : <span className="inline-flex items-center gap-1 text-meta font-medium text-warn"><AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />Needs attention</span>}</p>
        <p className="text-secondary text-ink-2">{detail}</p>
        {!ok && fix ? <p className="mt-1 rounded-md bg-sunken px-2.5 py-1.5 text-secondary text-ink-2">{fix}</p> : null}
      </div>
    </li>
  );
}

function SystemTab() {
  const status = useAsync(() => systemAPI.status(), []);
  if (status.loading && !status.data) return <LoadingState label="Checking services…" />;
  if (status.error && !status.data) return <ErrorState title="Could not read system status" message={errorMessage(status.error)} onRetry={() => status.reload()} />;
  const s = status.data;
  const issues = setupIssues(s);
  const fixFor = (id) => issues.find((issue) => issue.id === id)?.fix;
  return (
    <div className="max-w-3xl space-y-6">
      <Card>
        <CardHeader icon={ShieldCheck} title="Service status" description="Checked live by the server. These values are set with environment variables on the server, so they are shown here but cannot be changed from the browser."
          actions={<Button size="sm" icon={RefreshCw} onClick={() => status.reload({ silent: true })}>Re-check</Button>} />
        <ul className="mt-5 divide-y divide-line">
          <Row icon={Database} title="Database (Supabase)" ok={s.database.reachable && s.database.schema_ready}
            detail={!s.database.reachable ? 'The server cannot reach Supabase.' : s.database.schema_ready ? 'Reachable and every required table exists.' : s.database.missing_tables.length ? `Missing tables: ${s.database.missing_tables.join(', ')}.` : 'Schema is out of date.'}
            fix={fixFor('db') || fixFor('schema')} />
          <Row icon={KeyRound} title="Database key" ok={s.database.key_role !== 'anon'}
            detail={`The server is using a "${s.database.key_role}" key.`} fix={fixFor('key')} />
          <Row icon={Cpu} title="AI provider" ok={s.llm.configured}
            detail={s.llm.configured ? `${{ groq: 'Groq', gemini: 'Gemini', openai: 'OpenAI' }[s.llm.provider] || s.llm.provider} · model ${s.llm.model}` : 'No provider key is set.'} fix={fixFor('llm')} />
          <Row icon={ShieldCheck} title="Docker sandbox" ok={s.docker.available}
            detail={s.docker.available ? `Docker is running. Sandbox image: ${s.docker.image}` : 'Docker is not reachable.'} fix={fixFor('docker')} />
          <Row icon={KeyRound} title="Session security" ok={!s.security.default_jwt_secret}
            detail={s.security.default_jwt_secret ? 'The default JWT secret is in use.' : 'A custom JWT secret is configured.'} fix={fixFor('jwt')} />
        </ul>
      </Card>
      <Card>
        <CardHeader title="Agent limits" description="Applied to every run." />
        <dl className="mt-4 grid gap-4 sm:grid-cols-3">
          <div><dt className="text-meta text-ink-3">Max retries per task</dt><dd className="text-card-title text-ink tabular-nums">{s.agent.max_retries}</dd></div>
          <div><dt className="text-meta text-ink-3">Command timeout</dt><dd className="text-card-title text-ink tabular-nums">{s.agent.command_timeout_seconds} s</dd></div>
          <div className="sm:col-span-3"><dt className="text-meta text-ink-3">Workspace root</dt><dd className="break-all font-mono text-secondary text-ink">{s.agent.workspace_root}</dd></div>
        </dl>
      </Card>
    </div>
  );
}

export default function Settings() {
  const [params, setParams] = useSearchParams();
  const tab = ['profile', 'appearance', 'system'].includes(params.get('tab')) ? params.get('tab') : 'profile';
  return (
    <>
      <PageHeader title="Settings" description="Your profile, appearance, and the status of the services behind the agents." />
      <Tabs value={tab} onChange={(id) => setParams({ tab: id }, { replace: true })} label="Settings sections"
        tabs={[{ id: 'profile', label: 'Profile', icon: User }, { id: 'appearance', label: 'Appearance', icon: Palette }, { id: 'system', label: 'System', icon: Cpu }]} />
      <div role="tabpanel" className="pt-6">
        {tab === 'profile' ? <ProfileTab /> : null}
        {tab === 'appearance' ? <AppearanceTab /> : null}
        {tab === 'system' ? <SystemTab /> : null}
      </div>
    </>
  );
}
