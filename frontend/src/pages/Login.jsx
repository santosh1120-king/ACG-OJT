import { useState } from 'react';
import { GoogleLogin, GoogleOAuthProvider } from '@react-oauth/google';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, Code2, GitBranch, ShieldCheck, Terminal } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { errorMessage } from '../lib/format';

// Read the Google application ID from the frontend environment settings.
const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || '';
const isConfigured = GOOGLE_CLIENT_ID && !GOOGLE_CLIENT_ID.startsWith('YOUR_') && GOOGLE_CLIENT_ID !== 'your-google-client-id';

const POINTS = [
  { icon: GitBranch, title: 'Plan before it codes', text: 'Requirements become an ordered task plan you review and approve.' },
  { icon: Terminal, title: 'Runs in an isolated sandbox', text: 'Every command executes in Docker with no network and resource limits.' },
  { icon: ShieldCheck, title: 'You stay in control', text: 'Human approval gates the run, with bounded retries and a full audit trail.' },
];

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSuccess = async (response) => {
    // Give Google's credential to the backend, then move the user into the app.
    setError('');
    setBusy(true);
    try {
      await login(response.credential);
      navigate('/dashboard', { replace: true });
    } catch (failure) {
      setError(errorMessage(failure, 'Sign-in failed. Please try again.'));
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen bg-canvas lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
      <aside className="hidden flex-col justify-between bg-nav p-12 text-nav-ink lg:flex">
        <div className="flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand text-on-brand"><Code2 className="h-5 w-5" aria-hidden="true" /></span>
          <span className="text-section-title">AutoDev OS</span>
        </div>
        <div className="max-w-md space-y-8">
          <h2 className="text-[2rem] font-semibold leading-tight tracking-tight">An autonomous coding agent you can supervise.</h2>
          <ul className="space-y-5">
            {POINTS.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex gap-4">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-white/10"><Icon className="h-[18px] w-[18px]" aria-hidden="true" /></span>
                <span><span className="block text-card-title">{title}</span><span className="block text-secondary text-nav-muted">{text}</span></span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-meta text-nav-muted">Plan · Code · Execute · Validate · Debug · Review</p>
      </aside>

      <main className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand text-on-brand"><Code2 className="h-5 w-5" aria-hidden="true" /></span>
            <span className="text-section-title text-ink">AutoDev OS</span>
          </div>
          <h1 className="text-page-title text-ink">Sign in</h1>
          <p className="mt-1 text-body text-ink-3">Use your Google account to continue to your workspace.</p>

          <div className="mt-8 rounded-card border border-line bg-surface p-6 shadow-card">
            {isConfigured ? (
              <GoogleOAuthProvider clientId={GOOGLE_CLIENT_ID}>
                <div className="flex justify-center" aria-busy={busy}>
                  <GoogleLogin
                    onSuccess={handleSuccess}
                    onError={() => setError('Google sign-in could not be completed. Please try again.')}
                    useOneTap
                    theme="outline"
                    size="large"
                    shape="rectangular"
                    width="300"
                  />
                </div>
              </GoogleOAuthProvider>
            ) : (
              <div role="alert" className="flex gap-3 rounded-control bg-warn-soft p-3 text-secondary text-warn">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <p>Google sign-in is not configured. Set <code className="font-mono">VITE_GOOGLE_CLIENT_ID</code> in <code className="font-mono">frontend/.env</code> and restart the dev server.</p>
              </div>
            )}
            {busy ? <p role="status" className="mt-4 text-center text-secondary text-ink-3">Signing you in…</p> : null}
            {error ? (
              <p role="alert" className="mt-4 flex gap-2 rounded-control bg-bad-soft p-3 text-secondary text-bad">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />{error}
              </p>
            ) : null}
          </div>
          <p className="mt-6 text-center text-meta text-ink-3">Access is by Google account only. Projects and runs are private to each user.</p>
        </div>
      </main>
    </div>
  );
}
