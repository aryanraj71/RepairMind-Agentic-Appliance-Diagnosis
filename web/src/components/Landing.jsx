import { useEffect, useRef, useState } from 'react';
import AuthScreen from './AuthScreen.jsx';
import Icon, { Logo } from './Icons.jsx';
import Proof from './Proof.jsx';
import { usePrefersReducedMotion, useReveal } from '../hooks.js';

const NAV = [
  ['how', 'How it works'],
  ['proof', 'Proof'],
  ['safety', 'Safety'],
];

const STEPS = [
  ['message', 'Describe it', 'Type, speak or snap the label — any language.', 'LLM → fixed symptom tags'],
  ['book', 'Find the manual', 'It fetches the manual for your exact model.', 'web search + PDF check + page index'],
  ['target', 'Ask the best question', 'One safe check at a time — only useful ones.', 'expected information gain, safety-filtered'],
  ['shield', 'Diagnose, or “not sure”', 'It answers only when the evidence is strong.', 'Bayes + verifier: p ≥ 0.75, margin ≥ 0.30, ≤ 4 questions'],
];

const SAFETY = [
  {
    icon: 'help',
    title: 'Says “not sure” instead of guessing',
    visual: (
      <span className="badge badge-caution">
        <Icon name="alert" size={14} />
        Insufficient evidence
      </span>
    ),
    tech: 'verifier: p ≥ 0.75 and margin ≥ 0.30',
  },
  {
    icon: 'book',
    title: 'Cites the manual page for every step',
    visual: (
      <span className="lp-mini-step">
        Clean the drain pump filter <span className="cite">p. 55</span>
      </span>
    ),
    tech: "retrieval over the model's own PDF",
  },
  {
    icon: 'shield',
    title: 'Never asks you to open the machine',
    visual: (
      <span className="badge badge-danger">
        <Icon name="ban" size={14} />
        Technician only
      </span>
    ),
    tech: 'technician-only checks blocked + LLM output filter',
  },
];

function Section({ id, kicker, title, sub, tech, children }) {
  const [ref, shown] = useReveal();
  return (
    <section id={id} ref={ref} className={`lp-section reveal ${shown ? 'is-visible' : ''}`} aria-labelledby={`${id}-title`}>
      <div className="lp-container">
        <header className="lp-head">
          <p className="kicker">{kicker}</p>
          <h2 id={`${id}-title`} className="lp-title">
            {title}
          </h2>
          {sub && <p className="lp-sub">{sub}</p>}
          {tech && (
            <p className="tech">
              <span className="tech-label">Under the hood</span>
              {tech}
            </p>
          )}
        </header>
        {children}
      </div>
    </section>
  );
}

function LandingBar({ onSignIn, onJump }) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);
  return (
    <header className={`lp-bar ${scrolled ? 'is-scrolled' : ''}`}>
      <div className="lp-container lp-bar-inner">
        <a
          className="brand lp-brand"
          href="#top"
          onClick={(e) => {
            e.preventDefault();
            onJump('top');
          }}
        >
          <Logo size={28} />
          <span className="brand-name">RepairMind</span>
        </a>
        <nav className="lp-nav" aria-label="Sections">
          {NAV.map(([id, label]) => (
            <a
              key={id}
              href={`#${id}`}
              onClick={(e) => {
                e.preventDefault();
                onJump(id);
              }}
            >
              {label}
            </a>
          ))}
        </nav>
        <button type="button" className="btn btn-primary btn-sm" onClick={onSignIn}>
          Sign in
        </button>
      </div>
    </header>
  );
}

export default function Landing({ status, notice, onAuthed }) {
  const authRef = useRef(null);
  const reduced = usePrefersReducedMotion();
  const behavior = reduced ? 'auto' : 'smooth';

  const jump = (id) => {
    if (id === 'top') window.scrollTo({ top: 0, behavior });
    else document.getElementById(id)?.scrollIntoView({ behavior, block: 'start' });
  };
  const signIn = () => authRef.current?.focusEmail();
  const demo = () => authRef.current?.fillDemo();

  return (
    <div className="landing" id="top">
      <LandingBar onSignIn={signIn} onJump={jump} />

      <AuthScreen ref={authRef} notice={notice} onAuthed={onAuthed} />

      <Section
        id="how"
        kicker="How it works"
        title="From a complaint to a verified answer"
        sub="Describe the problem. RepairMind does the detective work."
        tech="LLM reads · Bayesian engine decides · verifier signs off"
      >
        <div className="lp-steps">
          <span className="lp-steps-track" aria-hidden="true">
            <span className="flowloop-dot" />
          </span>
          <ol className="lp-steps-grid">
            {STEPS.map(([icon, title, plain, tech], i) => (
              <li key={title} className="lp-step" style={{ '--i': i }}>
                <span className="flowloop-icon lp-step-icon" aria-hidden="true">
                  <Icon name={icon} size={20} />
                </span>
                <p className="lp-step-title">
                  <span className="lp-step-num tnum">{i + 1}</span>
                  {title}
                </p>
                <p className="lp-step-text">{plain}</p>
                <p className="tech">{tech}</p>
              </li>
            ))}
          </ol>
        </div>
      </Section>

      <Section
        id="proof"
        kicker="Proof"
        title="Fewer questions, honest answers"
        sub="Measured on 1000 simulated cases and 40 written complaints."
        tech="GET /api/evaluation · evaluate.py + evaluate_scenarios.py"
      >
        <Proof />
      </Section>

      <Section
        id="safety"
        kicker="Safety"
        title="Honest by design"
        sub="It would rather say “not sure” than send you the wrong way."
      >
        <div className="lp-safety">
          {SAFETY.map((s) => (
            <div key={s.title} className="lp-card lp-safety-card">
              <span className="lp-safety-icon" aria-hidden="true">
                <Icon name={s.icon} size={20} />
              </span>
              <p className="lp-card-title">{s.title}</p>
              <div className="lp-safety-visual" aria-hidden="true">
                {s.visual}
              </div>
              <p className="tech">{s.tech}</p>
            </div>
          ))}
        </div>
      </Section>

      <div className="lp-container">
        <div className="lp-cta">
          <p className="lp-cta-title">Try it on your machine</p>
          <div className="lp-cta-actions">
            <button type="button" className="btn btn-primary" onClick={signIn}>
              Sign in
            </button>
            <button type="button" className="btn" onClick={demo}>
              <Icon name="user" size={16} />
              Try the demo account
            </button>
          </div>
        </div>
      </div>

      <footer className="lp-footer">
        <div className="lp-container lp-footer-inner">
          <span className="brand">
            <Logo size={20} />
            <span className="lp-footer-name">RepairMind</span>
          </span>
          <span className="lp-footer-note">Diagnostic aid, not a substitute for a certified technician.</span>
          <span className="lp-footer-version tnum">v{status?.version || '1.0'}</span>
        </div>
      </footer>
    </div>
  );
}
