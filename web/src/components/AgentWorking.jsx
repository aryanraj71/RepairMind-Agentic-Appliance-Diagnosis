import { useEffect, useState } from 'react';
import Card from './Card.jsx';
import { EventList } from './AgentTrace.jsx';
import { Spinner } from './States.jsx';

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

export default function AgentWorking({ session, pending, status, dim = false }) {
  const device = session?.device;
  const manual = session?.manual;
  const searching = manual?.status === 'searching';
  const elapsed = useElapsed(searching && !dim);
  const searchModel = status?.llm?.search_model;
  const label =
    device?.label || (pending ? `${pending.brand} ${pending.device_type} (${pending.model})` : 'Washing machine');

  let headline = 'Starting the diagnostic session…';
  let sub = 'Validating the device details.';
  if (session) {
    if (session.stage === 'manual_decision') {
      headline = 'Waiting for your decision about the manual';
      sub = 'The manual agent has finished searching.';
    } else if (searching) {
      headline = 'Searching the web for the manual — this can take up to a minute';
      sub = `Checking the local library, searching the web${searchModel ? ` with ${searchModel}` : ''}, and verifying that the PDF matches ${
        manual.requested_model || 'your model'
      }.`;
    } else {
      headline = 'Reading the complaint and preparing the first question';
      sub = 'Extracting symptoms, checking error codes and retrieving evidence.';
    }
  }

  return (
    <Card className={`working ${dim ? 'working-dim' : ''}`}>
      <div className="working-head">
        {!dim && <Spinner />}
        <div className="working-titles">
          <h2 className="working-title">{headline}</h2>
          <p className="working-sub">
            {label} · {sub}
          </p>
        </div>
        {searching && !dim && <span className="working-elapsed tnum">{clock(elapsed)} elapsed</span>}
      </div>
      <EventList events={session?.events || []} live={!dim} />
    </Card>
  );
}
