import Icon, { Logo } from './Icons.jsx';

export function Spinner({ size = 'md', label }) {
  return <span className={`spinner spinner-${size}`} role={label ? 'status' : undefined} aria-label={label} />;
}

export function Skeleton({ width = '100%', height = 14, className = '' }) {
  return <span className={`skeleton ${className}`} style={{ width, height }} aria-hidden="true" />;
}

export function EmptyState({ icon = 'info', title, children, action }) {
  return (
    <div className="empty">
      <span className="empty-icon">
        <Icon name={icon} size={20} />
      </span>
      <div>
        {title && <p className="empty-title">{title}</p>}
        {children && <p className="empty-text">{children}</p>}
        {action}
      </div>
    </div>
  );
}

export function ErrorState({ title = 'Something went wrong', message, onRetry }) {
  return (
    <div className="empty empty-error" role="alert">
      <span className="empty-icon">
        <Icon name="alert" size={20} />
      </span>
      <div>
        <p className="empty-title">{title}</p>
        {message && <p className="empty-text">{message}</p>}
        {onRetry && (
          <button type="button" className="btn btn-sm" onClick={onRetry}>
            <Icon name="refresh" size={16} />
            Try again
          </button>
        )}
      </div>
    </div>
  );
}

export function FullPageLoader({ label }) {
  return (
    <div className="fullpage">
      <Logo size={36} />
      <div className="fullpage-row">
        <Spinner size="sm" />
        <span>{label}</span>
      </div>
    </div>
  );
}

export function FullPageError({ title, message, onRetry }) {
  return (
    <div className="fullpage">
      <Logo size={36} />
      <div className="fullpage-card">
        <ErrorState title={title} message={message} onRetry={onRetry} />
      </div>
    </div>
  );
}
