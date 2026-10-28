import { Logo } from './Icons.jsx';
import AccountMenu from './AccountMenu.jsx';
import { Skeleton } from './States.jsx';

function StatusItem({ tone, label, title }) {
  return (
    <span className={`status-item status-${tone}`} title={title}>
      <span className="status-dot" aria-hidden="true" />
      {label}
    </span>
  );
}

function SystemStatus({ status, statusError }) {
  if (statusError) return <StatusItem tone="danger" label="Server offline" title="GET /api/status failed" />;
  if (!status) {
    return (
      <span className="status-row">
        <Skeleton width={120} height={12} />
        <Skeleton width={96} height={12} />
      </span>
    );
  }
  const llm = status.llm || {};
  const manuals = status.manual_library?.length ?? 0;
  return (
    <span className="status-row">
      <StatusItem
        tone={llm.available ? 'ok' : 'off'}
        label={llm.available ? `Groq · ${llm.chat_model || 'connected'}` : 'LLM offline'}
        title={llm.message || ''}
      />
      <StatusItem tone={status.embeddings ? 'ok' : 'off'} label={status.embeddings ? 'Embeddings' : 'Embeddings off'} />
      <StatusItem
        tone="neutral"
        label={`${manuals} manual${manuals === 1 ? '' : 's'}`}
        title={(status.manual_library || []).map((m) => m.title).join('\n')}
      />
    </span>
  );
}

export default function Header({ status, statusError, tabs, tab, onTab, user, onAccount, onSignOut }) {
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <div className="brand">
          <Logo size={28} />
          <div>
            <div className="brand-name">RepairMind AI</div>
            <div className="brand-sub">Agentic diagnostic assistant for washing machines</div>
          </div>
        </div>
        <nav className="tabs" aria-label="Main">
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              className={`tab ${tab === t.id ? 'active' : ''}`}
              aria-current={tab === t.id ? 'page' : undefined}
              onClick={() => onTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </nav>
        <div className="topbar-right">
          <SystemStatus status={status} statusError={statusError} />
          {user && <AccountMenu user={user} onAccount={onAccount} onSignOut={onSignOut} />}
        </div>
      </div>
    </header>
  );
}
