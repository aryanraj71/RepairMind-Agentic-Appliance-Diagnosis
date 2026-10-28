import Icon from './Icons.jsx';
import { Spinner } from './States.jsx';

const NO_MANUAL_REASON = {
  declined: 'similar-model manual declined',
  not_found: 'no manual found',
  skipped: 'model unknown',
};

function Source({ candidate }) {
  if (!candidate?.source_url && !candidate?.source_domain) return null;
  return (
    <>
      {' · '}
      {candidate.source_url ? (
        <a href={candidate.source_url} target="_blank" rel="noreferrer">
          {candidate.source_domain || 'source'}
        </a>
      ) : (
        candidate.source_domain
      )}
    </>
  );
}

export default function ManualBanner({ manual }) {
  if (!manual) return null;
  const c = manual.candidate;

  if (manual.status === 'searching') {
    return (
      <div className="banner">
        <Spinner size="sm" />
        <span>Searching for the manual…</span>
      </div>
    );
  }

  if (manual.in_use && c) {
    const pages = c.pages ? ` · ${c.pages} pages` : '';
    if (manual.status === 'similar') {
      return (
        <div className="banner banner-caution">
          <Icon name="similar" size={16} className="banner-icon" />
          <span>
            <strong>Using similar-model manual: {c.matched_model || c.models?.[0]}</strong>
            <span className="banner-detail">
              {' '}
              — {c.title}
              {pages}
              <Source candidate={c} />. Some details may differ from your {manual.requested_model}.
            </span>
          </span>
        </div>
      );
    }
    const kind = manual.status === 'uploaded' || c.match === 'uploaded' ? 'uploaded' : 'exact match';
    return (
      <div className="banner banner-ok">
        <Icon name="book" size={16} className="banner-icon" />
        <span>
          <strong>Manual in use: {c.title}</strong>
          <span className="banner-detail">
            {' '}
            ({kind}){pages}
            <Source candidate={c} />
          </span>
        </span>
      </div>
    );
  }

  const reason = NO_MANUAL_REASON[manual.status];
  return (
    <div className="banner">
      <Icon name="info" size={16} className="banner-icon" />
      <span>
        <strong>No manual — generic knowledge base</strong>
        {reason && <span className="banner-detail"> ({reason})</span>}
      </span>
    </div>
  );
}
