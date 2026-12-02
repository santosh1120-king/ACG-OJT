import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { createRef } from 'react';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const auth = vi.hoisted(() => ({ value: { user: null, loading: false } }));
vi.mock('./context/AuthContext', () => ({ useAuth: () => auth.value, AuthProvider: ({ children }) => children }));
vi.mock('./services/api', () => ({
  default: {}, API_BASE_URL: 'http://test', WEBSOCKET_BASE_URL: 'ws://test',
  runsAPI: { decide: vi.fn() },
}));

import { runsAPI } from './services/api';
import { ProtectedRoute, PublicRoute } from './App';
import ApprovalPanel from './components/runs/ApprovalPanel';
import { ToastProvider } from './components/ui/Toast';
import CodeEditor from './components/workspace/CodeEditor';
import { buildTree } from './components/workspace/FileTree';
import WorkflowPipeline from './components/runs/WorkflowPipeline';
import { deriveStages } from './lib/workflow';

const at = (path, element) => render(
  <MemoryRouter initialEntries={[path]}>
    <Routes>
      <Route path="/login" element={<div>login page</div>} />
      <Route path="/dashboard" element={<div>dashboard page</div>} />
      <Route path="/secret" element={element} />
    </Routes>
  </MemoryRouter>,
);

describe('route guards', () => {
  beforeEach(() => { auth.value = { user: null, loading: false }; });

  it('sends a signed-out visitor to the login page', () => {
    at('/secret', <ProtectedRoute><div>private</div></ProtectedRoute>);
    expect(screen.getByText('login page')).toBeInTheDocument();
    expect(screen.queryByText('private')).toBeNull();
  });

  it('shows a signed-in user the protected page', () => {
    auth.value = { user: { id: 'u1' }, loading: false };
    at('/secret', <ProtectedRoute><div>private</div></ProtectedRoute>);
    expect(screen.getByText('private')).toBeInTheDocument();
  });

  it('waits (without redirecting) while the session is being checked', () => {
    auth.value = { user: null, loading: true };
    at('/secret', <ProtectedRoute><div>private</div></ProtectedRoute>);
    expect(screen.queryByText('login page')).toBeNull();
    expect(screen.queryByText('private')).toBeNull();
  });

  it('keeps a signed-in user off the login page', () => {
    auth.value = { user: { id: 'u1' }, loading: false };
    at('/secret', <PublicRoute><div>login form</div></PublicRoute>);
    expect(screen.getByText('dashboard page')).toBeInTheDocument();
  });
});

describe('ApprovalPanel', () => {
  const run = { id: 'run-1', repository_path: '/work/repo', tasks: [{ task_id: 't1' }] };
  const renderPanel = (onDecided = vi.fn()) => render(<ToastProvider><ApprovalPanel run={run} onDecided={onDecided} /></ToastProvider>);
  beforeEach(() => { runsAPI.decide.mockReset(); runsAPI.decide.mockResolvedValue({ id: 'run-1', status: 'running' }); });

  it('asks for confirmation before approving, then sends an approval', async () => {
    const onDecided = vi.fn();
    renderPanel(onDecided);
    await userEvent.click(screen.getByRole('button', { name: 'Approve and run' }));
    expect(runsAPI.decide).not.toHaveBeenCalled();
    expect(screen.getByRole('dialog', { name: /Approve and run this plan/ })).toBeInTheDocument();
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Approve and run' }));
    await waitFor(() => expect(runsAPI.decide).toHaveBeenCalledWith('run-1', { approved: true }, ''));
    await waitFor(() => expect(onDecided).toHaveBeenCalled());
  });

  it('will not request changes without notes, and never calls the API', async () => {
    renderPanel();
    await userEvent.click(screen.getByRole('button', { name: 'Request changes' }));
    expect(screen.getByRole('alert')).toHaveTextContent(/Describe the changes/);
    expect(runsAPI.decide).not.toHaveBeenCalled();
  });

  it('sends the notes with a change request', async () => {
    renderPanel();
    await userEvent.type(screen.getByLabelText(/Reviewer notes/), 'Split into two tasks');
    await userEvent.click(screen.getByRole('button', { name: 'Request changes' }));
    await waitFor(() => expect(runsAPI.decide).toHaveBeenCalledWith('run-1', { request_changes: true }, 'Split into two tasks'));
  });

  it('rejecting is confirmed and sends a rejection', async () => {
    renderPanel();
    await userEvent.click(screen.getByRole('button', { name: 'Reject' }));
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Reject run' }));
    await waitFor(() => expect(runsAPI.decide).toHaveBeenCalledWith('run-1', { approved: false }, ''));
  });

  it('shows an error toast and keeps working when the server refuses', async () => {
    runsAPI.decide.mockRejectedValueOnce({ response: { data: { detail: 'Run is not awaiting approval' } } });
    renderPanel();
    await userEvent.click(screen.getByRole('button', { name: 'Reject' }));
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Reject run' }));
    expect(await screen.findByText('Run is not awaiting approval')).toBeInTheDocument();
  });
});

describe('CodeEditor', () => {
  it('reports typing, saves on Ctrl+S, and indents with Tab', () => {
    const onChange = vi.fn();
    const onSave = vi.fn();
    render(<CodeEditor value="const a = 1;" language="js" onChange={onChange} onSave={onSave} />);
    const area = screen.getByRole('textbox', { name: 'Code editor' });
    fireEvent.change(area, { target: { value: 'const a = 2;' } });
    expect(onChange).toHaveBeenCalledWith('const a = 2;');
    fireEvent.keyDown(area, { key: 's', ctrlKey: true });
    expect(onSave).toHaveBeenCalledOnce();
    area.setSelectionRange(0, 0);
    fireEvent.keyDown(area, { key: 'Tab' });
    expect(onChange).toHaveBeenLastCalledWith('  const a = 1;');
  });

  it('shows a line number for every line and does not lose text in the highlight layer', () => {
    const { container } = render(<CodeEditor value={'a\nb\nc'} language="plain" onChange={() => {}} />);
    expect([...container.querySelectorAll('div[aria-hidden=true] > div')].map((n) => n.textContent)).toEqual(['1', '2', '3']);
    expect(container.querySelector('pre').textContent.replace(/\n$/, '')).toBe('a\nb\nc');
  });

  it('exposes goToLine through its ref', () => {
    const ref = createRef();
    render(<CodeEditor ref={ref} value={'one\ntwo\nthree'} language="plain" onChange={() => {}} />);
    ref.current.goToLine(2);
    const area = screen.getByRole('textbox');
    expect(area.value.slice(area.selectionStart, area.selectionEnd)).toBe('two');
  });
});

describe('buildTree', () => {
  it('nests files in folders, folders first, sorted by name', () => {
    const tree = buildTree([
      { path: 'src', name: 'src', type: 'dir' }, { path: 'src/b.js', name: 'b.js', type: 'file' }, { path: 'src/a.js', name: 'a.js', type: 'file' },
      { path: 'z.txt', name: 'z.txt', type: 'file' }, { path: 'docs', name: 'docs', type: 'dir' },
    ]);
    expect(tree.children.map((n) => n.name)).toEqual(['docs', 'src', 'z.txt']);
    expect(tree.children[1].children.map((n) => n.name)).toEqual(['a.js', 'b.js']);
  });
});

describe('WorkflowPipeline', () => {
  it('renders all eight stages with a text caption each', () => {
    const stages = deriveStages({ status: 'awaiting_approval' }, [
      { id: '1', event_type: 'PLAN_GENERATED', created_at: '2026-01-01T00:00:00Z' }, { id: '2', event_type: 'ARCHITECTURE_INSPECTED', created_at: '2026-01-01T00:00:01Z' },
    ]);
    render(<WorkflowPipeline stages={stages} />);
    expect(screen.getAllByRole('listitem')).toHaveLength(8);
    expect(screen.getByText('Waiting for you')).toBeInTheDocument();
    expect(screen.getAllByText('Done')).toHaveLength(2);
  });
});
