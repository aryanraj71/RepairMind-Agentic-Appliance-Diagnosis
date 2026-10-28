import { useEffect, useRef, useState } from 'react';
import { api } from '../api.js';
import Card from './Card.jsx';
import Icon from './Icons.jsx';
import InfoTip from './InfoTip.jsx';
import { Spinner } from './States.jsx';
import { useToast } from './Toast.jsx';
import VoiceInput from './VoiceInput.jsx';
import { APPLIANCES, FlowLoop } from './Visuals.jsx';
import { pct } from '../util.js';

const EXAMPLES = [
  {
    title: 'Grinding on spin',
    meta: 'Samsung WW80T554DAN',
    brand: 'Samsung',
    model: 'WW80T554DAN',
    description: 'My washing machine makes a loud grinding noise during the spin cycle and vibrates a lot',
  },
  {
    title: 'Vague noise',
    meta: 'Unknown model',
    brand: 'unknown',
    model: 'unknown',
    description: 'it makes a strange noise sometimes',
  },
  {
    title: 'Not draining · Hinglish',
    meta: 'LG FHM1207ZDL',
    brand: 'LG',
    model: 'FHM1207ZDL',
    description: 'machine me paani drain nahi ho raha aur end me humming sound aata hai',
  },
];

// Only washing machines are diagnosable today; the rest are visible but disabled.
const DEVICE_TYPE = 'washing machine';

function AppliancePicker() {
  return (
    <div className="appliances" role="group" aria-label="Appliance">
      {APPLIANCES.map((a) => (
        <button
          key={a.id}
          type="button"
          className={`appliance ${a.supported ? 'is-selected' : 'is-soon'}`}
          aria-pressed={a.supported ? true : undefined}
          aria-disabled={a.supported ? undefined : true}
          title={a.supported ? undefined : 'Coming soon'}
          onClick={(e) => {
            if (!a.supported) e.preventDefault();
          }}
        >
          <Icon name={a.icon} size={28} />
          <span className="appliance-name">{a.name}</span>
          {a.supported ? (
            <span className="appliance-check" aria-hidden="true">
              <Icon name="check" size={12} />
            </span>
          ) : (
            <span className="soon">
              Soon<span className="sr-only"> — coming soon</span>
            </span>
          )}
        </button>
      ))}
    </div>
  );
}

export default function StartForm({ onStart, initial, status }) {
  const notify = useToast();
  const [brand, setBrand] = useState(initial?.brand || '');
  const [model, setModel] = useState(initial?.model || '');
  const [description, setDescription] = useState(initial?.description || '');
  const [submitted, setSubmitted] = useState(false);
  const [scan, setScan] = useState(null);
  const fileRef = useRef(null);
  const previewRef = useRef(null);

  // Release the photo preview URL when the form goes away.
  useEffect(
    () => () => {
      if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    },
    [],
  );

  const visionReady = status?.llm?.available !== false;
  const descError = submitted && !description.trim() ? 'Describe the problem first.' : null;

  const fillExample = (ex) => {
    setBrand(ex.brand);
    setModel(ex.model);
    setDescription(ex.description);
    setScan(null);
  };

  const onScan = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    const preview = URL.createObjectURL(file);
    previewRef.current = preview;
    setScan({ preview, busy: true });
    try {
      const result = await api.identifyImage(file);
      if (result?.ok) {
        if (result.brand) setBrand(result.brand);
        if (result.model) setModel(result.model);
        setScan({ preview, busy: false, result });
      } else {
        setScan({ preview, busy: false, failed: true, message: result?.message });
      }
    } catch (err) {
      setScan({ preview, busy: false, failed: true, message: err.message });
      if (err.status !== 401) notify(err.message);
    }
  };

  const submit = (e) => {
    e.preventDefault();
    setSubmitted(true);
    if (!description.trim()) return;
    onStart({
      device_type: DEVICE_TYPE,
      brand: brand.trim() || 'unknown',
      model: model.trim() || 'unknown',
      description: description.trim(),
    });
  };

  return (
    <div className="page">
      <div className="page-head">
        <h1 className="page-title">New diagnosis</h1>
      </div>

      <div className="start-grid">
        <Card>
          <form onSubmit={submit} noValidate className="stack-form">
            <AppliancePicker />

            <div className="form-grid">
              <div className="field">
                <label htmlFor="brand">Brand</label>
                <input id="brand" value={brand} placeholder="Samsung" onChange={(e) => setBrand(e.target.value)} />
              </div>
              <div className="field">
                <div className="label-row">
                  <label htmlFor="model">Model</label>
                  <InfoTip text="On a label inside the door or on the back. Unsure? Type 'unknown'." label="Where to find the model number" />
                </div>
                <div className="input-affix">
                  <input
                    id="model"
                    className="mono"
                    value={model}
                    placeholder="WW80T554DAN"
                    onChange={(e) => setModel(e.target.value)}
                  />
                  <button
                    type="button"
                    className="affix-btn"
                    onClick={() => fileRef.current?.click()}
                    disabled={!visionReady || scan?.busy}
                    aria-label="Scan the rating plate"
                    title={visionReady ? 'Scan rating plate' : 'Needs the language model'}
                  >
                    {scan?.busy ? <Spinner size="sm" /> : <Icon name="camera" size={16} />}
                  </button>
                </div>
                <input ref={fileRef} type="file" accept="image/*" hidden onChange={onScan} />
              </div>
            </div>

            {scan && (
              <div className="scan">
                {scan.preview && <img className="scan-thumb" src={scan.preview} alt="Rating plate photo" />}
                {scan.busy && <span className="scan-note">Reading the plate…</span>}
                {scan.result && (
                  <span className="scan-note">
                    <Icon name="info" size={14} />
                    From photo{scan.result.confidence != null ? ` · ${pct(scan.result.confidence, 0)}` : ''} · please confirm
                  </span>
                )}
                {scan.failed && (
                  <span className="scan-note scan-note-warn">
                    <Icon name="alert" size={14} />
                    {scan.message || 'Could not read the plate. Enter it by hand.'}
                  </span>
                )}
              </div>
            )}

            <div className={`field ${descError ? 'has-error' : ''}`}>
              <div className="label-row">
                <label htmlFor="description">Problem</label>
                <InfoTip text="Type or speak, in any language. Include any error code on the display." label="Tips for describing the problem" />
              </div>
              <textarea
                id="description"
                rows={4}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Loud grinding during spin, and it shakes"
                aria-invalid={!!descError}
                aria-describedby={descError ? 'description-error' : undefined}
              />
              {descError && (
                <p className="field-error" id="description-error">
                  <Icon name="alert" size={14} />
                  {descError}
                </p>
              )}
              <VoiceInput onText={(text) => setDescription((d) => (d.trim() ? `${d.trim()} ${text}` : text))} />
            </div>

            <div className="form-foot">
              <div className="examples" aria-label="Examples">
                <span className="examples-label">Try</span>
                {EXAMPLES.map((ex) => (
                  <button key={ex.title} type="button" className="example" onClick={() => fillExample(ex)} title={ex.meta}>
                    {ex.title}
                  </button>
                ))}
              </div>
              <button type="submit" className="btn btn-primary">
                Start diagnosis
                <Icon name="arrowRight" size={16} />
              </button>
            </div>
          </form>
        </Card>

        <Card title="What happens next">
          <FlowLoop />
          <p className="fine-print">
            <Icon name="shield" size={16} />
            Safe checks only — no panels, no wiring.
          </p>
        </Card>
      </div>
    </div>
  );
}
