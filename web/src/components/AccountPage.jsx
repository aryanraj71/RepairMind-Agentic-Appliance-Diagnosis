import { useEffect, useState } from 'react';
import { api } from '../api.js';
import Card from './Card.jsx';
import Icon from './Icons.jsx';
import { initialsOf } from './AccountMenu.jsx';
import { Skeleton, Spinner } from './States.jsx';
import { useToast } from './Toast.jsx';
import { formatTime, pct } from '../util.js';

function formatDate(ts) {
  if (!ts) return '—';
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return String(ts);
  return d.toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' });
}

function PasswordForm() {
  const notify = useToast();
  const [values, setValues] = useState({ current: '', next: '', confirm: '' });
  const [submitted, setSubmitted] = useState(false);
  const [serverError, setServerError] = useState(null);
  const [busy, setBusy] = useState(false);

  const errors = {};
  if (!values.current) errors.current = 'Enter your current password.';
  if (values.next.length < 8) errors.next = 'Use at least 8 characters.';
  else if (values.next === values.current) errors.next = 'Choose a password different from the current one.';
  if (values.confirm !== values.next) errors.confirm = 'Passwords do not match.';
  if (serverError?.field) errors[serverError.field] = serverError.text;
  const show = (f) => submitted && errors[f];

  const set = (field) => (e) => {
    setValues((v) => ({ ...v, [field]: e.target.value }));
    setServerError(null);
  };

  const submit = async (e) => {
    e.preventDefault();
    setSubmitted(true);
    if (Object.keys(errors).length) return;
    setBusy(true);
    try {
      await api.changePassword({ current_password: values.current, new_password: values.next });
      notify('Password updated.', 'success');
      setValues({ current: '', next: '', confirm: '' });
      setSubmitted(false);
    } catch (err) {
      if (err.status === 400) setServerError({ field: 'current', text: 'Current password is incorrect.' });
      else setServerError({ text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const field = (id, label, key, autoComplete) => (
    <div className={`field ${show(key) ? 'has-error' : ''}`}>
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="password"
        autoComplete={autoComplete}
        value={values[key]}
        onChange={set(key)}
        aria-invalid={!!show(key)}
        aria-describedby={show(key) ? `${id}-error` : undefined}
      />
      {show(key) && (
        <p className="field-error" id={`${id}-error`}>
          <Icon name="alert" size={14} />
          {errors[key]}
        </p>
      )}
    </div>
  );

  return (
    <form onSubmit={submit} noValidate className="stack-form">
      {serverError && !serverError.field && (
        <div className="inline-alert inline-alert-danger" role="alert">
          <Icon name="alert" size={16} />
          <span>{serverError.text}</span>
        </div>
      )}
      {field('pw-current', 'Current password', 'current', 'current-password')}
      {field('pw-next', 'New password', 'next', 'new-password')}
      {field('pw-confirm', 'Confirm new password', 'confirm', 'new-password')}
      <div>
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy && <Spinner size="sm" />}
          {busy ? 'Updating…' : 'Update password'}
        </button>
      </div>
    </form>
  );
}

export default function AccountPage({ user, stats, onRefresh }) {
  useEffect(() => {
    onRefresh?.();
    // refresh once when the page opens
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const rate = stats && stats.sessions ? stats.confident / stats.sessions : null;

  return (
    <div className="page">
      <div className="page-head">
        <h1 className="page-title">Account</h1>
        <p className="page-sub">Your profile, diagnosis activity and password.</p>
      </div>

      <div className="account-grid">
        <Card title="Profile">
          <div className="profile">
            <span className="avatar avatar-xl" aria-hidden="true">
              {initialsOf(user)}
            </span>
            <dl className="kv">
              <dt>Name</dt>
              <dd>{user?.name || '—'}</dd>
              <dt>Email</dt>
              <dd>{user?.email || '—'}</dd>
              <dt>Member since</dt>
              <dd>{formatDate(user?.created_at)}</dd>
            </dl>
          </div>
        </Card>

        <Card title="Activity">
          {stats ? (
            <div className="kpis kpis-3">
              <div className="kpi">
                <p className="kpi-label">Diagnoses run</p>
                <p className="kpi-value">{stats.sessions ?? 0}</p>
              </div>
              <div className="kpi">
                <p className="kpi-label">Confident diagnoses</p>
                <p className="kpi-value">
                  {stats.confident ?? 0}
                  {rate != null && <span className="kpi-unit">{pct(rate, 0)}</span>}
                </p>
              </div>
              <div className="kpi">
                <p className="kpi-label">Last session</p>
                <p className="kpi-value kpi-value-sm">{stats.last_session ? formatTime(stats.last_session) : 'None yet'}</p>
              </div>
            </div>
          ) : (
            <div className="kpis kpis-3">
              {[0, 1, 2].map((i) => (
                <div className="kpi" key={i}>
                  <Skeleton width="60%" height={12} />
                  <Skeleton width="40%" height={24} className="mt-2" />
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Change password" subtitle="You stay signed in on this device after changing it.">
          <PasswordForm />
        </Card>
      </div>
    </div>
  );
}
