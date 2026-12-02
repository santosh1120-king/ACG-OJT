import { useState } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { render, screen, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Plus } from 'lucide-react';
import { renderHook } from '@testing-library/react';
import { useAsync } from '../../hooks/useAsync';
import StatusBadge from './StatusBadge';
import IconButton from './IconButton';
import ConfirmDialog from './ConfirmDialog';
import Modal from './Modal';
import { Tabs } from './Tabs';
import Dropdown from './Dropdown';
import DataTable from './DataTable';
import { ToastProvider, useToast } from './Toast';
import { Field, Input } from './Field';

describe('StatusBadge', () => {
  it.each([
    ['pending', 'Pending'], ['running', 'Running'], ['retrying', 'Retrying'], ['awaiting_approval', 'Awaiting approval'],
    ['completed', 'Completed'], ['failed', 'Failed'], ['stopped', 'Stopped'], ['passed', 'Passed'],
  ])('shows a text label for %s (state is never color-only)', (status, label) => {
    render(<StatusBadge status={status} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it('falls back safely for an unknown status', () => {
    render(<StatusBadge status="mystery" />);
    expect(screen.getByText('mystery')).toBeInTheDocument();
  });
});

describe('IconButton', () => {
  it('exposes its label as the accessible name', () => {
    render(<IconButton label="Add item" icon={Plus} />);
    expect(screen.getByRole('button', { name: 'Add item' })).toBeInTheDocument();
  });

  it('refuses to render without a label so icon-only buttons are never unnamed', () => {
    const quiet = vi.spyOn(console, 'error').mockImplementation(() => {});
    expect(() => render(<IconButton icon={Plus} />)).toThrow(/requires a label/);
    quiet.mockRestore();
  });

  it('fires its click handler', async () => {
    const onClick = vi.fn();
    render(<IconButton label="Go" icon={Plus} onClick={onClick} />);
    await userEvent.click(screen.getByRole('button', { name: 'Go' }));
    expect(onClick).toHaveBeenCalledOnce();
  });
});

describe('ConfirmDialog', () => {
  it('confirms and cancels', async () => {
    const onConfirm = vi.fn();
    const onClose = vi.fn();
    render(<ConfirmDialog open onClose={onClose} onConfirm={onConfirm} title="Delete it?" message="This cannot be undone." confirmLabel="Delete" />);
    expect(screen.getByRole('dialog', { name: 'Delete it?' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }));
    expect(onConfirm).toHaveBeenCalledOnce();
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it('closes on Escape, but not while an action is in flight', async () => {
    const onClose = vi.fn();
    const { rerender } = render(<ConfirmDialog open onClose={onClose} onConfirm={() => {}} title="T" />);
    await userEvent.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalledTimes(1);
    rerender(<ConfirmDialog open loading onClose={onClose} onConfirm={() => {}} title="T" />);
    await userEvent.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('renders nothing when closed', () => {
    render(<ConfirmDialog open={false} onClose={() => {}} onConfirm={() => {}} title="Hidden" />);
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});

describe('Modal focus handling', () => {
  function Harness() {
    const [open, setOpen] = useState(false);
    return (
      <>
        <button onClick={() => setOpen(true)}>Open</button>
        <Modal open={open} onClose={() => setOpen(false)} title="Hello"><input aria-label="first" /><input aria-label="second" /></Modal>
      </>
    );
  }

  it('moves focus into the dialog, traps Tab, and restores focus on close', async () => {
    render(<Harness />);
    const trigger = screen.getByRole('button', { name: 'Open' });
    await userEvent.click(trigger);
    expect(screen.getByRole('dialog')).toContainElement(document.activeElement);
    for (let i = 0; i < 6; i += 1) await userEvent.tab();
    expect(screen.getByRole('dialog')).toContainElement(document.activeElement);
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(trigger).toHaveFocus();
  });
});

describe('Tabs', () => {
  it('selects with the mouse and moves with arrow keys', async () => {
    const onChange = vi.fn();
    render(<Tabs value="a" onChange={onChange} tabs={[{ id: 'a', label: 'Alpha' }, { id: 'b', label: 'Beta', count: 3 }]} />);
    expect(screen.getByRole('tab', { name: 'Alpha' })).toHaveAttribute('aria-selected', 'true');
    await userEvent.click(screen.getByRole('tab', { name: /Beta/ }));
    expect(onChange).toHaveBeenLastCalledWith('b');
    screen.getByRole('tab', { name: 'Alpha' }).focus();
    await userEvent.keyboard('{ArrowRight}');
    expect(onChange).toHaveBeenLastCalledWith('b');
  });
});

describe('Dropdown', () => {
  it('opens, runs an item, and closes on Escape', async () => {
    const run = vi.fn();
    render(
      <MemoryRouter>
        <Dropdown trigger={(props) => <button {...props}>Menu</button>} items={[{ label: 'Do thing', onClick: run }, { label: 'Other' }]} />
      </MemoryRouter>,
    );
    expect(screen.queryByRole('menu')).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Menu' }));
    expect(screen.getByRole('menu')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('menuitem', { name: 'Do thing' }));
    expect(run).toHaveBeenCalledOnce();
    expect(screen.queryByRole('menu')).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Menu' }));
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('menu')).toBeNull();
  });
});

describe('DataTable', () => {
  const columns = [{ key: 'name', header: 'Name' }, { key: 'n', header: 'Count' }];
  it('renders rows and supports click and Enter on a row', async () => {
    const onRowClick = vi.fn();
    render(<DataTable columns={columns} rows={[{ id: 1, name: 'one', n: 5 }]} onRowClick={onRowClick} />);
    await userEvent.click(screen.getByText('one'));
    expect(onRowClick).toHaveBeenCalledTimes(1);
    screen.getByRole('row', { name: /one/ }).focus();
    await userEvent.keyboard('{Enter}');
    expect(onRowClick).toHaveBeenCalledTimes(2);
  });

  it('shows the empty state when there are no rows', () => {
    render(<DataTable columns={columns} rows={[]} empty={<p>Nothing here</p>} />);
    expect(screen.getByText('Nothing here')).toBeInTheDocument();
  });
});

describe('Toast', () => {
  function Trigger() {
    const toast = useToast();
    return <button onClick={() => toast.error('Boom', 'It broke')}>fire</button>;
  }
  it('announces an error as an alert and can be dismissed', async () => {
    render(<ToastProvider><Trigger /></ToastProvider>);
    await userEvent.click(screen.getByText('fire'));
    expect(screen.getByRole('alert')).toHaveTextContent('Boom');
    await userEvent.click(screen.getByRole('button', { name: 'Dismiss notification' }));
    expect(screen.queryByRole('alert')).toBeNull();
  });
});

describe('Field', () => {
  it('links the label, hint and error to the control', () => {
    render(<Field label="Email" hint="Work address" error="Required" required>{(props) => <Input {...props} />}</Field>);
    const input = screen.getByLabelText(/Email/);
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(input.getAttribute('aria-describedby')).toContain('error');
    expect(screen.getByRole('alert')).toHaveTextContent('Required');
  });
});

describe('useAsync', () => {
  it('ignores a slow earlier response that finishes after a newer one', async () => {
    let resolveFirst;
    const fn = vi.fn()
      .mockImplementationOnce(() => new Promise((resolve) => { resolveFirst = resolve; }))
      .mockImplementationOnce(() => Promise.resolve('new'));
    const { result } = renderHook(() => useAsync(fn, []));
    await act(async () => { await result.current.reload(); });
    await waitFor(() => expect(result.current.data).toBe('new'));
    await act(async () => { resolveFirst('stale'); });
    expect(result.current.data).toBe('new');
  });

  it('reports errors and a silent reload keeps the previous data', async () => {
    const fn = vi.fn().mockResolvedValueOnce('ok').mockRejectedValueOnce(new Error('later failure'));
    const { result } = renderHook(() => useAsync(fn, []));
    await waitFor(() => expect(result.current.data).toBe('ok'));
    await act(async () => { await result.current.reload({ silent: true }); });
    expect(result.current.data).toBe('ok');
    expect(result.current.error).toBeInstanceOf(Error);
  });
});
