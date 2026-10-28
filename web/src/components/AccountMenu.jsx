import { useEffect, useRef, useState } from 'react';
import Icon from './Icons.jsx';

export function initialsOf(user) {
  if (user?.initials) return user.initials.slice(0, 2).toUpperCase();
  const parts = String(user?.name || user?.email || '?').trim().split(/\s+/);
  return parts
    .slice(0, 2)
    .map((p) => p[0])
    .join('')
    .toUpperCase();
}

export default function AccountMenu({ user, onAccount, onSignOut }) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef(null);
  const buttonRef = useRef(null);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    menuRef.current?.querySelector('[role="menuitem"]')?.focus();
    const onPointer = (e) => {
      if (!rootRef.current?.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => {
      if (e.key === 'Escape') {
        setOpen(false);
        buttonRef.current?.focus();
      }
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        const items = Array.from(menuRef.current?.querySelectorAll('[role="menuitem"]') || []);
        const index = items.indexOf(document.activeElement);
        const next = e.key === 'ArrowDown' ? index + 1 : index - 1;
        items[(next + items.length) % items.length]?.focus();
        e.preventDefault();
      }
    };
    document.addEventListener('mousedown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const choose = (fn) => {
    setOpen(false);
    fn();
  };

  return (
    <div className="account" ref={rootRef}>
      <button
        ref={buttonRef}
        type="button"
        className="account-btn"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <span className="avatar" aria-hidden="true">
          {initialsOf(user)}
        </span>
        <span className="account-name">{user.name}</span>
        <Icon name="chevronDown" size={16} />
      </button>
      {open && (
        <div className="menu" role="menu" ref={menuRef} aria-label="Account">
          <div className="menu-head">
            <span className="avatar avatar-lg" aria-hidden="true">
              {initialsOf(user)}
            </span>
            <div className="menu-id">
              <div className="menu-name">{user.name}</div>
              <div className="menu-email">{user.email}</div>
            </div>
          </div>
          <button type="button" role="menuitem" className="menu-item" onClick={() => choose(onAccount)}>
            <Icon name="user" size={16} />
            Account
          </button>
          <button type="button" role="menuitem" className="menu-item" onClick={() => choose(onSignOut)}>
            <Icon name="logout" size={16} />
            Sign out
          </button>
        </div>
      )}
    </div>
  );
}
