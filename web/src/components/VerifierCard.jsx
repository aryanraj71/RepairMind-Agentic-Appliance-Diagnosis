import Card from './Card.jsx';
import Icon from './Icons.jsx';
import { num } from '../util.js';

const DEFAULTS = { confidence: 0.75, margin: 0.3, min_useful_gain: 0.05, question_budget: 4 };

function Rule({ label, value, frac, mark, state }) {
  const icon = state === 'pass' ? 'check' : state === 'fail' ? 'x' : 'chevronRight';
  return (
    <div className={`vrule vrule-${state}`}>
      <span className="vrule-icon">
        <Icon name={icon} size={14} />
      </span>
      <span className="vrule-label">{label}</span>
      <span className="vrule-value tnum">{value}</span>
      <span className="vmeter" aria-hidden="true">
        <span className="vmeter-fill" style={{ width: `${Math.max(0, Math.min(1, frac || 0)) * 100}%` }} />
        {mark != null && <span className="vmeter-mark" style={{ left: `${Math.min(1, mark) * 100}%` }} />}
      </span>
    </div>
  );
}

export default function VerifierCard({ verification, faultNames }) {
  const v = verification;
  if (!v) return null;
  const t = { ...DEFAULTS, ...(v.thresholds || {}) };
  const name = (id) => faultNames?.[id] || id || '—';

  let tone = 'info';
  let head = 'Continue — more evidence needed';
  let icon = 'chevronRight';
  if (v.should_stop && v.confident) {
    tone = 'ok';
    head = 'Stop — sufficient evidence';
    icon = 'check';
  } else if (v.should_stop) {
    tone = 'caution';
    head = 'Stop — evidence incomplete';
    icon = 'alert';
  }

  return (
    <Card title="Verifier" subtitle="Decides when the evidence justifies a diagnosis.">
      <div className={`verdict-line tone-${tone}`}>
        <Icon name={icon} size={16} />
        {head}
      </div>
      <Rule
        label={`Top hypothesis ≥ ${t.confidence}`}
        value={num(v.top_probability)}
        frac={v.top_probability}
        mark={t.confidence}
        state={v.top_probability >= t.confidence ? 'pass' : 'fail'}
      />
      <Rule
        label={`Margin over runner-up ≥ ${t.margin}`}
        value={num(v.margin)}
        frac={v.margin}
        mark={t.margin}
        state={v.margin >= t.margin ? 'pass' : 'fail'}
      />
      <Rule
        label={`Best remaining question > ${t.min_useful_gain} bits`}
        value={`${num(v.best_remaining_gain)} bits`}
        frac={Math.min(1, v.best_remaining_gain || 0)}
        mark={t.min_useful_gain}
        state="neutral"
      />
      <Rule
        label="Questions asked"
        value={`${v.questions_asked ?? 0} / ${t.question_budget}`}
        frac={(v.questions_asked || 0) / (t.question_budget || 1)}
        state="neutral"
      />
      <p className="card-foot">
        Leading <strong>{name(v.top_fault)}</strong> <span className="tnum">{num(v.top_probability)}</span> · runner-up{' '}
        {name(v.runner_up_fault)} <span className="tnum">{num(v.runner_up_probability)}</span>
      </p>
    </Card>
  );
}
