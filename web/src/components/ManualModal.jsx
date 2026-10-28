import { useRef } from 'react';
import Icon from './Icons.jsx';
import { Spinner } from './States.jsx';
import { useFocusTrap } from '../hooks.js';

// The user must make an explicit choice here, so the dialog does not close on Esc
// or on a backdrop click.
export default function ManualModal({ session, busy, onDecision, onUpload }) {
  const dialogRef = useRef(null);
  const fileRef = useRef(null);
  useFocusTrap(dialogRef);

  const manual = session.manual || {};
  const candidate = manual.candidate;
  const requested = manual.requested_model || session.device?.model || 'your model';
  const similar = candidate && manual.status !== 'not_found';
  const disabled = !!busy;

  const pickFile = (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (file) onUpload(file);
  };

  return (
    <div className="modal-backdrop">
      <div
        ref={dialogRef}
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="manual-dialog-title"
        aria-describedby="manual-dialog-desc"
        tabIndex={-1}
      >
        {similar ? (
          <>
            <div className="modal-head">
              <span className="modal-icon modal-icon-caution">
                <Icon name="similar" size={20} />
              </span>
              <div>
                <h2 id="manual-dialog-title" className="modal-title">
                  Similar model manual found
                </h2>
                <p id="manual-dialog-desc" className="modal-sub">
                  The exact manual for <span className="mono">{requested}</span> was not found. A manual for a closely related
                  model is available.
                </p>
              </div>
            </div>

            <div className="compare">
              <div className="compare-box">
                <span className="compare-label">Your model</span>
                <span className="compare-value mono">{requested}</span>
              </div>
              <span className="compare-arrow">
                <Icon name="arrowRight" size={16} />
              </span>
              <div className="compare-box">
                <span className="compare-label">Manual found for</span>
                <span className="compare-value mono">{candidate.matched_model || candidate.models?.[0] || 'similar model'}</span>
              </div>
            </div>

            <dl className="kv kv-compact">
              <dt>Document</dt>
              <dd>{candidate.title || '—'}</dd>
              {candidate.pages != null && (
                <>
                  <dt>Pages</dt>
                  <dd className="tnum">{candidate.pages}</dd>
                </>
              )}
              {(candidate.source_domain || candidate.source_url) && (
                <>
                  <dt>Source</dt>
                  <dd>
                    {candidate.source_url ? (
                      <a href={candidate.source_url} target="_blank" rel="noreferrer">
                        {candidate.source_domain || candidate.source_url}
                        <Icon name="external" size={14} />
                      </a>
                    ) : (
                      candidate.source_domain
                    )}
                  </dd>
                </>
              )}
            </dl>

            {manual.message && <p className="modal-text">{manual.message}</p>}
            <p className="modal-note">
              Models in the same series usually share a manual, but some details may differ. Without a manual, RepairMind
              uses its generic washing-machine knowledge base.
            </p>

            <div className="modal-actions">
              <button type="button" className="btn btn-primary" disabled={disabled} onClick={() => onDecision(true)} data-autofocus>
                Use this manual
              </button>
              <button type="button" className="btn" disabled={disabled} onClick={() => onDecision(false)}>
                Continue without manual
              </button>
            </div>
          </>
        ) : (
          <>
            <div className="modal-head">
              <span className="modal-icon">
                <Icon name="search" size={20} />
              </span>
              <div>
                <h2 id="manual-dialog-title" className="modal-title">
                  No manual found
                </h2>
                <p id="manual-dialog-desc" className="modal-sub">
                  {manual.message || (
                    <>
                      RepairMind could not find a manual for <span className="mono">{requested}</span>.
                    </>
                  )}
                </p>
              </div>
            </div>
            <p className="modal-note">
              If you have the PDF (most brands publish it on their support site), upload it and RepairMind will cite its
              pages. Without a manual, RepairMind uses its generic washing-machine knowledge base.
            </p>
            <div className="modal-actions">
              <button type="button" className="btn btn-primary" disabled={disabled} onClick={() => fileRef.current?.click()} data-autofocus>
                <Icon name="upload" size={16} />
                Upload manual PDF
              </button>
              <input ref={fileRef} type="file" accept="application/pdf,.pdf" hidden onChange={pickFile} />
              <button type="button" className="btn" disabled={disabled} onClick={() => onDecision(false)}>
                Continue without manual
              </button>
            </div>
          </>
        )}

        {busy && (
          <div className="modal-busy" role="status">
            <Spinner size="sm" />
            {busy}
          </div>
        )}
      </div>
    </div>
  );
}
