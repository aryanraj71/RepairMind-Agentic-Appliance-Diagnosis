import { useCallback, useEffect, useState } from 'react';
import { api, downloadJSON } from '../api.js';
import Card from './Card.jsx';
import Icon from './Icons.jsx';
import { GroupedBars, HBarChart, Legend, StackedBar } from './charts.jsx';
import { EmptyState, ErrorState, Skeleton } from './States.jsx';
import { useToast } from './Toast.jsx';
import { SERIES, formatTime, humanize, num, pct, truncate } from '../util.js';

const isRepairMind = (c) => c.strategy === 'infogain' || c.strategy === 'loop';
const fmtQuestions = (n) => (typeof n === 'number' && n !== Math.round(n) ? n.toFixed(2) : String(n ?? '—'));
const pct0 = (v) => pct(v, 0);
const pct1 = (v) => pct(v, 1);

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

function ViewToggle({ table, onChange }) {
  return (
    <div className="segmented segmented-sm" role="group" aria-label="View">
      <button type="button" aria-pressed={!table} onClick={() => onChange(false)}>
        <Icon name="chart" size={14} />
        Chart
      </button>
      <button type="button" aria-pressed={table} onClick={() => onChange(true)}>
        <Icon name="layers" size={14} />
        Table
      </button>
    </div>
  );
}

function SimulatedEval({ sim }) {
  const [table, setTable] = useState(false);
  const conditions = sim.conditions || [];
  const rows = conditions.map((c) => ({
    key: c.condition,
    label: c.condition,
    value: c.accuracy,
    color: isRepairMind(c) ? 'var(--accent)' : 'var(--bar-neutral)',
    tooltip: (
      <>
        <strong>{c.condition}</strong>
        <span className="tnum">Top-1 accuracy {pct1(c.accuracy)}</span>
        <span className="tnum">
          {fmtQuestions(c.n_questions)} questions · mean entropy {num(c.mean_entropy)} bits
        </span>
      </>
    ),
  }));
  const reasons = Object.entries(sim.stop_reasons || {}).sort((a, b) => b[1] - a[1]);

  return (
    <Card
      title="Questioning strategies compared"
      subtitle={`Top-1 accuracy over ${sim.n_cases ?? '—'} simulated cases with ${pct0(sim.answer_noise)} answer noise.`}
      extra={
        <div className="card-extra-row">
          <span className="badge badge-caution">
            <Icon name="alert" size={14} />
            Simulated
          </span>
          <ViewToggle table={table} onChange={setTable} />
        </div>
      }
    >
      <div className="inline-alert inline-alert-caution">
        <Icon name="info" size={16} />
        <span>
          <strong>Simulated evaluation.</strong> Users are generated from the same likelihood model RepairMind reasons with, so
          this validates the questioning logic, not real-world accuracy.
        </span>
      </div>

      {table ? (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Condition</th>
                <th scope="col" className="num">
                  Questions
                </th>
                <th scope="col" className="num">
                  Top-1 accuracy
                </th>
                <th scope="col" className="num">
                  Mean entropy (bits)
                </th>
              </tr>
            </thead>
            <tbody>
              {conditions.map((c) => (
                <tr key={c.condition} className={isRepairMind(c) ? 'is-emph' : ''}>
                  <td>{c.condition}</td>
                  <td className="num">{fmtQuestions(c.n_questions)}</td>
                  <td className="num">{pct1(c.accuracy)}</td>
                  <td className="num">{num(c.mean_entropy)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <>
          <Legend
            items={[
              { label: 'RepairMind (information gain)', color: 'var(--accent)' },
              { label: 'Baselines (one-shot, random questions)', color: 'var(--bar-neutral)' },
            ]}
          />
          <HBarChart rows={rows} max={1} format={pct1} tickFormat={pct0} ariaLabel="Top-1 accuracy by questioning strategy" />
        </>
      )}

      <div className="kpis kpis-3 kpis-inline">
        <Kpi label="Questions until the verifier stops" value={num(sim.mean_questions_until_stop, 2)} />
        <Kpi label="Cases stopped with sufficient evidence" value={pct1(sim.confident_case_fraction)} />
        <Kpi label="Accuracy on those confident cases" value={pct1(sim.accuracy_when_confident)} />
      </div>

      {reasons.length > 0 && (
        <>
          <h4 className="mini-h">Why the loop stopped</h4>
          <StackedBar
            segments={reasons.map(([reason, count], i) => ({ label: humanize(reason), value: count, color: SERIES[i] }))}
            format={(v) => `${v} cases`}
            ariaLabel="Stopping reasons"
          />
        </>
      )}
    </Card>
  );
}

const SCENARIO_METRICS = [
  ['one_shot_accuracy', 'Accuracy from the complaint alone'],
  ['symptom_recall', 'Symptom recall'],
  ['symptom_precision', 'Symptom precision'],
  ['accuracy', 'Accuracy after questions'],
  ['confident_rate', 'Confident diagnoses'],
];

// Per-category columns, paired rules vs LLM.
const CATEGORY_COLUMNS = [
  ['rules_recall', 'Rules recall'],
  ['llm_recall', 'LLM recall'],
  ['rules_one_shot', 'Rules, complaint only'],
  ['llm_one_shot', 'LLM, complaint only'],
  ['rules', 'Rules, after questions'],
  ['llm', 'LLM, after questions'],
];

function ScenarioEval({ sc }) {
  const [table, setTable] = useState(false);
  if (!sc) {
    return (
      <Card title="Scenario evaluation" subtitle="End-to-end runs on written complaints, including typos and Hinglish.">
        <EmptyState icon="chart" title="Not run yet">
          Run <span className="mono">python evaluate_scenarios.py</span> on the server to populate this section.
        </EmptyState>
      </Card>
    );
  }
  const conditions = sc.conditions || [];
  const metrics = SCENARIO_METRICS.filter(([key]) => conditions.some((c) => typeof c[key] === 'number'));
  const series = conditions.slice(0, SERIES.length).map((c, i) => ({ name: c.condition, color: SERIES[i] }));
  const groups = metrics.map(([key, label]) => ({ label, values: conditions.map((c) => c[key] ?? null) }));
  const categories = sc.by_category || [];
  const catColumns = CATEGORY_COLUMNS.filter(([k]) => categories.some((row) => typeof row[k] === 'number'));

  return (
    <Card
      title="Scenario evaluation"
      subtitle={`${sc.n_cases ?? '—'} written complaints run end to end: keyword rules versus the language-model extractor.`}
      extra={<ViewToggle table={table} onChange={setTable} />}
    >
      {table ? (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Condition</th>
                {metrics.map(([key, label]) => (
                  <th key={key} scope="col" className="num">
                    {label}
                  </th>
                ))}
                <th scope="col" className="num">
                  Avg questions
                </th>
              </tr>
            </thead>
            <tbody>
              {conditions.map((c) => (
                <tr key={c.condition}>
                  <td>{c.condition}</td>
                  {metrics.map(([key]) => (
                    <td key={key} className="num">
                      {pct1(c[key])}
                    </td>
                  ))}
                  <td className="num">{num(c.avg_questions, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <>
          <Legend items={series.map((s) => ({ label: s.name, color: s.color }))} />
          <GroupedBars groups={groups} series={series} max={1} format={pct1} tickFormat={pct0} ariaLabel="Scenario evaluation by condition" />
        </>
      )}

      {categories.length > 0 && (
        <>
          <h4 className="mini-h">By category</h4>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Category</th>
                  <th scope="col" className="num">
                    Cases
                  </th>
                  {catColumns.map(([k, label]) => (
                    <th key={k} scope="col" className="num">
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {categories.map((row) => (
                  <tr key={row.category}>
                    <td>{humanize(row.category)}</td>
                    <td className="num">{row.n ?? '—'}</td>
                    {catColumns.map(([k]) => (
                      <td key={k} className="num">
                        {typeof row[k] === 'number' ? pct0(row[k]) : '—'}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {sc.note && <p className="card-foot">{sc.note}</p>}
    </Card>
  );
}

function SessionsTable({ sessions }) {
  const notify = useToast();
  const [downloading, setDownloading] = useState(null);
  if (!sessions.length) {
    return (
      <EmptyState icon="clock" title="No diagnoses yet">
        Run one from the Diagnose tab and it will appear here.
      </EmptyState>
    );
  }
  const download = async (id) => {
    setDownloading(id);
    try {
      downloadJSON(await api.historyItem(id), `repairmind_${id}.json`);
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
              <td className="num">{num(s.top_probability)}</td>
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
                  aria-label={`Download session ${s.session_id} as JSON`}
                  title="Download JSON"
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

function DashboardSkeleton() {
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

export default function Dashboard() {
  const [state, setState] = useState({ loading: true, error: null, history: null, evaluation: null });

  const load = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    const [history, evaluation] = await Promise.allSettled([api.history(), api.evaluation()]);
    if (history.status === 'rejected' && history.reason?.status === 401) return;
    setState({
      loading: false,
      error: history.status === 'rejected' ? history.reason?.message || 'Could not load history.' : null,
      history: history.status === 'fulfilled' ? history.value : null,
      evaluation: evaluation.status === 'fulfilled' ? evaluation.value : null,
      evaluationError: evaluation.status === 'rejected' ? evaluation.reason?.message : null,
    });
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const summary = state.history?.summary || {};
  const sessions = state.history?.sessions || [];

  return (
    <div className="page">
      <div className="page-head page-head-row">
        <div>
          <h1 className="page-title">Dashboard</h1>
          <p className="page-sub">Your diagnosis history and the evaluation of the questioning strategy.</p>
        </div>
        <button type="button" className="btn btn-sm" onClick={load} disabled={state.loading}>
          <Icon name="refresh" size={16} />
          Refresh
        </button>
      </div>

      {state.loading && !state.history ? (
        <DashboardSkeleton />
      ) : state.error ? (
        <Card>
          <ErrorState title="Could not load your history" message={state.error} onRetry={load} />
        </Card>
      ) : (
        <>
          <div className="kpis">
            <Kpi label="Diagnostic sessions" value={summary.count ?? sessions.length} />
            <Kpi label="Confident diagnosis rate" value={pct0(summary.confident_rate)} />
            <Kpi label="Average questions asked" value={num(summary.avg_questions, 2)} />
            <Kpi label="Average uncertainty removed" value={num(summary.avg_entropy_reduced, 2)} unit="bits" />
          </div>
          <Card title="Recent diagnoses" subtitle="Sessions saved to your account, newest first.">
            <SessionsTable sessions={sessions} />
          </Card>
        </>
      )}

      {!state.loading || state.evaluation ? (
        state.evaluationError && !state.evaluation ? (
          <Card>
            <ErrorState title="Could not load the evaluation results" message={state.evaluationError} onRetry={load} />
          </Card>
        ) : (
          <div className="dash-evals">
            {state.evaluation?.simulated ? (
              <SimulatedEval sim={state.evaluation.simulated} />
            ) : (
              <Card title="Questioning strategies compared">
                <EmptyState icon="chart" title="No simulated results">
                  Run <span className="mono">python evaluate.py</span> on the server to generate them.
                </EmptyState>
              </Card>
            )}
            <ScenarioEval sc={state.evaluation?.scenarios} />
          </div>
        )
      ) : null}
    </div>
  );
}
