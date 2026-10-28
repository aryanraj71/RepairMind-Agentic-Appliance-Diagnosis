import { useEffect, useRef, useState } from 'react';
import { api } from '../api.js';
import Card from './Card.jsx';
import Icon from './Icons.jsx';
import { Spinner } from './States.jsx';
import { useToast } from './Toast.jsx';
import VoiceInput from './VoiceInput.jsx';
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
    title: 'Vague complaint',
    meta: 'Unknown model',
    brand: 'unknown',
    model: 'unknown',
    description: 'it makes a strange noise sometimes',
  },
  {
    title: 'Hinglish, not draining',
    meta: 'LG FHM1207ZDL',
    brand: 'LG',
    model: 'FHM1207ZDL',
    description: 'machine me paani drain nahi ho raha aur end me humming sound aata hai',
  },
];

const NEXT_STEPS = [
  ['book', 'Finds the manual', 'Checks the library, then searches the web for your exact model.'],
  ['layers', 'Reads the complaint', 'Maps your words, in any language, onto known symptoms and error codes.'],
  ['target', 'Asks a few questions', 'Each one is the most informative safe check left.'],
  ['shield', 'Verifies before it answers', 'Diagnoses only when the evidence is sufficient.'],
];

export default function StartForm({ onStart, initial, status }) {
  const notify = useToast();
  const [deviceType, setDeviceType] = useState(initial?.device_type || 'washing machine');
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
  const descError = submitted && !description.trim() ? 'Describe the problem so RepairMind has something to work from.' : null;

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
        if (result.device_type) setDeviceType(result.device_type);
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
      device_type: deviceType.trim() || 'washing machine',
      brand: brand.trim() || 'unknown',
      model: model.trim() || 'unknown',
      description: description.trim(),
    });
  };

  return (
    <div className="page">
      <div className="page-head">
        <h1 className="page-title">New diagnosis</h1>
        <p className="page-sub">
          Tell RepairMind which machine it is and what it is doing. It will ask a few safe questions and only give a
          diagnosis when the evidence supports one.
        </p>
      </div>

      <div className="start-grid">
        <Card title="Machine and complaint">
          <form onSubmit={submit} noValidate className="stack-form">
            <div className="examples" aria-label="Example cases">
              <span className="examples-label">Try an example</span>
              <div className="examples-row">
                {EXAMPLES.map((ex) => (
                  <button key={ex.title} type="button" className="example" onClick={() => fillExample(ex)}>
                    <span className="example-title">{ex.title}</span>
                    <span className="example-meta">{ex.meta}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="form-grid">
              <div className="field">
                <label htmlFor="device-type">Device type</label>
                <input id="device-type" value={deviceType} onChange={(e) => setDeviceType(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="brand">Brand</label>
                <input id="brand" value={brand} placeholder="e.g. Samsung or 'unknown'" onChange={(e) => setBrand(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="model">Model number</label>
                <input
                  id="model"
                  className="mono"
                  value={model}
                  placeholder="e.g. WW80T554DAN or 'unknown'"
                  onChange={(e) => setModel(e.target.value)}
                />
              </div>
            </div>

            <div className="scan">
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => fileRef.current?.click()}
                disabled={!visionReady || scan?.busy}
                title={visionReady ? 'Read brand and model from a photo of the rating plate' : 'Needs the language model'}
              >
                {scan?.busy ? <Spinner size="sm" /> : <Icon name="camera" size={16} />}
                {scan?.busy ? 'Reading rating plate…' : 'Scan rating plate'}
              </button>
              <input ref={fileRef} type="file" accept="image/*" hidden onChange={onScan} />
              {scan?.preview && <img className="scan-thumb" src={scan.preview} alt="Rating plate photo" />}
              {scan?.result && (
                <p className="scan-note">
                  <Icon name="info" size={14} />
                  Read from photo{scan.result.confidence != null ? ` (confidence ${pct(scan.result.confidence, 0)})` : ''} —
                  please confirm the brand and model above.
                </p>
              )}
              {scan?.failed && (
                <p className="scan-note scan-note-warn">
                  <Icon name="alert" size={14} />
                  {scan.message || 'Could not read the plate. Enter the details by hand.'}
                </p>
              )}
              {!scan && <p className="field-hint">The model number is usually on a label inside the door or on the back.</p>}
            </div>

            <div className={`field ${descError ? 'has-error' : ''}`}>
              <label htmlFor="description">What is the problem?</label>
              <textarea
                id="description"
                rows={4}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="e.g. Loud grinding noise during the spin cycle, and it shakes a lot"
                aria-invalid={!!descError}
                aria-describedby={descError ? 'description-error' : 'description-hint'}
              />
              <VoiceInput
                onText={(text) => setDescription((d) => (d.trim() ? `${d.trim()} ${text}` : text))}
              />
              {descError ? (
                <p className="field-error" id="description-error">
                  <Icon name="alert" size={14} />
                  {descError}
                </p>
              ) : (
                <p className="field-hint" id="description-hint">
                  Type or speak, in any language. If the display shows an error code, include it.
                </p>
              )}
            </div>

            <div className="form-actions">
              <button type="submit" className="btn btn-primary">
                Start diagnosis
                <Icon name="arrowRight" size={16} />
              </button>
            </div>
          </form>
        </Card>

        <Card title="What happens next">
          <ol className="next-steps">
            {NEXT_STEPS.map(([icon, title, text], i) => (
              <li key={title}>
                <span className="next-num">{i + 1}</span>
                <div>
                  <p className="next-title">
                    <Icon name={icon} size={16} />
                    {title}
                  </p>
                  <p className="next-text">{text}</p>
                </div>
              </li>
            ))}
          </ol>
          <p className="fine-print">
            RepairMind never asks you to open panels or touch wiring. Checks that need a technician are filtered out.
          </p>
        </Card>
      </div>
    </div>
  );
}
