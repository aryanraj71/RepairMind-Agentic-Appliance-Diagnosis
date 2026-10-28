import Card from './Card.jsx';
import Icon from './Icons.jsx';
import { useTip } from '../hooks.js';
import { Tooltip } from './charts.jsx';
import { num } from '../util.js';

const CONFIDENCE = 0.75;

export function BeliefBars({ beliefs, names, previous, showThreshold = true }) {
  const rows = Object.entries(beliefs || {}).sort((a, b) => b[1] - a[1]);
  if (!rows.length) return <p className="muted text-13">No belief state yet.</p>;
  return (
    <ul className={`beliefs ${showThreshold ? 'with-threshold' : ''}`}>
      {rows.map(([id, p], idx) => {
        const before = previous ? previous[id] : undefined;
        const delta = typeof before === 'number' ? p - before : 0;
        return (
          <li key={id} className={`belief ${idx === 0 ? 'is-top' : ''}`}>
            <div className="belief-row">
              <span className="belief-name">{names?.[id] || id}</span>
              <span className="belief-val tnum">
                {Math.abs(delta) > 0.0005 && (
                  <span className={`delta ${delta > 0 ? 'delta-up' : 'delta-down'}`}>
                    <Icon name={delta > 0 ? 'arrowUp' : 'arrowDown'} size={12} />
                    {Math.abs(delta).toFixed(3)}
                  </span>
                )}
                {num(p)}
              </span>
            </div>
            <div className="belief-track">
              <div className="belief-fill" style={{ width: `${Math.max(0, Math.min(1, p)) * 100}%` }} />
            </div>
          </li>
        );
      })}
    </ul>
  );
}

function EntropySparkline({ history, max }) {
  const tip = useTip();
  const W = 280;
  const H = 52;
  const P = 6;
  const points = (history || []).map((h, i, arr) => ({
    x: arr.length === 1 ? W / 2 : P + (i * (W - 2 * P)) / (arr.length - 1),
    y: P + (1 - Math.min(1, (h.entropy || 0) / (max || 1))) * (H - 2 * P),
    h,
  }));
  if (points.length < 2) return null;
  const d = points.map((p, i) => `${i ? 'L' : 'M'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
  const last = points[points.length - 1];
  return (
    <div className="spark" ref={tip.ref}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Entropy after each evidence step">
        <line x1={P} x2={W - P} y1={H - P} y2={H - P} className="axis-line" />
        <path d={d} className="spark-line" />
        <circle cx={last.x} cy={last.y} r="4" className="spark-dot" />
        {points.map((p, i) => (
          <circle
            key={i}
            cx={p.x}
            cy={p.y}
            r="11"
            className="hit"
            onMouseMove={(e) =>
              tip.show(
                e,
                <>
                  <strong>{p.h.detail || p.h.step}</strong>
                  <span className="tnum">{num(p.h.entropy)} bits</span>
                </>,
              )
            }
            onMouseLeave={tip.hide}
          />
        ))}
      </svg>
      <Tooltip tip={tip.tip} />
    </div>
  );
}

export default function BeliefPanel({ session }) {
  const history = session.belief_history || [];
  const previous = history.length >= 2 ? history[history.length - 2].beliefs : null;
  const last = history[history.length - 1];
  const count = Object.keys(session.beliefs || {}).length || 6;
  const H = typeof session.entropy === 'number' ? session.entropy : last?.entropy;
  const Hmax = session.max_entropy || Math.log2(count);
  const H0 = typeof session.entropy_initial === 'number' ? session.entropy_initial : history[0]?.entropy;

  return (
    <Card title="Belief state" subtitle={last ? `After ${last.detail || last.step}` : 'Probability of each fault hypothesis'}>
      <BeliefBars beliefs={session.beliefs} names={session.fault_names} previous={previous} />
      <p className="threshold-key">
        <span className="threshold-mark" aria-hidden="true" />
        {CONFIDENCE} confidence threshold
      </p>
      <div className="entropy">
        <div className="entropy-head">
          <span>Remaining uncertainty</span>
          <span className="tnum">
            <strong>{num(H)}</strong> <span className="muted">/ {num(Hmax)} bits</span>
          </span>
        </div>
        <div className="meter" aria-hidden="true">
          <div className="meter-fill" style={{ width: `${Math.min(1, (H || 0) / (Hmax || 1)) * 100}%` }} />
        </div>
        <EntropySparkline history={history} max={Hmax} />
        {typeof H0 === 'number' && typeof H === 'number' && (
          <p className="muted text-13 tnum">
            Started at {num(H0)} bits · {num(H0 - H)} bits removed so far
          </p>
        )}
      </div>
    </Card>
  );
}
