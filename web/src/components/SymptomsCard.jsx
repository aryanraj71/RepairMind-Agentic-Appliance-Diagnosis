import Card from './Card.jsx';
import { ANSWER_LABEL, normaliseAnswer } from '../util.js';

const SOURCE = {
  rule: { label: 'keyword rule', cls: 'src-rule' },
  llm: { label: 'language model', cls: 'src-llm' },
  error_code: { label: 'error code', cls: 'src-code' },
};

export function AnswerBadge({ answer }) {
  const a = normaliseAnswer(answer);
  return <span className={`answer-badge ans-${a}`}>{ANSWER_LABEL[a]}</span>;
}

export default function SymptomsCard({ session }) {
  const symptoms = session.symptoms || [];
  const codes = session.error_codes || [];
  const answers = session.qa_history || [];

  return (
    <Card title="Evidence collected" subtitle="What the complaint said, what the manual says about error codes, and your answers.">
      <h4 className="mini-h">Symptoms</h4>
      {symptoms.length === 0 ? (
        <p className="muted text-13">
          No symptoms recognised in the complaint, so the beliefs start from the prior and the questions do the work.
        </p>
      ) : (
        <>
          <ul className="chips">
            {symptoms.map((s, i) => {
              const src = SOURCE[s.source] || SOURCE.rule;
              return (
                <li key={`${s.tag}-${i}`} className="chip" title={s.note || undefined}>
                  <span className={`chip-dot ${src.cls}`} aria-hidden="true" />
                  <span className="chip-body">
                    <span className="chip-name">{s.name || s.tag}</span>
                    <span className="chip-sub">
                      {s.phrase ? `“${s.phrase}” · ` : ''}
                      {src.label}
                      {typeof s.confidence === 'number' && s.confidence < 1 ? ` · ${Math.round(s.confidence * 100)}%` : ''}
                    </span>
                  </span>
                </li>
              );
            })}
          </ul>
          <div className="legend">
            {Object.values(SOURCE).map((src) => (
              <span key={src.cls}>
                <span className={`chip-dot ${src.cls}`} aria-hidden="true" />
                {src.label}
              </span>
            ))}
          </div>
        </>
      )}

      {codes.length > 0 && (
        <>
          <h4 className="mini-h">Error codes</h4>
          <ul className="codes">
            {codes.map((c, i) => (
              <li key={`${c.code}-${i}`}>
                <span className="code mono">{c.code}</span>
                {c.found ? (
                  <span>
                    {c.meaning}
                    {c.page != null && <span className="cite">p. {c.page}</span>}
                    {c.tags?.length > 0 && <span className="muted text-13"> — used as evidence for {c.tags.join(', ')}</span>}
                  </span>
                ) : (
                  <span className="muted">Not found in the manual, so it is not used as evidence.</span>
                )}
              </li>
            ))}
          </ul>
        </>
      )}

      {answers.length > 0 && (
        <>
          <h4 className="mini-h">Your answers</h4>
          <ol className="answers">
            {answers.map((a) => (
              <li key={`${a.round}-${a.id}`}>
                <AnswerBadge answer={a.answer} />
                <span>{a.text}</span>
              </li>
            ))}
          </ol>
        </>
      )}
    </Card>
  );
}
