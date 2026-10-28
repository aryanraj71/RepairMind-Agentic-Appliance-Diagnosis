import { useEffect, useRef, useState } from 'react';
import { api } from '../api.js';
import Card from './Card.jsx';
import CitedText from './CitedText.jsx';
import Icon from './Icons.jsx';
import { Spinner } from './States.jsx';
import { useToast } from './Toast.jsx';

const GROUNDING = {
  manual: 'From the manual',
  knowledge_base: 'From the knowledge base',
  none: 'Not covered by the sources',
};

export default function ChatBox({ session, onSession }) {
  const notify = useToast();
  const [question, setQuestion] = useState('');
  const [pending, setPending] = useState(null);
  const listRef = useRef(null);
  const chat = session?.chat || [];
  const manual = session?.manual;
  const inUse = manual?.in_use && manual?.candidate;

  useEffect(() => {
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [chat.length, pending]);

  const suggestions = inUse
    ? ['Where is the drain pump filter?', 'How do I clean the filter?', 'What does the error code mean?', 'What is the maximum load?']
    : ['How do I check the door seal safely?', 'Why does an unbalanced load cause vibration?'];

  const send = async (text) => {
    const q = (text ?? question).trim();
    if (!q || pending) return;
    setPending(q);
    setQuestion('');
    try {
      const next = await api.chat(session.id, q);
      if (next) onSession(next);
    } catch (err) {
      if (err.status !== 401) notify(err.message);
      setQuestion(q);
    } finally {
      setPending(null);
    }
  };

  return (
    <Card
      title="Ask the manual"
      subtitle={
        inUse
          ? `Answers come only from ${manual.candidate.title || 'the manual'}, with page numbers.`
          : 'No manual in use — answers come from the generic knowledge base.'
      }
      className="chat"
    >
      {chat.length === 0 && !pending ? (
        <div className="suggestions" aria-label="Suggested questions">
          {suggestions.map((s) => (
            <button key={s} type="button" className="suggestion" onClick={() => send(s)}>
              {s}
            </button>
          ))}
        </div>
      ) : (
        <div className="chat-list" ref={listRef} aria-live="polite">
          {chat.map((m, i) =>
            m.role === 'user' ? (
              <div key={i} className="msg msg-user">
                {m.text}
              </div>
            ) : (
              <div key={i} className="msg msg-assistant">
                <CitedText text={m.text} />
                <div className="msg-meta">
                  <span className={`ground ground-${m.grounded_in || 'none'}`}>
                    <Icon name={m.grounded_in === 'none' ? 'info' : 'book'} size={12} />
                    {GROUNDING[m.grounded_in] || GROUNDING.none}
                  </span>
                  {m.sources?.length > 0 && (
                    <span className="msg-sources">
                      {m.sources.map((s, j) => (
                        <span key={s.ref || j} className="cite" title={s.snippet || s.title}>
                          {s.page != null ? `p. ${s.page}` : s.title}
                        </span>
                      ))}
                    </span>
                  )}
                </div>
              </div>
            ),
          )}
          {pending && (
            <>
              <div className="msg msg-user">{pending}</div>
              <div className="msg msg-assistant msg-pending">
                <Spinner size="sm" />
                Searching {inUse ? 'the manual' : 'the knowledge base'}…
              </div>
            </>
          )}
        </div>
      )}
      <form
        className="chat-form"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <label htmlFor="chat-input" className="sr-only">
          Ask a question
        </label>
        <input
          id="chat-input"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={inUse ? 'Ask about your machine…' : 'Ask a general question…'}
          disabled={!!pending}
          autoComplete="off"
        />
        <button type="submit" className="btn btn-primary btn-icon" disabled={!!pending || !question.trim()} aria-label="Send question">
          <Icon name="send" size={16} />
        </button>
      </form>
    </Card>
  );
}
