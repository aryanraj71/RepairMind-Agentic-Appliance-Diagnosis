import { useRef, useState } from 'react';
import { api } from '../api.js';
import Icon, { Logo } from './Icons.jsx';
import { Spinner } from './States.jsx';

const DEMO = { email: 'demo@repairmind.app', password: 'repairmind123' };
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const VALUE_POINTS = [
  {
    icon: 'target',
    title: 'Asks the right question, not twenty',
    text: 'Each question is chosen by expected information gain, so most cases need two or three.',
  },
  {
    icon: 'book',
    title: "Grounded in your machine's own manual",
    text: 'Finds the manual for your model and cites the page behind every step.',
  },
  {
    icon: 'shield',
    title: "Says 'not sure' instead of guessing",
    text: 'A verifier only signs off on a diagnosis when the evidence is sufficient.',
  },
];

function validate(mode, { name, email, password }) {
  const errors = {};
  if (mode === 'register' && !name.trim()) errors.name = 'Enter your name.';
  if (!email.trim()) errors.email = 'Enter your email address.';
  else if (!EMAIL_RE.test(email.trim())) errors.email = 'Enter a valid email address, like name@example.com.';
  if (!password) errors.password = 'Enter your password.';
  else if (mode === 'register' && password.length < 8) errors.password = 'Use at least 8 characters.';
  return errors;
}

function serverMessage(err, mode) {
  if (err.status === 409) return { text: 'An account with this email already exists.', switchTo: 'signin' };
  if (err.status === 401 && mode === 'signin') return { text: 'Email or password is incorrect.' };
  if (err.status === 422) return { text: err.message || 'Please check the details you entered.' };
  return { text: err.message || 'Something went wrong. Please try again.' };
}

function Field({ id, label, error, hint, children }) {
  return (
    <div className={`field ${error ? 'has-error' : ''}`}>
      <label htmlFor={id}>{label}</label>
      {children}
      {error ? (
        <p className="field-error" id={`${id}-error`}>
          <Icon name="alert" size={14} />
          {error}
        </p>
      ) : (
        hint && (
          <p className="field-hint" id={`${id}-hint`}>
            {hint}
          </p>
        )
      )}
    </div>
  );
}

export default function AuthScreen({ status, notice, onAuthed }) {
  const [mode, setMode] = useState('signin');
  const [values, setValues] = useState({ name: '', email: '', password: '' });
  const [touched, setTouched] = useState({});
  const [submitted, setSubmitted] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [serverError, setServerError] = useState(null);
  const submitRef = useRef(null);

  const errors = validate(mode, values);
  const visible = (field) => (touched[field] || submitted) && errors[field];

  const set = (field) => (e) => {
    setValues((v) => ({ ...v, [field]: e.target.value }));
    setServerError(null);
  };
  const blur = (field) => () => setTouched((t) => ({ ...t, [field]: true }));

  const switchMode = (next) => {
    setMode(next);
    setSubmitted(false);
    setTouched({});
    setServerError(null);
  };

  const useDemo = () => {
    switchMode('signin');
    setValues((v) => ({ ...v, email: DEMO.email, password: DEMO.password }));
    setTimeout(() => submitRef.current?.focus(), 0);
  };

  const submit = async (e) => {
    e.preventDefault();
    setSubmitted(true);
    if (Object.keys(errors).length) return;
    setBusy(true);
    setServerError(null);
    try {
      const email = values.email.trim();
      const res =
        mode === 'signin'
          ? await api.login({ email, password: values.password })
          : await api.register({ name: values.name.trim(), email, password: values.password });
      onAuthed(res);
    } catch (err) {
      setServerError(serverMessage(err, mode));
      setBusy(false);
    }
  };

  const describedBy = (field) => (visible(field) ? `${field}-error` : undefined);
  const llm = status?.llm;

  return (
    <div className="auth">
      <aside className="auth-brand">
        <div className="auth-brand-top">
          <div className="brand">
            <Logo size={32} />
            <div className="brand-name">RepairMind AI</div>
          </div>
          <h1 className="auth-title">Diagnose washing-machine faults the way a technician does.</h1>
          <p className="auth-lede">
            Describe the problem in your own words. RepairMind finds your manual, asks the few questions that matter, and
            tells you when the evidence is not enough.
          </p>
          <ul className="value-list">
            {VALUE_POINTS.map((p) => (
              <li key={p.title}>
                <span className="value-icon">
                  <Icon name={p.icon} size={20} />
                </span>
                <div>
                  <p className="value-title">{p.title}</p>
                  <p className="value-text">{p.text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <p className="auth-foot">
          {status ? (
            <>
              v{status.version || '1.0'} · {llm?.available ? `Language model: ${llm.chat_model}` : 'Language model offline'} ·{' '}
              {status.manual_library?.length ?? 0} manuals in library
            </>
          ) : (
            'RepairMind AI v1.0'
          )}
        </p>
      </aside>

      <main className="auth-main">
        <div className="auth-card">
          <div className="segmented" role="group" aria-label="Choose sign in or create account">
            <button type="button" aria-pressed={mode === 'signin'} onClick={() => switchMode('signin')}>
              Sign in
            </button>
            <button type="button" aria-pressed={mode === 'register'} onClick={() => switchMode('register')}>
              Create account
            </button>
          </div>

          <h2 className="auth-card-title">{mode === 'signin' ? 'Sign in to RepairMind' : 'Create your account'}</h2>
          <p className="auth-card-sub">
            {mode === 'signin'
              ? 'Your diagnosis history is saved to your account.'
              : 'Takes a few seconds. Your sessions stay private to you.'}
          </p>

          {notice && !serverError && (
            <div className="inline-alert inline-alert-info">
              <Icon name="info" size={16} />
              <span>{notice}</span>
            </div>
          )}
          {serverError && (
            <div className="inline-alert inline-alert-danger" role="alert">
              <Icon name="alert" size={16} />
              <span>
                {serverError.text}{' '}
                {serverError.switchTo && (
                  <button type="button" className="link-btn" onClick={() => switchMode(serverError.switchTo)}>
                    Sign in instead
                  </button>
                )}
              </span>
            </div>
          )}

          <form onSubmit={submit} noValidate className="auth-form">
            {mode === 'register' && (
              <Field id="name" label="Name" error={visible('name')}>
                <input
                  id="name"
                  type="text"
                  autoComplete="name"
                  value={values.name}
                  onChange={set('name')}
                  onBlur={blur('name')}
                  aria-invalid={!!visible('name')}
                  aria-describedby={describedBy('name')}
                />
              </Field>
            )}
            <Field id="email" label="Email" error={visible('email')}>
              <input
                id="email"
                type="email"
                autoComplete="email"
                inputMode="email"
                value={values.email}
                onChange={set('email')}
                onBlur={blur('email')}
                aria-invalid={!!visible('email')}
                aria-describedby={describedBy('email')}
              />
            </Field>
            <Field
              id="password"
              label="Password"
              error={visible('password')}
              hint={mode === 'register' ? 'At least 8 characters.' : undefined}
            >
              <div className="input-affix">
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete={mode === 'signin' ? 'current-password' : 'new-password'}
                  value={values.password}
                  onChange={set('password')}
                  onBlur={blur('password')}
                  aria-invalid={!!visible('password')}
                  aria-describedby={describedBy('password') || (mode === 'register' ? 'password-hint' : undefined)}
                />
                <button
                  type="button"
                  className="affix-btn"
                  onClick={() => setShowPassword((s) => !s)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  aria-pressed={showPassword}
                >
                  <Icon name={showPassword ? 'eyeOff' : 'eye'} size={16} />
                </button>
              </div>
            </Field>

            <button ref={submitRef} type="submit" className="btn btn-primary btn-block" disabled={busy}>
              {busy && <Spinner size="sm" />}
              {busy ? (mode === 'signin' ? 'Signing in…' : 'Creating account…') : mode === 'signin' ? 'Sign in' : 'Create account'}
            </button>
          </form>

          <div className="demo-hint">
            <Icon name="info" size={16} />
            <span>
              Demo account: <span className="mono">{DEMO.email}</span> / <span className="mono">{DEMO.password}</span>{' '}
              <button type="button" className="link-btn" onClick={useDemo}>
                Use demo account
              </button>
            </span>
          </div>
        </div>
      </main>
    </div>
  );
}
