import { useEffect, useRef, useState } from 'react';
import { api } from '../api.js';
import { useToast } from './Toast.jsx';
import Card from './Card.jsx';
import Icon from './Icons.jsx';
import StartForm from './StartForm.jsx';
import AgentWorking from './AgentWorking.jsx';
import AgentTrace from './AgentTrace.jsx';
import ManualModal from './ManualModal.jsx';
import ManualBanner from './ManualBanner.jsx';
import QuestionCard from './QuestionCard.jsx';
import CandidatesTable from './CandidatesTable.jsx';
import SymptomsCard from './SymptomsCard.jsx';
import BeliefPanel from './BeliefPanel.jsx';
import VerifierCard from './VerifierCard.jsx';
import EvidenceCard from './EvidenceCard.jsx';
import ChatBox from './ChatBox.jsx';
import GuideView from './GuideView.jsx';
import ReportView from './ReportView.jsx';
import { ErrorState } from './States.jsx';

// Stages where the backend is waiting on the user; anything else means "still working".
const SETTLED = new Set(['manual_decision', 'asking', 'guide', 'done', 'error', 'cancelled']);
const POLL_MS = 800;

function SessionBar({ session, onNew, onBack }) {
  return (
    <div className="session-bar">
      <button
        type="button"
        className="icon-btn session-back"
        onClick={onBack}
        aria-label="Back to brand, model and problem"
        title="Back to brand, model and problem"
      >
        <Icon name="arrowLeft" size={20} />
      </button>
      <div className="session-id">
        <span className="session-device">{session.device?.label || 'Washing machine'}</span>
        {session.description && <span className="session-complaint">“{session.description}”</span>}
      </div>
      <button type="button" className="btn btn-sm" onClick={onNew}>
        <Icon name="plus" size={16} />
        New diagnosis
      </button>
    </div>
  );
}

export default function DiagnoseView({ status, active, onSessionDone }) {
  const notify = useToast();
  const [session, setSession] = useState(null);
  const [pendingForm, setPendingForm] = useState(null);
  const [lastForm, setLastForm] = useState(null);
  const [busy, setBusy] = useState(null);
  const failures = useRef(0);
  const reported = useRef(null);

  // Poll while the backend works (manual agent etc.).
  useEffect(() => {
    if (!session || SETTLED.has(session.stage)) return undefined;
    const id = session.id;
    const timer = setTimeout(async () => {
      try {
        const next = await api.getSession(id);
        failures.current = 0;
        setSession((cur) => (cur && cur.id === id ? next : cur));
      } catch (err) {
        if (err.status === 401) return;
        if (failures.current % 5 === 0) notify(err.message);
        failures.current += 1;
        setSession((cur) => (cur && cur.id === id ? { ...cur } : cur));
      }
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [session, notify]);

  useEffect(() => {
    if (session?.stage === 'done' && reported.current !== session.id) {
      reported.current = session.id;
      onSessionDone?.();
    }
  }, [session, onSessionDone]);

  const start = async (form) => {
    setLastForm(form);
    setPendingForm(form);
    try {
      setSession(await api.createSession(form));
    } catch (err) {
      if (err.status !== 401) notify(err.message);
    } finally {
      setPendingForm(null);
    }
  };

  const act = async (label, call) => {
    if (!session || busy) return;
    setBusy(label);
    try {
      const next = await call(session.id);
      if (next) setSession(next);
    } catch (err) {
      if (err.status !== 401) notify(err.message);
    } finally {
      setBusy(null);
    }
  };

  // Cancel the slow manual search (e.g. a mistyped model) and return to the form,
  // which is pre-filled with what was entered (lastForm).
  const cancel = () => {
    const id = session?.id;
    setSession(null);
    setBusy(null);
    if (id) api.cancelSession(id).catch(() => {});
  };

  const reset = () => {
    setSession(null);
    setBusy(null);
  };

  const retry = () => {
    setSession(null);
    if (lastForm) start(lastForm);
  };

  if (pendingForm && !session) return <AgentWorking pending={pendingForm} status={status} />;
  if (!session) return <StartForm onStart={start} initial={lastForm} status={status} />;

  const stage = session.stage;
  const budget = session.verification?.thresholds?.question_budget ?? 4;
  const bar = <SessionBar session={session} onNew={reset} onBack={cancel} />;

  if (stage === 'error') {
    return (
      <div className="page">
        {bar}
        <Card>
          <ErrorState
            title="The diagnostic session failed"
            message={session.error || 'The server reported an error for this session.'}
            onRetry={lastForm ? retry : undefined}
          />
        </Card>
        <AgentTrace events={session.events} defaultOpen />
      </div>
    );
  }

  if (!SETTLED.has(stage) || stage === 'manual_decision') {
    return (
      <div className="page">
        {bar}
        <AgentWorking session={session} status={status} dim={stage === 'manual_decision'} onCancel={cancel} />
        {stage === 'manual_decision' && (
          <ManualModal
            session={session}
            busy={busy}
            onDecision={(use) =>
              act(use ? 'Loading the manual and starting the diagnosis…' : 'Starting the diagnosis without a manual…', (id) =>
                api.manualDecision(id, use),
              )
            }
            onUpload={(file) => act('Reading and indexing the manual…', (id) => api.manualUpload(id, file))}
            onBack={cancel}
          />
        )}
      </div>
    );
  }

  if (stage === 'guide') {
    const area = session.guide?.area_label;
    return (
      <div className="page">
        {bar}
        <ManualBanner manual={session.manual} />
        <div className="diag-grid">
          <div className="col">
            <div className="inline-alert inline-alert-info">
              <Icon name="info" size={16} />
              <span>
                {area ? `${area[0].toUpperCase()}${area.slice(1)} is` : 'This problem is'} outside RepairMind's diagnostic
                model, so these checks come straight from your manual.
              </span>
            </div>
            <GuideView
              guide={session.guide}
              busy={busy}
              onConfirm={(issue) => act('Opening the checks…', (id) => api.guideConfirm(id, issue))}
              onAnswer={(answer) => act('Saving your answer…', (id) => api.guideAnswer(id, answer))}
            />
          </div>
          <div className="col">
            <ChatBox session={session} onSession={setSession} />
            <AgentTrace events={session.events} />
          </div>
        </div>
      </div>
    );
  }

  if (stage === 'done') {
    return (
      <div className="page">
        {bar}
        <ManualBanner manual={session.manual} />
        <ReportView
          session={session}
          onNew={reset}
          side={
            <>
              <ChatBox session={session} onSession={setSession} />
              <AgentTrace events={session.events} />
            </>
          }
        />
      </div>
    );
  }

  return (
    <div className="page">
      {bar}
      <ManualBanner manual={session.manual} />
      <div className="diag-grid">
        <div className="col">
          <QuestionCard
            question={session.question}
            budget={budget}
            busy={busy}
            active={active}
            onAnswer={(answer) => act('Updating beliefs…', (id) => api.answer(id, answer))}
          />
          <CandidatesTable candidates={session.candidates} />
          <SymptomsCard session={session} />
        </div>
        <div className="col">
          <BeliefPanel session={session} />
          <VerifierCard verification={session.verification} faultNames={session.fault_names} />
          <ChatBox session={session} onSession={setSession} />
          <EvidenceCard retrieval={session.retrieval} />
        </div>
      </div>
      <AgentTrace events={session.events} />
    </div>
  );
}
