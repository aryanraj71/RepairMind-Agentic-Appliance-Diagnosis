import { useState } from 'react';
import { downloadReportPdf } from '../api.js';
import { useToast } from './Toast.jsx';
import Card from './Card.jsx';
import CitedText from './CitedText.jsx';
import Icon from './Icons.jsx';
import { BeliefBars } from './BeliefPanel.jsx';
import { SourceList } from './EvidenceCard.jsx';
import { AnswerBadge } from './SymptomsCard.jsx';
import { humanize, num } from '../util.js';

const SEVERITY = {
  low: { cls: 'ok', icon: 'check', label: 'Low' },
  medium: { cls: 'caution', icon: 'alert', label: 'Medium' },
  high: { cls: 'danger', icon: 'alert', label: 'High' },
};

function UncertaintyCard({ u }) {
  const before = u?.before;
  const after = u?.after;
  const scale = Math.max(before || 0, after || 0, 0.001);
  return (
    <Card title="Uncertainty" subtitle="Entropy, bits">
      <div className="ubars">
        <div className="ubar">
          <span className="ubar-label">Before</span>
          <span className="ubar-track">
            <span className="ubar-fill ubar-before" style={{ width: `${((before || 0) / scale) * 100}%` }} />
          </span>
          <span className="ubar-value tnum">{num(before)}</span>
        </div>
        <div className="ubar">
          <span className="ubar-label">After</span>
          <span className="ubar-track">
            <span className="ubar-fill" style={{ width: `${((after || 0) / scale) * 100}%` }} />
          </span>
          <span className="ubar-value tnum">{num(after)}</span>
        </div>
      </div>
      <p className="big-stat tnum">
        {num(u?.reduced)} bits removed
        {typeof u?.percent === 'number' && <span className="muted"> · {u.percent.toFixed(1)}%</span>}
      </p>
    </Card>
  );
}

export default function ReportView({ session, onNew }) {
  const notify = useToast();
  const [pdfBusy, setPdfBusy] = useState(false);
  const r = session.report;
  if (!r) return null;
  const top = r.top_fault || {};
  const runner = r.runner_up || {};
  const sev = SEVERITY[top.severity] || { cls: 'neutral', icon: 'info', label: top.severity || '—' };
  const similar = session.manual?.in_use && session.manual?.status === 'similar';
  const ranked = r.ranked?.length ? Object.fromEntries(r.ranked.map((x) => [x.id, x.probability])) : session.beliefs;
  const names = r.ranked?.length ? Object.fromEntries(r.ranked.map((x) => [x.id, x.name])) : session.fault_names;
  const symptoms = session.symptoms || [];
  const answers = session.qa_history || [];
  const steps = r.manual_steps || [];
  const removed = r.removed_unsafe || [];

  return (
    <div className="report">
      <section className={`verdict ${r.confident ? 'verdict-ok' : 'verdict-caution'}`} aria-labelledby="verdict-title">
        <span className="verdict-icon">
          <Icon name={r.confident ? 'check' : 'alert'} size={20} />
        </span>
        <div className="verdict-body">
          <p className="eyebrow">{r.confident ? 'Diagnosis · sufficient evidence' : 'Insufficient evidence'}</p>
          <h2 id="verdict-title" className="verdict-title">
            {r.confident ? (
              <>
                Most likely issue: {top.name} <span className="verdict-p tnum">p = {num(top.probability)}</span>
              </>
            ) : (
              r.headline || `Cannot yet separate ${top.name} and ${runner.name}`
            )}
          </h2>
          {!r.confident && (
            <p className="verdict-text">
              {top.name} <span className="tnum">{num(top.probability)}</span> vs {runner.name}{' '}
              <span className="tnum">{num(runner.probability)}</span> · have a technician inspect before replacing parts.
            </p>
          )}
          <p className="verdict-meta">
            Stopped: {humanize(r.stop_reason)} · {r.questions_asked ?? answers.length} question
            {(r.questions_asked ?? answers.length) === 1 ? '' : 's'} asked
          </p>
        </div>
      </section>

      <div className="grid-2">
        <Card title="Assessment">
          <dl className="kv">
            <dt>Severity</dt>
            <dd>
              <span className={`badge badge-${sev.cls}`}>
                <Icon name={sev.icon} size={14} />
                {sev.label}
              </span>
            </dd>
            <dt>Repairability</dt>
            <dd>{top.repairability || '—'}</dd>
            <dt>Next step</dt>
            <dd>{top.next_step || '—'}</dd>
            {!r.confident && (
              <>
                <dt>Caution</dt>
                <dd>Do not act on the leading hypothesis alone.</dd>
              </>
            )}
          </dl>
        </Card>
        <UncertaintyCard u={r.uncertainty} />
      </div>

      {r.explanation && (
        <Card
          title="Explanation"
          extra={<span className="tag">{r.explanation_source === 'llm' ? 'AI-written from evidence' : 'Template'}</span>}
        >
          <CitedText text={r.explanation} className="prose" />
        </Card>
      )}

      {(steps.length > 0 || r.manual_steps_note || removed.length > 0) && (
        <Card title="Steps from your manual" tone={similar ? 'caution' : undefined}>
          {r.manual_steps_note && (
            <div className={`inline-alert ${similar ? 'inline-alert-caution' : 'inline-alert-info'}`}>
              <Icon name={similar ? 'similar' : 'info'} size={16} />
              <span>{r.manual_steps_note}</span>
            </div>
          )}
          {steps.length > 0 ? (
            <ol className="steps">
              {steps.map((s, i) => (
                <li key={i}>
                  <span>{s.text}</span>
                  {s.page != null && <span className="cite">p. {s.page}</span>}
                </li>
              ))}
            </ol>
          ) : (
            <p className="muted text-13">No manual step for this fault.</p>
          )}
          {removed.length > 0 && (
            <details className="removed">
              <summary>
                <Icon name="ban" size={14} />
                {removed.length} unsafe step{removed.length > 1 ? 's' : ''} removed (technician only)
              </summary>
              <ul>
                {removed.map((s, i) => (
                  <li key={i}>{typeof s === 'string' ? s : s.text}</li>
                ))}
              </ul>
            </details>
          )}
        </Card>
      )}

      <div className="grid-2">
        <Card title="Hypotheses considered">
          <BeliefBars beliefs={ranked} names={names} showThreshold={false} />
        </Card>
        <Card title="Supporting evidence">
          {symptoms.length === 0 && answers.length === 0 ? (
            <p className="muted text-13">No symptoms or answers.</p>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Type</th>
                    <th scope="col">Evidence</th>
                    <th scope="col" className="num">
                      Value
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {symptoms.map((s, i) => (
                    <tr key={`s-${i}`}>
                      <td className="muted">Symptom</td>
                      <td>
                        {s.name || s.tag}
                        {s.phrase && <span className="muted"> — “{s.phrase}”</span>}
                      </td>
                      <td className="num">
                        <span className="answer-badge ans-yes">PRESENT</span>
                      </td>
                    </tr>
                  ))}
                  {answers.map((a) => (
                    <tr key={`q-${a.round}-${a.id}`}>
                      <td className="muted">Question</td>
                      <td>{a.text}</td>
                      <td className="num">
                        <AnswerBadge answer={a.answer} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {(r.sources?.manual?.length > 0 || r.sources?.kb?.length > 0) && (
        <Card title="Sources">
          <SourceList title="Manual" items={r.sources?.manual} />
          <SourceList title="Knowledge base" items={r.sources?.kb} />
        </Card>
      )}

      {r.disclaimer && <p className="disclaimer">{r.disclaimer}</p>}

      <div className="report-actions">
        <button
          type="button"
          className="btn"
          disabled={pdfBusy}
          onClick={async () => {
            setPdfBusy(true);
            try {
              await downloadReportPdf(session.id);
            } catch (err) {
              if (err.status !== 401) notify(err.message);
            } finally {
              setPdfBusy(false);
            }
          }}
        >
          <Icon name="download" size={16} />
          {pdfBusy ? 'Preparing PDF…' : 'Download PDF report'}
        </button>
        <button type="button" className="btn btn-primary" onClick={onNew}>
          <Icon name="plus" size={16} />
          New diagnosis
        </button>
        {r.saved_to && <span className="muted text-13 mono">Saved to {r.saved_to}</span>}
      </div>
    </div>
  );
}
