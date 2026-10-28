import { useEffect } from 'react';
import Icon from './Icons.jsx';
import { Spinner } from './States.jsx';
import { num } from '../util.js';

export default function QuestionCard({ question, budget, busy, active, onAnswer }) {
  // Y / N / U keyboard shortcuts while this tab is visible and no field has focus.
  useEffect(() => {
    if (!active || !question) return undefined;
    const onKey = (e) => {
      if (busy || e.metaKey || e.ctrlKey || e.altKey || e.repeat) return;
      const el = e.target;
      if (el?.closest?.('input, textarea, select, [contenteditable="true"], [role="dialog"]')) return;
      const key = e.key.toLowerCase();
      if (key === 'y') onAnswer('yes');
      else if (key === 'n') onAnswer('no');
      else if (key === 'u') onAnswer('unsure');
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [active, busy, question, onAnswer]);

  if (!question) return null;
  const disabled = !!busy;

  return (
    <section className="card question-card" aria-labelledby="current-question">
      <div className="q-meta">
        <span className="eyebrow">
          Question {question.round ?? '—'} of {budget}
        </span>
        <span className="q-gain">
          Expected gain <strong className="tnum">{num(question.gain)} bits</strong>
          {question.p_yes != null && <span className="tnum"> · P(yes) {num(question.p_yes, 2)}</span>}
        </span>
      </div>
      <h2 id="current-question" className="q-text">
        {question.text}
      </h2>
      <div className="q-actions">
        <button type="button" className="btn btn-answer" disabled={disabled} onClick={() => onAnswer('yes')}>
          <Icon name="check" size={20} />
          Yes
          <kbd>Y</kbd>
        </button>
        <button type="button" className="btn btn-answer" disabled={disabled} onClick={() => onAnswer('no')}>
          <Icon name="x" size={20} />
          No
          <kbd>N</kbd>
        </button>
        <button type="button" className="btn btn-ghost btn-answer-sm" disabled={disabled} onClick={() => onAnswer('unsure')}>
          <Icon name="help" size={16} />
          Not sure
          <kbd>U</kbd>
        </button>
      </div>
      <p className="q-foot">
        {busy ? (
          <span className="q-busy">
            <Spinner size="sm" />
            {busy}
          </span>
        ) : (
          '“Not sure” is a valid answer — the beliefs are left unchanged rather than guessed.'
        )}
      </p>
    </section>
  );
}
