import { Link } from 'react-router-dom';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import { Card, CardHeader } from '../ui/Card';

/** True when the app is served from a public address rather than the developer's own machine. */
export const isHostedSite = (hostname = window.location.hostname) => !['localhost', '127.0.0.1', '[::1]'].includes(hostname);

export const HOSTED_DOCKER_NOTE = 'You can plan and review runs here, but approved plans cannot execute on this hosted version. Run the app on a machine with Docker to execute code.';

/** Turn the backend's system status into a list of things the operator still has to set up. */
export function setupIssues(status, hosted = isHostedSite()) {
  if (!status) return [];
  const issues = [];
  if (!status.database.reachable) {
    issues.push({ id: 'db', title: 'Database unreachable', fix: 'Check SUPABASE_URL and SUPABASE_KEY in backend/.env.' });
  } else if (!status.database.schema_ready) {
    const missing = status.database.missing_tables;
    issues.push({
      id: 'schema',
      title: missing.length ? `Database tables missing: ${missing.join(', ')}` : 'Database schema is out of date',
      fix: 'Run database/schema.sql in the Supabase SQL editor (it is safe to run again). Projects and runs cannot be saved until you do.',
    });
  }
  if (status.database.key_role === 'anon') {
    issues.push({ id: 'key', title: 'Backend is using the public anon key', fix: 'Set SUPABASE_KEY to the service_role key, then run database/security_rls.sql to lock down public access.' });
  }
  if (!status.llm.configured) {
    issues.push({ id: 'llm', title: 'No AI provider key configured', fix: 'Set GROQ_API_KEY, GEMINI_API_KEY or OPENAI_API_KEY in backend/.env. Without one, plans are a single placeholder task and no code is written.' });
  }
  if (!status.docker.available) {
    issues.push(hosted
      ? { id: 'docker', title: 'Code execution is not available on this site', fix: HOSTED_DOCKER_NOTE }
      : { id: 'docker', title: 'Docker is not available', fix: `Install and start Docker, then build the sandbox image (${status.docker.image}). Code execution and validation need it.` });
  }
  if (status.security.default_jwt_secret) {
    issues.push({ id: 'jwt', title: 'Default JWT secret in use', fix: 'Set JWT_SECRET_KEY to a long random value.' });
  }
  return issues;
}

/** A dashboard card listing missing setup, or confirming that every service is ready. */
export default function SetupChecklist({ status }) {
  const issues = setupIssues(status);
  if (!status) return null;
  if (!issues.length) {
    return (
      <Card className="flex items-center gap-3 !py-3">
        <CheckCircle2 className="h-5 w-5 text-ok" aria-hidden="true" />
        <p className="text-secondary text-ink-2">Database, AI provider and Docker sandbox are all ready.</p>
      </Card>
    );
  }
  // On the hosted site a missing sandbox is a known limit, not something the visitor has to set up.
  const limitOnly = isHostedSite() && issues.length === 1 && issues[0].id === 'docker';
  return (
    <Card className="border-warn/40 bg-warn-soft/40">
      <CardHeader
        icon={AlertTriangle}
        title={limitOnly ? 'Hosted version' : `Setup needed (${issues.length})`}
        description="These items limit what the agent can do right now."
        actions={<Link to="/settings?tab=system" className="text-secondary font-medium text-brand hover:underline">View details</Link>}
      />
      <ul className="mt-3 space-y-2.5">
        {issues.map((issue) => (
          <li key={issue.id} className="rounded-control border border-line bg-surface p-3">
            <p className="text-secondary font-semibold text-ink">{issue.title}</p>
            <p className="mt-0.5 text-secondary text-ink-2">{issue.fix}</p>
          </li>
        ))}
      </ul>
    </Card>
  );
}
