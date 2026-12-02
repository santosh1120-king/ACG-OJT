import axios from 'axios';

// Use an explicit backend URL in deployed builds and the local API during development.
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
export const WEBSOCKET_BASE_URL = API_BASE_URL.replace(/^http/, 'ws');

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

// Add the saved login token to every request that goes to the backend.
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// If a token has expired, clear the old login and return the user to the sign-in screen.
// A failed Google sign-in is also a 401, but it must show its own error instead of reloading the page.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const isSignIn = error.config?.url?.includes('/auth/google');
    if (error.response?.status === 401 && !isSignIn) {
      localStorage.removeItem('access_token');
      localStorage.removeItem('user');
      if (window.location.pathname !== '/login') window.location.assign('/login');
    }
    return Promise.reject(error);
  },
);

const data = (promise) => promise.then((response) => response.data);

export const authAPI = {
  // The Google credential travels in the request body so it never appears in URLs or server logs.
  googleLogin: (token) => api.post('/auth/google', { token }),
  getMe: () => api.get('/auth/me'),
  updateMe: (name) => data(api.patch('/auth/me', { name })),
};

export const projectsAPI = {
  list: () => data(api.get('/api/projects')),
  get: (id) => data(api.get(`/api/projects/${id}`)),
  create: (payload) => data(api.post('/api/projects', payload)),
  update: (id, payload) => data(api.put(`/api/projects/${id}`, payload)),
  remove: (id) => api.delete(`/api/projects/${id}`),
};

export const requirementsAPI = {
  list: (projectId) => data(api.get(`/api/projects/${projectId}/requirements`)),
  create: (projectId, payload) => data(api.post(`/api/projects/${projectId}/requirements`, payload)),
  update: (projectId, id, payload) => data(api.put(`/api/projects/${projectId}/requirements/${id}`, payload)),
  remove: (projectId, id) => api.delete(`/api/projects/${projectId}/requirements/${id}`),
  upload: (projectId, file) => {
    const form = new FormData();
    form.append('file', file);
    return data(api.post(`/api/projects/${projectId}/requirements/upload`, form));
  },
};

export const workspaceAPI = {
  tree: (projectId) => data(api.get(`/api/projects/${projectId}/workspace/tree`)),
  read: (projectId, path) => data(api.get(`/api/projects/${projectId}/workspace/file`, { params: { path } })),
  save: (projectId, path, content) => data(api.put(`/api/projects/${projectId}/workspace/file`, { path, content })),
  create: (projectId, path, content = '') => data(api.post(`/api/projects/${projectId}/workspace/file`, { path, content })),
  remove: (projectId, path) => api.delete(`/api/projects/${projectId}/workspace/file`, { params: { path } }),
  search: (projectId, q) => data(api.get(`/api/projects/${projectId}/workspace/search`, { params: { q } })),
};

export const runsAPI = {
  list: (params) => data(api.get('/agent-runs', { params })),
  start: (payload) => data(api.post('/agent-runs', payload)),
  get: (runId) => data(api.get(`/agent-runs/${runId}`)),
  history: (runId) => data(api.get(`/agent-runs/${runId}/events/history`)),
  // decision: { approved: true } | { approved: false } | { request_changes: true }
  decide: (runId, decision, notes) => data(api.post(`/agent-runs/${runId}/approval`, { approved: false, request_changes: false, ...decision, notes: notes || null })),
};

export const dashboardAPI = {
  summary: () => data(api.get('/api/dashboard/summary')),
  activeRuns: () => data(api.get('/api/runs/active')),
  approvals: () => data(api.get('/api/approvals/pending')),
  activity: () => data(api.get('/api/activity/recent')),
  errors: () => data(api.get('/api/errors/recent')),
  notifications: () => data(api.get('/api/notifications')),
};

export const systemAPI = {
  status: () => data(api.get('/api/system/status')),
};

export default api;
