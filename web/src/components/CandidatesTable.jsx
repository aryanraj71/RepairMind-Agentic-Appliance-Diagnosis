import Card from './Card.jsx';
import Icon from './Icons.jsx';
import { num } from '../util.js';

export default function CandidatesTable({ candidates }) {
  if (!candidates?.length) return null;
  const safe = candidates.filter((c) => !c.blocked);
  const maxGain = Math.max(0.001, ...safe.map((c) => c.gain || 0));
  const blocked = candidates.length - safe.length;
  const hasControl = candidates.some((c) => c.is_control);

  return (
    <Card
      title="Why this question?"
      subtitle="Every safe question is scored by expected information gain over the current beliefs. The highest is asked."
    >
      <div className="table-wrap">
        <table className="table cand-table">
          <thead>
            <tr>
              <th scope="col">Candidate question</th>
              <th scope="col">Safety</th>
              <th scope="col" className="num">
                P(yes)
              </th>
              <th scope="col" className="num">
                Gain (bits)
              </th>
            </tr>
          </thead>
          <tbody>
            {candidates.map((c) => (
              <tr key={c.id} className={`${c.chosen ? 'is-chosen' : ''} ${c.blocked ? 'is-blocked' : ''}`}>
                <td>
                  <span className="cand-text">
                    {c.chosen && <Icon name="arrowRight" size={14} className="chosen-mark" title="Selected" />}
                    {c.text}
                    {c.is_control && <span className="tag">control</span>}
                  </span>
                </td>
                <td>
                  {c.blocked ? (
                    <span className="badge badge-danger">
                      <Icon name="ban" size={14} />
                      Technician only
                    </span>
                  ) : (
                    <span className="badge badge-ok">
                      <Icon name="check" size={14} />
                      Safe
                    </span>
                  )}
                </td>
                <td className="num">{c.blocked ? '—' : num(c.p_yes, 2)}</td>
                <td className="num">
                  {c.blocked ? (
                    <span className="muted">blocked</span>
                  ) : (
                    <span className="gain-cell">
                      <span className="gain-track" aria-hidden="true">
                        <span className="gain-bar" style={{ width: `${Math.max(0, ((c.gain || 0) / maxGain) * 100)}%` }} />
                      </span>
                      {num(c.gain)}
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="card-foot">
        {blocked > 0 && `The safety filter removed ${blocked} technician-only check${blocked > 1 ? 's' : ''} from selection. `}
        {hasControl && 'The control question has the same P(yes) under every fault, so it carries about 0 bits and is never chosen.'}
      </p>
    </Card>
  );
}
