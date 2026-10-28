import Card from './Card.jsx';
import Icon from './Icons.jsx';

const LOOP = [
  ['OBSERVE', 'Device + complaint, any language'],
  ['HYPOTHESIZE', 'Six faults, Bayesian priors'],
  ['RETRIEVE', 'Manual + knowledge base'],
  ['ASK', 'Most informative safe question'],
  ['VERIFY', 'Enough evidence yet?'],
  ['UPDATE', 'Bayes’ rule on your answer'],
  ['DIAGNOSE', 'Verdict, steps, page citations'],
];

const RULES = [
  ['Confidence', 'top p ≥ 0.75 and margin ≥ 0.30', 'Diagnosis'],
  ['Exhaustion', 'no question > 0.05 bits', 'Insufficient evidence'],
  ['Budget', '4 questions asked', 'Insufficient evidence'],
];

const READS = [
  ['message', 'Understands the complaint'],
  ['search', 'Finds the manual'],
  ['book', 'Looks up error codes'],
  ['file', 'Explains with page citations'],
];

const DECIDES = [
  ['gauge', 'Sets every probability'],
  ['target', 'Chooses each question'],
  ['shield', 'Decides when to stop'],
  ['ban', 'Blocks unsafe checks'],
];

const FLOW = [
  ['ok', 'book', 'Exact match', 'Used automatically'],
  ['caution', 'similar', 'Similar model', 'You decide'],
  ['neutral', 'upload', 'Nothing found', 'Upload, or go generic'],
];

function Column({ title, icon, items, tone }) {
  return (
    <div className={`compare-col compare-${tone}`}>
      <p className="compare-col-title">
        <span className="compare-col-icon">
          <Icon name={icon} size={20} />
        </span>
        {title}
      </p>
      <ul className="checklist">
        {items.map(([itemIcon, text]) => (
          <li key={text}>
            <Icon name={itemIcon} size={16} />
            {text}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function HowItWorks() {
  return (
    <div className="page">
      <div className="page-head">
        <h1 className="page-title">How it works</h1>
        <p className="page-sub">Competing hypotheses, the best safe question, and a rule for when to stop.</p>
      </div>

      <Card title="The diagnostic loop">
        <ol className="stepper stepper-live">
          {LOOP.map(([name, text], i) => (
            <li key={name} className="step" style={{ '--i': i }}>
              <span className="step-num tnum">{i + 1}</span>
              <p className="step-name">{name}</p>
              <p className="step-text">{text}</p>
            </li>
          ))}
        </ol>
      </Card>

      <div className="grid-2">
        <Card title="Next question" subtitle="Expected information gain">
          <pre className="formula">EIG(q) = H(b) − [ P(yes)·H(b | yes) + P(no)·H(b | no) ]</pre>
          <p className="prose-sm">A question that can’t change the beliefs scores 0 bits — and is never asked.</p>
        </Card>
        <Card title="When to stop">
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

      <Card title="Who does what">
        <div className="compare-cols">
          <Column title="Language model reads" icon="message" items={READS} tone="neutral" />
          <Column title="Bayesian engine decides" icon="gauge" items={DECIDES} tone="accent" />
        </div>
      </Card>

      <Card title="Finding the manual">
        <div className="flow">
          {FLOW.map(([tone, icon, title, text]) => (
            <div key={title} className={`flow-box flow-${tone}`}>
              <span className="flow-icon">
                <Icon name={icon} size={20} />
              </span>
              <div>
                <p className="flow-title">{title}</p>
                <p className="flow-text">{text}</p>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
