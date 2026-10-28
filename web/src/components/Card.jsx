export default function Card({ title, subtitle, extra, tone, className = '', children, as: Tag = 'section' }) {
  return (
    <Tag className={`card ${tone ? `card-${tone}` : ''} ${className}`}>
      {(title || extra) && (
        <header className="card-head">
          <div className="card-titles">
            {title && <h3 className="card-title">{title}</h3>}
            {subtitle && <p className="card-sub">{subtitle}</p>}
          </div>
          {extra && <div className="card-extra">{extra}</div>}
        </header>
      )}
      {children}
    </Tag>
  );
}
