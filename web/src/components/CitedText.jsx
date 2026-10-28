import { Fragment } from 'react';

// Renders LLM text with light formatting: paragraphs, bullet lists, **bold**, and
// page citations such as [p. 54] or [p. 12-13] as small reference tags.
const CITE = /^\[p\.?\s*\d+[^\]]*\]$/i;
const LIST_ITEM = /^\s*(?:[-*•]|\d+[.)])\s+/;

function inline(text) {
  return text.split(/(\[p\.?\s*\d+[^\]]*\]|\*\*[^*]+\*\*)/gi).map((part, i) => {
    if (CITE.test(part)) {
      return (
        <span key={i} className="cite">
          {part.slice(1, -1)}
        </span>
      );
    }
    if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={i}>{part.slice(2, -2)}</strong>;
    return <Fragment key={i}>{part}</Fragment>;
  });
}

export default function CitedText({ text, className = '' }) {
  if (!text) return null;
  const blocks = String(text).trim().split(/\n{2,}/);
  return (
    <div className={`cited ${className}`}>
      {blocks.map((block, b) => {
        const lines = block.split('\n').filter((l) => l.trim());
        if (lines.length && lines.every((l) => LIST_ITEM.test(l))) {
          return (
            <ul key={b}>
              {lines.map((l, i) => (
                <li key={i}>{inline(l.replace(LIST_ITEM, ''))}</li>
              ))}
            </ul>
          );
        }
        return (
          <p key={b}>
            {lines.map((l, i) => (
              <Fragment key={i}>
                {i > 0 && <br />}
                {inline(l)}
              </Fragment>
            ))}
          </p>
        );
      })}
    </div>
  );
}
