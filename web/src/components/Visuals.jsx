// Animated product visuals: CSS keyframes + inline SVG only. Every loop is
// disabled under prefers-reduced-motion (CSS) or frozen on its final frame (JS).
import { useEffect, useRef, useState } from 'react';
import Icon from './Icons.jsx';
import { usePrefersReducedMotion } from '../hooks.js';

// The engine diagnoses washing machines today; the rest are shown as "Soon" only.
export const APPLIANCES = [
  { id: 'washing machine', icon: 'washer', name: 'Washing machine', supported: true },
  { id: 'refrigerator', icon: 'fridge', name: 'Refrigerator' },
  { id: 'air conditioner', icon: 'ac', name: 'Air conditioner' },
  { id: 'dishwasher', icon: 'dishwasher', name: 'Dishwasher' },
  { id: 'microwave', icon: 'microwave', name: 'Microwave' },
];

const TICKS = Array.from({ length: 48 }, (_, i) => i);

export function ApplianceRing() {
  return (
    <div className="ring" aria-hidden="true">
      <svg className="ring-face" viewBox="0 0 240 240">
        <circle cx="120" cy="120" r="100" className="ring-base" />
        {TICKS.map((i) => {
          const a = (i / TICKS.length) * Math.PI * 2;
          const r1 = i % 4 === 0 ? 106 : 108;
          return (
            <line
              key={i}
              x1={120 + Math.cos(a) * r1}
              y1={120 + Math.sin(a) * r1}
              x2={120 + Math.cos(a) * 112}
              y2={120 + Math.sin(a) * 112}
              className="ring-tick"
            />
          );
        })}
      </svg>
      <div className="ring-arc">
        <svg viewBox="0 0 240 240">
          <circle cx="120" cy="120" r="100" className="ring-arc-path" />
        </svg>
      </div>
      <span className="ring-pulse" />
      <div className="ring-items">
        {APPLIANCES.map((a, i) => (
          <div key={a.id} className="ring-item" style={{ '--i': i }}>
            <Icon name={a.icon} size={68} />
            <span className="ring-label">
              {a.name}
              {!a.supported && <span className="soon">Soon</span>}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

// Eases a number towards `value`; jumps straight there when motion is reduced.
function useTweened(value, enabled, ms = 650) {
  const [shown, setShown] = useState(value);
  const current = useRef(value);
  useEffect(() => {
    if (!enabled) {
      current.current = value;
      setShown(value);
      return undefined;
    }
    const from = current.current;
    const start = performance.now();
    let raf;
    const tick = (now) => {
      const k = Math.min(1, (now - start) / ms);
      const v = from + (value - from) * (1 - (1 - k) ** 3);
      current.current = v;
      setShown(v);
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value, enabled, ms]);
  return shown;
}

function TweenNumber({ value, enabled }) {
  return <>{Math.round(useTweened(value, enabled))}</>;
}

const PHASES = [
  { label: 'Listening', icon: 'mic', bars: [36, 33, 31] },
  { label: 'Reading manual', icon: 'book', bars: [52, 29, 19] },
  { label: '1 question', icon: 'help', bars: [74, 17, 9] },
  { label: 'Diagnosed', icon: 'check', bars: [91, 6, 3], done: true },
];
const HYPOTHESES = ['Drain pump', 'Foreign object', 'Motor brushes'];
const PHASE_MS = 2000;

export function LiveDiagnosisCard() {
  const reduced = usePrefersReducedMotion();
  const [phase, setPhase] = useState(() => (reduced ? PHASES.length - 1 : 0));

  useEffect(() => {
    if (reduced) {
      setPhase(PHASES.length - 1);
      return undefined;
    }
    const timer = setInterval(() => setPhase((p) => (p + 1) % PHASES.length), PHASE_MS);
    return () => clearInterval(timer);
  }, [reduced]);

  const p = PHASES[phase];
  return (
    <div className="live" aria-hidden="true">
      <div className="live-head">
        <span className="live-device">
          <Icon name="washer" size={16} />
          Washing machine
        </span>
        <span key={p.label} className={`live-chip ${p.done ? 'is-done' : ''}`}>
          {p.done ? <Icon name="check" size={12} /> : <span className="live-dot" />}
          {p.label}
        </span>
      </div>
      <ul className="live-bars">
        {HYPOTHESES.map((name, i) => (
          <li key={name} className={i === 0 && p.done ? 'is-top' : ''}>
            <span className="live-name">{name}</span>
            <span className="live-pct tnum">
              <TweenNumber value={p.bars[i]} enabled={!reduced} />%
            </span>
            <span className="live-track">
              <span className="live-fill" style={{ width: `${p.bars[i]}%` }} />
            </span>
          </li>
        ))}
      </ul>
      <div className="live-steps">
        {PHASES.map((step, i) => (
          <span key={step.label} className={`live-step ${i <= phase ? 'is-on' : ''}`} />
        ))}
      </div>
    </div>
  );
}

export function ScanVisual({ icon = 'washer', active = true }) {
  return (
    <span className={`scanvis ${active ? 'is-active' : ''}`} aria-hidden="true">
      <span className="scanvis-pulse" />
      <Icon name={icon} size={32} />
      <span className="scanvis-line" />
    </span>
  );
}

const FLOW = [
  ['book', 'Manual'],
  ['message', 'Understand'],
  ['target', 'Ask'],
  ['shield', 'Verify'],
];

export function FlowLoop() {
  return (
    <div className="flowloop" role="img" aria-label="Find the manual, understand the complaint, ask, verify">
      <span className="flowloop-track" aria-hidden="true">
        <span className="flowloop-dot" />
      </span>
      {FLOW.map(([icon, label], i) => (
        <div key={label} className="flowloop-node" style={{ '--i': i }} aria-hidden="true">
          <span className="flowloop-icon">
            <Icon name={icon} size={20} />
          </span>
          <span className="flowloop-label">{label}</span>
        </div>
      ))}
    </div>
  );
}
