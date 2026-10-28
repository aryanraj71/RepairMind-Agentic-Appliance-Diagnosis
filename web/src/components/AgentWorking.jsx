import { useEffect, useState } from 'react';
import Card from './Card.jsx';
import Icon from './Icons.jsx';
import { EventList } from './AgentTrace.jsx';
import { ScanVisual } from './Visuals.jsx';

const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

function useElapsed(running) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!running) return undefined;
    const started = Date.now();
    setSeconds(0);
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [running]);
  return seconds;
}

export default function AgentWorking({ session, pending, status, dim = false, onCancel }) {
  const device = session?.device;
  const manual = session?.manual;
  const searching = manual?.status === 'searching';
  const elapsed = useElapsed(searching && !dim);
  const searchModel = status?.llm?.search_model;
  const label =
    device?.label || (pending ? `${pending.brand} ${pending.device_type} (${pending.model})` : 'Washing machine');

  let headline = 'Starting the session';
  let sub = label;
  if (session) {
    if (session.stage === 'manual_decision') {
      headline = 'Your call on the manual';
    } else if (searching) {
      headline = 'Searching the web for the manual';
      sub = `Can take up to a minute${searchModel ? ` · ${searchModel}` : ''}`;
    } else {
      headline = 'Reading the complaint';
      sub = 'Symptoms, error codes, evidence';
    }
  }

  return (
    <Card className={`working ${dim ? 'working-dim' : ''}`}>
      <div className="working-head">
        <ScanVisual active={!dim} />
        <div className="working-titles">
          <h2 className="working-title">{headline}</h2>
          <p className="working-sub">{sub}</p>
        </div>
        {searching && !dim && <span className="working-elapsed tnum">{clock(elapsed)}</span>}
        {onCancel && session?.stage === 'finding_manual' && (
          <button type="button" className="btn btn-sm" onClick={onCancel}>
            <Icon name="x" size={16} />
            Cancel
          </button>
        )}
      </div>
      <EventList events={session?.events || []} live={!dim} />
    </Card>
  );
}
