// Hand-built HTML charts following the dataviz mark specs: bars <= 24px thick with a
// 4px rounded data-end and a square baseline, hairline grid, value at the bar tip,
// a legend whenever there are two or more series, and a hover tooltip on every mark.
import { useTip } from '../hooks.js';

export function Tooltip({ tip }) {
  if (!tip) return null;
  return (
    <div className={`tip ${tip.flip ? 'tip-flip' : ''}`} style={{ left: tip.x, top: tip.y }} role="tooltip">
      {tip.content}
    </div>
  );
}

export function Legend({ items }) {
  return (
    <div className="legend chart-legend">
      {items.map((it) => (
        <span key={it.label}>
          <span className="swatch" style={{ background: it.color }} aria-hidden="true" />
          {it.label}
        </span>
      ))}
    </div>
  );
}

const DEFAULT_TICKS = [0, 0.25, 0.5, 0.75, 1];

function Axis({ ticks, max, tickFormat }) {
  return (
    <div className="hbar-axis" aria-hidden="true">
      <span />
      <div className="hbar-ticks">
        {ticks.map((t) => (
          <span key={t} style={{ left: `${(t / max) * 100}%` }}>
            {tickFormat(t)}
          </span>
        ))}
      </div>
    </div>
  );
}

function Grid({ ticks, max }) {
  return ticks.map((t, i) => (
    <span key={t} className={`hbar-grid ${i === 0 ? 'hbar-base' : ''}`} style={{ left: `${(t / max) * 100}%` }} />
  ));
}

// rows: [{ key, label, value, color, tooltip }]
export function HBarChart({ rows, max = 1, format = (v) => v, ticks = DEFAULT_TICKS, tickFormat = format, ariaLabel }) {
  const tip = useTip();
  return (
    <div className="hbar" ref={tip.ref} role="img" aria-label={ariaLabel}>
      {rows.map((r) => {
        const frac = Math.max(0, Math.min(1, (r.value || 0) / max));
        return (
          <div
            key={r.key || r.label}
            className="hbar-row"
            onMouseMove={(e) => tip.show(e, r.tooltip || <strong>{`${r.label}: ${format(r.value)}`}</strong>)}
            onMouseLeave={tip.hide}
          >
            <span className="hbar-label">{r.label}</span>
            <div className="hbar-track">
              <Grid ticks={ticks} max={max} />
              <span className="hbar-bar" style={{ width: `${frac * 100}%`, background: r.color || 'var(--accent)' }} />
              <span className="hbar-value tnum" style={{ left: `${frac * 100}%` }}>
                {format(r.value)}
              </span>
            </div>
          </div>
        );
      })}
      <Axis ticks={ticks} max={max} tickFormat={tickFormat} />
      <Tooltip tip={tip.tip} />
    </div>
  );
}

// groups: [{ label, values: [number|null per series] }], series: [{ name, color }]
export function GroupedBars({ groups, series, max = 1, format = (v) => v, ticks = DEFAULT_TICKS, tickFormat = format, ariaLabel }) {
  const tip = useTip();
  return (
    <div className="hbar" ref={tip.ref} role="img" aria-label={ariaLabel}>
      {groups.map((g) => (
        <div
          key={g.label}
          className="hbar-row hbar-row-group"
          onMouseMove={(e) =>
            tip.show(
              e,
              <>
                <strong>{g.label}</strong>
                {series.map((s, i) => (
                  <span key={s.name} className="tip-line">
                    <span className="swatch" style={{ background: s.color }} />
                    {s.name}: <span className="tnum">{g.values[i] == null ? '—' : format(g.values[i])}</span>
                  </span>
                ))}
              </>,
            )
          }
          onMouseLeave={tip.hide}
        >
          <span className="hbar-label">{g.label}</span>
          <div className="hbar-track hbar-track-group">
            <Grid ticks={ticks} max={max} />
            {series.map((s, i) => {
              const v = g.values[i];
              const frac = Math.max(0, Math.min(1, (v || 0) / max));
              return (
                <span key={s.name} className="gbar-line">
                  <span className="hbar-bar gbar" style={{ width: `${frac * 100}%`, background: s.color }} />
                  <span className="hbar-value tnum" style={{ left: `${frac * 100}%` }}>
                    {v == null ? '—' : format(v)}
                  </span>
                </span>
              );
            })}
          </div>
        </div>
      ))}
      <Axis ticks={ticks} max={max} tickFormat={tickFormat} />
      <Tooltip tip={tip.tip} />
    </div>
  );
}

// segments: [{ label, value, color }]
export function StackedBar({ segments, format = (v) => v, ariaLabel }) {
  const tip = useTip();
  const total = segments.reduce((s, x) => s + (x.value || 0), 0) || 1;
  return (
    <div className="stacked" ref={tip.ref}>
      <div className="stack" role="img" aria-label={ariaLabel}>
        {segments
          .filter((s) => s.value > 0)
          .map((s) => (
            <span
              key={s.label}
              className="stack-seg"
              style={{ flexGrow: s.value, background: s.color }}
              onMouseMove={(e) =>
                tip.show(
                  e,
                  <>
                    <strong>{s.label}</strong>
                    <span className="tnum">
                      {format(s.value)} · {((s.value / total) * 100).toFixed(1)}%
                    </span>
                  </>,
                )
              }
              onMouseLeave={tip.hide}
            />
          ))}
      </div>
      <div className="legend chart-legend">
        {segments.map((s) => (
          <span key={s.label}>
            <span className="swatch" style={{ background: s.color }} aria-hidden="true" />
            {s.label}
            <span className="tnum muted">
              {format(s.value)} ({((s.value / total) * 100).toFixed(1)}%)
            </span>
          </span>
        ))}
      </div>
      <Tooltip tip={tip.tip} />
    </div>
  );
}
