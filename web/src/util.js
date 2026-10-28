export const STAGES = ['OBSERVE', 'HYPOTHESIZE', 'RETRIEVE', 'ASK', 'VERIFY', 'UPDATE', 'DIAGNOSE'];

const isNum = (x) => typeof x === 'number' && !Number.isNaN(x);

export const num = (x, digits = 3) => (isNum(x) ? x.toFixed(digits) : '—');

export const pct = (x, digits = 1) => (isNum(x) ? `${(x * 100).toFixed(digits)}%` : '—');

export const humanize = (s) => (s ? String(s).replace(/_/g, ' ') : '—');

export const truncate = (s, n) => {
  if (!s) return '';
  return s.length > n ? `${s.slice(0, n - 1).trimEnd()}…` : s;
};

export function formatTime(ts) {
  if (!ts) return '—';
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return String(ts);
  return d.toLocaleString(undefined, { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}

// Answers are "yes" | "no" | "unsure" from the web API; CLI sessions saved booleans.
export function normaliseAnswer(answer) {
  if (answer === true) return 'yes';
  if (answer === false) return 'no';
  const a = String(answer || '').toLowerCase();
  return a === 'yes' || a === 'no' ? a : 'unsure';
}

export const ANSWER_LABEL = { yes: 'YES', no: 'NO', unsure: 'NOT SURE' };

// Categorical slots in fixed order (never cycled) - values live in styles.css.
export const SERIES = ['var(--s1)', 'var(--s2)', 'var(--s3)', 'var(--s4)', 'var(--s5)', 'var(--s6)', 'var(--s7)', 'var(--s8)'];
