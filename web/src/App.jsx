import { useCallback, useEffect, useState } from 'react';
import { api, getToken, onUnauthorized, setToken } from './api.js';
import Header from './components/Header.jsx';
import DiagnoseView from './components/DiagnoseView.jsx';
import Dashboard from './components/Dashboard.jsx';
import HowItWorks from './components/HowItWorks.jsx';
import AuthScreen from './components/AuthScreen.jsx';
import AccountPage from './components/AccountPage.jsx';
import { FullPageError, FullPageLoader } from './components/States.jsx';
import { ToastProvider } from './components/Toast.jsx';

const TABS = [
  { id: 'diagnose', label: 'Diagnose' },
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'how', label: 'How it works' },
];
const PAGES = new Set(['diagnose', 'dashboard', 'how', 'account']);

function readTab() {
  try {
    const saved = localStorage.getItem('rm-tab');
    return PAGES.has(saved) ? saved : 'diagnose';
  } catch {
    return 'diagnose';
  }
}

export default function App() {
  const [tab, setTab] = useState(readTab);
  const [status, setStatus] = useState(null);
  const [statusError, setStatusError] = useState(false);
  const [auth, setAuth] = useState(() => ({ state: getToken() ? 'checking' : 'signed_out' }));

  const refreshStatus = useCallback(() => {
    api
      .status()
      .then((s) => {
        setStatus(s);
        setStatusError(false);
      })
      .catch(() => setStatusError(true));
  }, []);

  // Validates the stored token on load; also used to refresh the account stats.
  const loadMe = useCallback(async ({ quiet = false } = {}) => {
    if (!getToken()) {
      setAuth({ state: 'signed_out' });
      return;
    }
    if (!quiet) setAuth((a) => ({ ...a, state: 'checking' }));
    try {
      const me = await api.me();
      setAuth({ state: 'signed_in', user: me.user, stats: me.stats });
    } catch (err) {
      if (err.status === 401) setAuth({ state: 'signed_out' });
      else if (!quiet) setAuth({ state: 'unreachable', error: err.message });
    }
  }, []);

  useEffect(() => {
    onUnauthorized(() => setAuth({ state: 'signed_out', notice: 'Your session has ended. Please sign in again.' }));
    refreshStatus();
    loadMe();
    return () => onUnauthorized(null);
  }, [refreshStatus, loadMe]);

  useEffect(() => {
    try {
      localStorage.setItem('rm-tab', tab);
    } catch {
      /* storage unavailable - tab simply isn't remembered */
    }
  }, [tab]);

  const handleAuthed = ({ token, user }) => {
    setToken(token);
    setAuth({ state: 'signed_in', user, stats: null });
    setTab('diagnose');
    loadMe({ quiet: true });
  };

  const signOut = async () => {
    try {
      await api.logout();
    } catch {
      /* token is discarded locally either way */
    }
    setToken(null);
    setAuth({ state: 'signed_out' });
  };

  const onSessionDone = useCallback(() => {
    refreshStatus();
    loadMe({ quiet: true });
  }, [refreshStatus, loadMe]);

  let body;
  if (auth.state === 'checking') {
    body = <FullPageLoader label="Checking your session…" />;
  } else if (auth.state === 'unreachable') {
    body = <FullPageError title="Cannot reach the RepairMind server" message={auth.error} onRetry={() => loadMe()} />;
  } else if (auth.state === 'signed_out') {
    body = <AuthScreen status={status} notice={auth.notice} onAuthed={handleAuthed} />;
  } else {
    body = (
      <div className="app">
        <Header
          status={status}
          statusError={statusError}
          tabs={TABS}
          tab={tab}
          onTab={setTab}
          user={auth.user}
          onAccount={() => setTab('account')}
          onSignOut={signOut}
        />
        <main className="main">
          {/* Diagnose stays mounted so switching tabs never loses a running session. */}
          <div hidden={tab !== 'diagnose'}>
            <DiagnoseView
              key={auth.user?.id ?? 'user'}
              status={status}
              active={tab === 'diagnose'}
              onSessionDone={onSessionDone}
            />
          </div>
          {tab === 'dashboard' && <Dashboard />}
          {tab === 'how' && <HowItWorks />}
          {tab === 'account' && (
            <AccountPage user={auth.user} stats={auth.stats} onRefresh={() => loadMe({ quiet: true })} />
          )}
        </main>
        <footer className="footer">
          RepairMind AI {status?.version ? `v${status.version}` : 'v1.0'} · A diagnostic aid, not a replacement for a
          certified technician. Probabilities come from a hand-specified likelihood model.
        </footer>
      </div>
    );
  }

  return <ToastProvider>{body}</ToastProvider>;
}
