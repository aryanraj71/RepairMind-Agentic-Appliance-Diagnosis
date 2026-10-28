import { useId } from 'react';
import Icon from './Icons.jsx';

// Small (i) button that reveals a one-line hint on hover or keyboard focus.
export default function InfoTip({ text, label = 'More information' }) {
  const id = useId();
  return (
    <span className="infotip">
      <button type="button" className="infotip-btn" aria-label={label} aria-describedby={id}>
        <Icon name="info" size={14} />
      </button>
      <span role="tooltip" id={id} className="infotip-bubble">
        {text}
      </span>
    </span>
  );
}
