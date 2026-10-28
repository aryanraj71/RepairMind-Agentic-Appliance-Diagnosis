import Icon from './Icons.jsx';

const LEVEL_ICON = { ok: 'check', warn: 'alert', info: 'chevronRight' };

export function EventList({ events, live = false }) {
  if (!events?.length) return <p className="muted text-13">Waiting for the agent to report its first step…</p>;
  return (
    <ol className={`events ${live ? 'events-live' : ''}`}>
      {events.map((e, i) => (
        <li key={i} className={`event event-${e.level || 'info'}`}>
          <span className="event-time tnum">{e.time || ''}</span>
          <span className="stage-tag">{e.stage || '—'}</span>
          <span className="event-icon">
            <Icon name={LEVEL_ICON[e.level] || 'chevronRight'} size={14} />
          </span>
          <span className="event-msg">{e.message}</span>
        </li>
      ))}
    </ol>
  );
}

export default function AgentTrace({ events, defaultOpen = false }) {
  return (
    <details className="card trace" open={defaultOpen}>
      <summary>
        <span className="trace-title">
          <Icon name="activity" size={16} />
          Agent trace
        </span>
        <span className="muted text-13">
          {events?.length || 0} step{events?.length === 1 ? '' : 's'} · OBSERVE → HYPOTHESIZE → RETRIEVE → ASK → VERIFY →
          UPDATE → DIAGNOSE
        </span>
        <Icon name="chevronDown" size={16} className="trace-chevron" />
      </summary>
      <div className="trace-body">
        <EventList events={events} />
      </div>
    </details>
  );
}
