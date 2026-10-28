import Card from './Card.jsx';
import { EmptyState } from './States.jsx';
import { num } from '../util.js';

export function SourceList({ title, items }) {
  if (!items?.length) return null;
  return (
    <div className="sources">
      {title && <h4 className="mini-h">{title}</h4>}
      <ul>
        {items.map((r, i) => (
          <li key={r.ref || i} className="source">
            <div className="source-head">
              <span className="source-title">{r.title || r.ref}</span>
              {r.page != null && <span className="cite">p. {r.page}</span>}
              <span className="source-score tnum">
                {r.bm25 != null && `BM25 ${num(r.bm25, 1)}`}
                {r.dense != null && ` · cos ${num(r.dense, 2)}`}
              </span>
            </div>
            {r.snippet && <p className="source-snippet">{r.snippet}</p>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function EvidenceCard({ retrieval }) {
  if (!retrieval) return null;
  const kb = retrieval.kb || [];
  const manual = retrieval.manual || [];
  return (
    <Card title="Retrieved evidence" subtitle="Hybrid search (BM25 + sentence embeddings) over your manual and the knowledge base.">
      {retrieval.query && (
        <p className="query">
          <span className="query-label">query</span>
          {retrieval.query}
        </p>
      )}
      {kb.length === 0 && manual.length === 0 ? (
        <EmptyState title="No passages matched">The report will rely on the fault model alone.</EmptyState>
      ) : (
        <>
          <SourceList title="From the manual" items={manual} />
          <SourceList title="From the knowledge base" items={kb} />
        </>
      )}
    </Card>
  );
}
