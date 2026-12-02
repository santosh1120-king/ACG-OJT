import { useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { projectsAPI } from '../services/api';
import { useAsync } from './useAsync';

const KEY = 'last-project';
const readLast = () => { try { return localStorage.getItem(KEY); } catch { return null; } };

/**
 * Load the user's projects and track which one is selected. The choice lives in the URL (?project=)
 * so links are shareable, and falls back to the last project used, then the first one.
 */
export function useProjectSelection() {
  const projects = useAsync(() => projectsAPI.list(), []);
  const [params, setParams] = useSearchParams();
  const list = projects.data || [];
  const wanted = params.get('project') || readLast();
  const selected = list.find((project) => project.id === wanted) || list[0] || null;

  const select = useCallback((id) => {
    try { localStorage.setItem(KEY, id); } catch { /* remembering the choice is optional */ }
    setParams((current) => { const next = new URLSearchParams(current); next.set('project', id); return next; }, { replace: true });
  }, [setParams]);

  return { projects, list, selected, select };
}
