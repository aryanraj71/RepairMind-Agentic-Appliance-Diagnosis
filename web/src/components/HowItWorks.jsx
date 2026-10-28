import Card from './Card.jsx';
import Icon from './Icons.jsx';

const LOOP = [
  ['OBSERVE', 'Device details, typed or read from a rating-plate photo and always confirmed by you, plus the complaint in any language.'],
  ['HYPOTHESIZE', 'Six fault hypotheses start from priors and are reshaped by naive Bayes for every recognised symptom.'],
  ['RETRIEVE', "Hybrid search (BM25 + sentence embeddings, reciprocal rank fusion) over the knowledge base and the model's manual."],
  ['ASK', 'Each safe question is scored by expected information gain. Technician-only checks are blocked.'],
  ['VERIFY', 'Stopping rules check whether the evidence is sufficient, before and after every question.'],
  ['UPDATE', 'Your answer updates every hypothesis by Bayes’ rule; entropy shows the uncertainty left.'],
  ['DIAGNOSE', 'A report with the verdict, model-specific steps from the manual with page citations, and its sources.'],
];

const RULES = [
  ['Confidence', 'Top probability ≥ 0.75 and margin over the runner-up ≥ 0.30', 'Sufficient evidence — a diagnosis'],
  ['Exhaustion', 'No safe question offers more than 0.05 bits', 'Insufficient evidence'],
  ['Budget', '4 questions asked', 'Insufficient evidence'],
];

const LLM_DOES = [
  'Extracts symptoms and error codes from the complaint, in any language, onto the fixed symptom vocabulary',
  'Searches the web for the model’s manual (Groq) and checks the PDF really matches the model',
  'Looks up error codes in the manual’s troubleshooting pages',
  'Writes the explanation from the retrieved evidence, citing pages',
  'Answers “Ask the manual” questions from the manual only',
];

const LLM_NEVER = [
  'Sets or changes a probability',
  'Invents a question the fault model has no likelihoods for',
  'Overrides the verifier or picks the diagnosis',
  'Suggests technician-only work — a safety filter removes it',
];

const FLOW = [
  ['ok', 'book', 'Exact manual found', 'Used automatically. The banner shows the document and its source.'],
  ['caution', 'similar', 'Similar model only', 'RepairMind asks first. Accept to use it (labelled “similar model” everywhere), or continue without.'],
  ['neutral', 'search', 'Nothing found', 'Upload the PDF, or continue with the generic washing-machine knowledge base.'],
];

export default function HowItWorks() {
  return (
    <div className="page">
      <div className="page-head">
        <h1 className="page-title">How RepairMind works</h1>
        <p className="page-sub">
          An evidence-driven loop instead of a one-shot answer: competing hypotheses, the most informative safe question, and
          an explicit rule for when to stop.
        </p>
      </div>

      <Card title="The diagnostic loop">
        <ol className="stepper">
          {LOOP.map(([name, text], i) => (
            <li key={name} className="step">
              <span className="step-num tnum">{i + 1}</span>
              <p className="step-name">{name}</p>
              <p className="step-text">{text}</p>
            </li>
          ))}
        </ol>
      </Card>

      <div className="grid-2">
        <Card title="Choosing the next question" subtitle="Expected information gain over the current belief state b.">
          <pre className="formula">EIG(q) = H(b) − [ P(yes)·H(b | yes) + P(no)·H(b | no) ]</pre>
          <p className="prose-sm">
            H is Shannon entropy in bits. A question whose answer is equally likely under every fault — like the built-in
            control question “Is the machine white?” — scores 0 bits and is never asked, however sensible it sounds.
          </p>
        </Card>
        <Card title="Stopping rules" subtitle="Only the confidence rule licenses a diagnosis.">
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Rule</th>
                  <th scope="col">Condition</th>
                  <th scope="col">Verdict</th>
                </tr>
              </thead>
              <tbody>
                {RULES.map(([rule, cond, verdict]) => (
                  <tr key={rule}>
                    <td>
                      <strong>{rule}</strong>
                    </td>
                    <td className="tnum">{cond}</td>
                    <td>{verdict}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      <Card title="The language model reads and explains; the Bayesian engine decides">
        <div className="grid-2 grid-2-flat">
          <div>
            <h4 className="mini-h">What the language model does</h4>
            <ul className="checklist">
              {LLM_DOES.map((t) => (
                <li key={t}>
                  <Icon name="check" size={16} className="icon-ok" />
                  {t}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h4 className="mini-h">What it never does</h4>
            <ul className="checklist">
              {LLM_NEVER.map((t) => (
                <li key={t}>
                  <Icon name="ban" size={16} className="icon-danger" />
                  {t}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </Card>

      <Card title="Finding the manual" subtitle="The manual agent never uses a document that does not match without asking you.">
        <div className="flow">
          {FLOW.map(([tone, icon, title, text], i) => (
            <div key={title} className={`flow-box flow-${tone}`}>
              <span className="flow-icon">
                <Icon name={icon} size={20} />
              </span>
              <p className="flow-title">
                <span className="tnum muted">{i + 1}.</span> {title}
              </p>
              <p className="flow-text">{text}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
