import { useCallback, useEffect, useState } from 'react';
import { api, downloadReportPdf } from '../api.js';
import Card from './Card.jsx';
import Icon from './Icons.jsx';
import { EmptyState, ErrorState, Skeleton } from './States.jsx';
import { useToast } from './Toast.jsx';
import { formatTime, humanize, num, pct, truncate } from '../util.js';

function Kpi({ label, value, unit }) {
  return (
    <div className="kpi">
      <p className="kpi-label">{label}</p>
      <p className="kpi-value">
        {value}
        {unit && <span className="kpi-unit">{unit}</span>}
      </p>
    </div>
  );
}

function SessionsTable({ sessions }) {
  const notify = useToast();
  const [downloading, setDownloading] = useState(null);
  if (!sessions.length) {
    return (
      <EmptyState icon="clock" title="No diagnoses yet">
        Run one from the Diagnose tab.
      </EmptyState>
    );
  }
  const download = async (id) => {
    setDownloading(id);
    try {
      await downloadReportPdf(id);
    } catch (err) {
      if (err.status !== 401) notify(err.message);
    } finally {
      setDownloading(null);
    }
  };
  return (
    <div className="table-wrap">
      <table className="table sessions-table">
        <thead>
          <tr>
            <th scope="col">Time</th>
            <th scope="col">Device</th>
            <th scope="col">Complaint</th>
            <th scope="col">Leading fault</th>
            <th scope="col" className="num">
              p
            </th>
            <th scope="col">Verdict</th>
            <th scope="col" className="num">
              Questions
            </th>
            <th scope="col">Manual</th>
            <th scope="col">
              <span className="sr-only">Download</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {sessions.map((s) => (
            <tr key={s.session_id}>
              <td className="nowrap tnum">{formatTime(s.timestamp)}</td>
              <td>{s.device_label || '—'}</td>
              <td className="muted" title={s.description}>
                {truncate(s.description, 56)}
              </td>
              <td>{s.top_fault || '—'}</td>
              <td className="num">{s.top_probability == null ? '—' : num(s.top_probability)}</td>
              <td>
                {s.confident ? (
                  <span className="badge badge-ok">
                    <Icon name="check" size={14} />
                    Confident
                  </span>
                ) : (
                  <span className="badge badge-caution">
                    <Icon name="alert" size={14} />
                    Insufficient
                  </span>
                )}
              </td>
              <td className="num">{s.questions ?? '—'}</td>
              <td className="muted">{humanize(s.manual_status || 'none')}</td>
              <td className="num">
                <button
                  type="button"
                  className="icon-btn"
                  onClick={() => download(s.session_id)}
                  disabled={downloading === s.session_id}
                  aria-label={`Download the report for session ${s.session_id} as PDF`}
                  title="Download PDF report"
                >
                  <Icon name="download" size={16} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function HistorySkeleton() {
  return (
    <>
      <div className="kpis">
        {[0, 1, 2, 3].map((i) => (
          <div className="kpi" key={i}>
            <Skeleton width="55%" height={12} />
            <Skeleton width="35%" height={28} className="mt-2" />
          </div>
        ))}
      </div>
      <Card title="Recent diagnoses">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} height={16} className="mb-3" />
        ))}
      </Card>
    </>
  );
}

export default function History() {
  const [state, setState] = useState({ loading: true, error: null, history: null });

  const load = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      setState({ loading: false, error: null, history: await api.history() });
    } catch (err) {
      if (err.status === 401) return;
      setState({ loading: false, error: err.message || 'Could not load history.', history: null });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const summary = state.history?.summary || {};
  const sessions = state.history?.sessions || [];

  return (
    <div className="page">
      <div className="page-head page-head-row">
        <h1 className="page-title">History</h1>
        <button type="button" className="btn btn-sm" onClick={load} disabled={state.loading}>
          <Icon name="refresh" size={16} />
          Refresh
        </button>
      </div>

      {state.loading && !state.history ? (
        <HistorySkeleton />
      ) : state.error ? (
        <Card>
          <ErrorState title="Could not load your history" message={state.error} onRetry={load} />
        </Card>
      ) : (
        <>
          <div className="kpis">
            <Kpi label="Diagnostic sessions" value={summary.count ?? sessions.length} />
            <Kpi label="Confident diagnosis rate" value={pct(summary.confident_rate, 0)} />
            <Kpi label="Average questions asked" value={num(summary.avg_questions, 2)} />
            <Kpi label="Average uncertainty removed" value={num(summary.avg_entropy_reduced, 2)} unit="bits" />
          </div>
          <Card title="Recent diagnoses">
            <SessionsTable sessions={sessions} />
          </Card>
        </>
      )}
    </div>
  );
}
