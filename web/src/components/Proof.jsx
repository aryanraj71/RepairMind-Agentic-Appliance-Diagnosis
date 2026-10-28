import { useEffect, useState } from 'react';
import { api } from '../api.js';
import Icon from './Icons.jsx';
import { GroupedBars, HBarChart, Legend } from './charts.jsx';
import { EmptyState, Skeleton } from './States.jsx';
import { humanize, num, pct } from '../util.js';

const pct0 = (v) => pct(v, 0);
const pct1 = (v) => pct(v, 1);

const CATEGORIES = [
  ['paraphrase', 'Paraphrase'],
  ['typos', 'Typos'],
  ['hinglish', 'Hinglish'],
  ['negation', 'Negation'],
];

const KEYWORDS = { name: 'Keywords', color: 'var(--bar-neutral)' };
const KEYWORDS_LLM = { name: 'Keywords + LLM', color: 'var(--accent)' };

function useEvaluation() {
  const [state, setState] = useState({ loading: true, data: null });
  useEffect(() => {
    let alive = true;
    api
      .evaluation()
      .then((data) => alive && setState({ loading: false, data }))
      .catch(() => alive && setState({ loading: false, data: null }));
    return () => {
      alive = false;
    };
  }, []);
  return state;
}

function Stat({ value, label, source, loading }) {
  return (
    <div className="lp-stat">
      <p className="lp-stat-value">{loading ? <Skeleton width="55%" height={36} /> : value ?? '—'}</p>
      <p className="lp-stat-label">{label}</p>
      <p className="tech">{source}</p>
    </div>
  );
}

function ChartCard({ title, badge, caption, tech, children }) {
  return (
    <div className="lp-card lp-chart">
      <div className="lp-chart-head">
        <h3 className="lp-card-title">{title}</h3>
        {badge}
      </div>
      <div className="lp-chart-body">{children}</div>
      <p className="lp-caption">{caption}</p>
      <p className="tech">{tech}</p>
    </div>
  );
}

const fmtQuestions = (n) => (typeof n === 'number' && n !== Math.round(n) ? n.toFixed(2) : String(n ?? '—'));

function FullResults({ sim, sc }) {
  const simRows = sim?.conditions || [];
  const scRows = sc?.conditions || [];
  const cats = sc?.by_category || [];
  if (!simRows.length && !scRows.length) return null;
  return (
    <details className="lp-details">
      <summary>
        <Icon name="chevronRight" size={16} className="lp-details-chevron" />
        Full results
      </summary>
      <div className="lp-details-body">
        {simRows.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <caption className="tech">Simulated · {sim.n_cases} cases · seed {sim.seed}</caption>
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
                {simRows.map((c) => (
                  <tr key={c.condition}>
                    <td>{c.condition}</td>
                    <td className="num">{fmtQuestions(c.n_questions)}</td>
                    <td className="num">{pct1(c.accuracy)}</td>
                    <td className="num">{num(c.mean_entropy)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {scRows.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <caption className="tech">Scenarios · {sc.n_cases} author-written complaints</caption>
              <thead>
                <tr>
                  <th scope="col">Extractor</th>
                  <th scope="col" className="num">
                    Accuracy
                  </th>
                  <th scope="col" className="num">
                    From words alone
                  </th>
                  <th scope="col" className="num">
                    Symptom recall
                  </th>
                  <th scope="col" className="num">
                    Symptom precision
                  </th>
                  <th scope="col" className="num">
                    Confident
                  </th>
                  <th scope="col" className="num">
                    Avg questions
                  </th>
                </tr>
              </thead>
              <tbody>
                {scRows.map((c) => (
                  <tr key={c.condition}>
                    <td>{c.condition}</td>
                    <td className="num">{pct1(c.accuracy)}</td>
                    <td className="num">{pct1(c.one_shot_accuracy)}</td>
                    <td className="num">{pct1(c.symptom_recall)}</td>
                    <td className="num">{pct1(c.symptom_precision)}</td>
                    <td className="num">{pct1(c.confident_rate)}</td>
                    <td className="num">{num(c.avg_questions, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {cats.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <caption className="tech">Scenarios by category · keywords vs keywords + LLM</caption>
              <thead>
                <tr>
                  <th scope="col">Category</th>
                  <th scope="col" className="num">
                    Cases
                  </th>
                  <th scope="col" className="num">
                    Recall · keywords
                  </th>
                  <th scope="col" className="num">
                    Recall · + LLM
                  </th>
                  <th scope="col" className="num">
                    Words alone · keywords
                  </th>
                  <th scope="col" className="num">
                    Words alone · + LLM
                  </th>
                  <th scope="col" className="num">
                    Accuracy · keywords
                  </th>
                  <th scope="col" className="num">
                    Accuracy · + LLM
                  </th>
                </tr>
              </thead>
              <tbody>
                {cats.map((r) => (
                  <tr key={r.category}>
                    <td>{humanize(r.category)}</td>
                    <td className="num">{r.n ?? '—'}</td>
                    <td className="num">{pct0(r.rules_recall)}</td>
                    <td className="num">{pct0(r.llm_recall)}</td>
                    <td className="num">{pct0(r.rules_one_shot)}</td>
                    <td className="num">{pct0(r.llm_one_shot)}</td>
                    <td className="num">{pct0(r.rules)}</td>
                    <td className="num">{pct0(r.llm)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </details>
  );
}

export default function Proof() {
  const { loading, data } = useEvaluation();
  const sim = data?.simulated || null;
  const sc = data?.scenarios || null;

  const conds = sim?.conditions || [];
  const find = (strategy, n) => conds.find((c) => c.strategy === strategy && (n == null || c.n_questions === n));
  const oneShot = find('one_shot');
  const random3 = find('random', 3);
  const loop = find('loop');
  const llm = (sc?.conditions || []).find((c) => c.extractor === 'llm');
  const byCat = Object.fromEntries((sc?.by_category || []).map((r) => [r.category, r]));

  const questionRows = [
    oneShot && { key: 'one', label: 'One-shot (no questions)', value: oneShot.accuracy, color: 'var(--bar-neutral)' },
    random3 && { key: 'rand', label: 'Random questions ×3', value: random3.accuracy, color: 'var(--bar-neutral)' },
    loop && {
      key: 'loop',
      label: `RepairMind (avg ${num(loop.n_questions, 2)} questions)`,
      value: loop.accuracy,
      color: 'var(--accent)',
    },
  ].filter(Boolean);

  const languageGroups = CATEGORIES.filter(([key]) => byCat[key]).map(([key, label]) => ({
    label,
    values: [byCat[key].rules_recall ?? null, byCat[key].llm_recall ?? null],
  }));

  const unavailable = <EmptyState icon="chart" title="Results not available yet" />;

  return (
    <>
      <div className="lp-stats">
        <Stat
          loading={loading}
          value={sim ? num(sim.mean_questions_until_stop, 2) : null}
          label="questions on average"
          source="simulated loop"
        />
        <Stat
          loading={loading}
          value={sim ? pct1(sim.accuracy_when_confident) : null}
          label="right when it says it's sure"
          source="simulated · confident cases"
        />
        <Stat
          loading={loading}
          value={llm ? pct0(llm.symptom_recall) : null}
          label="of symptoms caught in everyday language"
          source="written complaints · LLM"
        />
        <Stat
          loading={loading}
          value={llm ? pct0(llm.one_shot_accuracy) : null}
          label="diagnosed from the words alone"
          source="written complaints · no questions"
        />
      </div>

      <div className="lp-charts">
        <ChartCard
          title="Smarter questions beat more questions"
          badge={
            <span className="badge badge-caution">
              <Icon name="alert" size={14} />
              Simulated
            </span>
          }
          caption="Fewer, better questions are more accurate."
          tech={`${sim?.n_cases ?? 1000} simulated cases · ${pct0(sim?.answer_noise ?? 0.1)} wrong answers`}
        >
          {loading ? (
            <Skeleton height={120} />
          ) : questionRows.length ? (
            <HBarChart rows={questionRows} max={1} format={pct1} tickFormat={pct0} labelWidth={220} ariaLabel="Top-1 accuracy by questioning strategy" />
          ) : (
            unavailable
          )}
        </ChartCard>

        <ChartCard
          title="Understands how people really talk"
          caption="Keywords miss rephrasings, typos and Hinglish. The LLM doesn’t."
          tech={`${sc?.n_cases ?? 40} written complaints · rules vs Groq LLM · symptom recall`}
        >
          {loading ? (
            <Skeleton height={120} />
          ) : languageGroups.length ? (
            <>
              <Legend items={[KEYWORDS, KEYWORDS_LLM].map((s) => ({ label: s.name, color: s.color }))} />
              <GroupedBars
                groups={languageGroups}
                series={[KEYWORDS, KEYWORDS_LLM]}
                max={1}
                format={pct0}
                tickFormat={pct0}
                labelWidth={110}
                ariaLabel="Symptom recall by complaint style"
              />
            </>
          ) : (
            unavailable
          )}
        </ChartCard>
      </div>

      <p className="lp-honesty">
        <Icon name="info" size={14} />
        Tested on simulated and author-written cases — a real-world trial is next.
      </p>
      <FullResults sim={sim} sc={sc} />
    </>
  );
}
