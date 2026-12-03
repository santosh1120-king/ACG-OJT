import { describe, expect, it } from 'vitest';
import { isHostedSite, setupIssues } from './SetupChecklist';

const status = {
  database: { reachable: true, schema_ready: true, missing_tables: [], key_role: 'service_role' },
  llm: { configured: true }, docker: { available: false, image: 'img' }, security: { default_jwt_secret: false },
};

describe('Docker notice', () => {
  it('describes a limit on the hosted site and setup steps locally', () => {
    expect(setupIssues(status, true)[0].title).toBe('Code execution is not available on this site');
    expect(setupIssues(status, false)[0].title).toBe('Docker is not available');
    expect(setupIssues({ ...status, docker: { available: true } }, true)).toEqual([]);
  });

  it('tells hosted and local addresses apart', () => {
    expect(isHostedSite('localhost')).toBe(false);
    expect(isHostedSite('frontend-self-theta-21.vercel.app')).toBe(true);
  });
});
