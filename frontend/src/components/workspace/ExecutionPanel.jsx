import { useState } from 'react';
import { useLiveRun } from '../../hooks/useLiveRun';
import { Tabs } from '../ui/Tabs';
import { LoadingState } from '../ui/States';
import RunLog from '../runs/RunLog';
import ValidationPanel from '../runs/ValidationPanel';

/** Bottom panel: the latest run's live log and the output of every sandbox command it ran. */
export default function ExecutionPanel({ runId }) {
  if (!runId) return <p className="p-6 text-center text-secondary text-ink-3">Execution output from agent runs will appear here.</p>;
  return <Inner runId={runId} />;
}

function Inner({ runId }) {
  const { run, events, loading } = useLiveRun(runId);
  const [tab, setTab] = useState('log');
  if (loading || !run) return <LoadingState label="Loading output…" className="py-6" />;
  return (
    <div className="flex h-full min-h-0 flex-col">
      <Tabs tabs={[{ id: 'log', label: 'Log' }, { id: 'output', label: 'Command output', count: run.validations.length }]} value={tab} onChange={setTab} label="Execution output" className="shrink-0 px-2" />
      <div className="min-h-0 flex-1 overflow-auto p-3">
        {tab === 'log' ? <RunLog events={events} className="[&>div]:h-44" /> : <ValidationPanel validations={run.validations} tasks={run.tasks} />}
      </div>
    </div>
  );
}
