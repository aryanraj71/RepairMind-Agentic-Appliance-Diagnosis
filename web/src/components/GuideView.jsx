import Card from './Card.jsx';
import Icon from './Icons.jsx';
import { Spinner } from './States.jsx';

// Guided troubleshooting from the manual, for problems outside the fault model:
// confirm which manual problem matches -> answer its checks -> "did that fix it?".

function Page({ page }) {
  return page != null ? <span className="cite">p. {page}</span> : null;
}

function YesNo({ disabled, onAnswer, yes = 'Yes', no = 'No' }) {
  return (
    <div className="q-actions">
      <button type="button" className="btn btn-answer" disabled={disabled} onClick={() => onAnswer('yes')}>
        <Icon name="check" size={20} />
        {yes}
      </button>
      <button type="button" className="btn btn-answer" disabled={disabled} onClick={() => onAnswer('no')}>
        <Icon name="x" size={20} />
        {no}
      </button>
    </div>
  );
}

function Busy({ busy, idle }) {
  return (
    <p className="q-foot">
      {busy ? (
        <span className="q-busy">
          <Spinner size="sm" />
          {busy}
        </span>
      ) : (
        idle
      )}
    </p>
  );
}

function Confirm({ guide, busy, onConfirm }) {
  const issues = guide.issues || [];
  const disabled = !!busy;
  if (issues.length === 1) {
    const only = issues[0];
    return (
      <section className="card question-card" aria-labelledby="guide-q">
        <div className="q-meta">
          <span className="eyebrow">Found in your manual</span>
          <Page page={only.page} />
        </div>
        <h2 id="guide-q" className="q-text">
          Are you facing this problem? {only.issue}
        </h2>
        <YesNo disabled={disabled} onAnswer={(a) => onConfirm(a === 'yes' ? 0 : null)} />
        <Busy busy={busy} idle="If it's a different problem, we'll point you to customer care." />
      </section>
    );
  }
  return (
    <section className="card question-card" aria-labelledby="guide-q">
      <div className="q-meta">
        <span className="eyebrow">Found in your manual</span>
      </div>
      <h2 id="guide-q" className="q-text">
        Which of these is your problem?
      </h2>
      <div className="guide-options">
        {issues.map((it, i) => (
          <button key={i} type="button" className="guide-option" disabled={disabled} onClick={() => onConfirm(i)}>
            <span>{it.issue}</span>
            <Page page={it.page} />
          </button>
        ))}
        <button type="button" className="btn btn-ghost guide-none" disabled={disabled} onClick={() => onConfirm(null)}>
          None of these
        </button>
      </div>
      <Busy busy={busy} idle="If none matches, we'll point you to customer care." />
    </section>
  );
}

function Checked({ answers }) {
  if (!answers?.length) return null;
  return (
    <ol className="guide-done">
      {answers.map((a, i) => (
        <li key={i}>
          <span className="guide-done-q">
            {a.question} <strong>{a.answer === 'yes' ? 'Yes' : 'No'}</strong>
          </span>
          {a.action && (
            <span className="guide-done-action">
              <Icon name="arrowRight" size={14} />
              {a.action}
            </span>
          )}
        </li>
      ))}
    </ol>
  );
}

export default function GuideView({ guide, busy, onConfirm, onAnswer }) {
  if (!guide) return null;
  if (guide.phase === 'confirm') return <Confirm guide={guide} busy={busy} onConfirm={onConfirm} />;

  const issue = guide.issues?.[guide.issue] || {};
  const checks = issue.checks || [];
  const solved = guide.phase === 'solved';
  const current = checks[guide.check];

  return (
    <>
      <section className="card question-card" aria-labelledby="guide-q">
        <div className="q-meta">
          <span className="eyebrow">{solved ? 'Last question' : `Check ${guide.check + 1} of ${checks.length}`}</span>
          <Page page={issue.page} />
        </div>
        <h2 id="guide-q" className="q-text">
          {solved ? 'Did that fix the problem?' : current?.question}
        </h2>
        <YesNo disabled={!!busy} onAnswer={onAnswer} />
        <Busy busy={busy} idle={solved ? "If not, we'll point you to customer care." : 'From your manual’s troubleshooting table.'} />
      </section>
      {guide.answers?.length > 0 && (
        <Card title="What to do" subtitle={issue.issue}>
          <Checked answers={guide.answers} />
        </Card>
      )}
    </>
  );
}
