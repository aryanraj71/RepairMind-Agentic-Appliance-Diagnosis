import { forwardRef, useImperativeHandle, useRef, useState } from 'react';
import { api } from '../api.js';
import Icon, { Logo } from './Icons.jsx';
import { Spinner } from './States.jsx';
import { ApplianceRing, LiveDiagnosisCard } from './Visuals.jsx';
import { usePrefersReducedMotion } from '../hooks.js';

const DEMO = { email: 'demo@repairmind.app', password: 'repairmind123' };
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const CHIPS = [
  ['target', 'Fewer questions'],
  ['book', 'Cites your manual'],
  ['shield', 'Never guesses'],
];

function validate(mode, { name, email, password }) {
  const errors = {};
  if (mode === 'register' && !name.trim()) errors.name = 'Enter your name.';
  if (!email.trim()) errors.email = 'Enter your email.';
  else if (!EMAIL_RE.test(email.trim())) errors.email = 'Enter a valid email, like name@example.com.';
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

// The landing page drives this form through the ref: focusEmail() and fillDemo().
const AuthScreen = forwardRef(function AuthScreen({ notice, onAuthed }, ref) {
  const [mode, setMode] = useState('signin');
  const [values, setValues] = useState({ name: '', email: '', password: '' });
  const [touched, setTouched] = useState({});
  const [submitted, setSubmitted] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [serverError, setServerError] = useState(null);
  const submitRef = useRef(null);
  const emailRef = useRef(null);
  const cardRef = useRef(null);
  const reduced = usePrefersReducedMotion();

  const errors = validate(mode, values);
  const visible = (field) => (touched[field] || submitted) && errors[field];
  const describedBy = (field) => (visible(field) ? `${field}-error` : undefined);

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
    setTimeout(() => submitRef.current?.focus({ preventScroll: true }), 0);
  };

  const scrollToCard = () =>
    cardRef.current?.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'center' });

  useImperativeHandle(ref, () => ({
    focusEmail() {
      scrollToCard();
      emailRef.current?.focus({ preventScroll: true });
    },
    fillDemo() {
      useDemo();
      scrollToCard();
    },
  }));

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

  return (
    <div className="auth">
      <aside className="auth-hero">
        <div className="brand enter" style={{ '--i': 0 }}>
          <Logo size={32} />
          <span className="brand-name brand-name-lg">RepairMind</span>
        </div>

        <div className="hero-body">
          <h1 className="hero-title enter" style={{ '--i': 1 }}>
            Find the fault. Skip the guesswork.
          </h1>
          <p className="hero-sub enter" style={{ '--i': 2 }}>
            AI diagnostics for home appliances, grounded in your manual.
          </p>
          <ul className="hero-chips enter" style={{ '--i': 3 }}>
            {CHIPS.map(([icon, label]) => (
              <li key={label}>
                <Icon name={icon} size={16} />
                {label}
              </li>
            ))}
          </ul>

          <div className="hero-visual enter" style={{ '--i': 4 }}>
            <ApplianceRing />
            <LiveDiagnosisCard />
          </div>
          <p className="hero-note enter" style={{ '--i': 5 }}>
            Washing machines today · more appliances soon
          </p>
        </div>
      </aside>

      <main className="auth-main">
        <div className="auth-card enter" style={{ '--i': 2 }} ref={cardRef} id="sign-in">
          <div className="segmented" role="group" aria-label="Sign in or create account">
            <button type="button" aria-pressed={mode === 'signin'} onClick={() => switchMode('signin')}>
              Sign in
            </button>
            <button type="button" aria-pressed={mode === 'register'} onClick={() => switchMode('register')}>
              Create account
            </button>
          </div>

          <h2 className="auth-card-title">{mode === 'signin' ? 'Welcome back' : 'Create your account'}</h2>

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
                ref={emailRef}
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

          <div className="auth-alt">
            <span className="auth-alt-rule" aria-hidden="true" />
            <button type="button" className="btn btn-ghost btn-sm" onClick={useDemo} title={`${DEMO.email} / ${DEMO.password}`}>
              <Icon name="user" size={16} />
              Try the demo account
            </button>
            <span className="auth-alt-rule" aria-hidden="true" />
          </div>
        </div>
      </main>
    </div>
  );
});

export default AuthScreen;
