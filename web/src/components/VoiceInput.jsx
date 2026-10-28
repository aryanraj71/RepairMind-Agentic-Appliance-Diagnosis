import { useEffect, useRef, useState } from 'react';
import { api } from '../api.js';
import Icon from './Icons.jsx';
import { Spinner } from './States.jsx';

const MAX_SECONDS = 90;

function pickMimeType() {
  if (typeof MediaRecorder === 'undefined' || !MediaRecorder.isTypeSupported) return '';
  return ['audio/webm;codecs=opus', 'audio/webm'].find((t) => MediaRecorder.isTypeSupported(t)) || '';
}

const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

function micError(err) {
  const name = err?.name || '';
  if (name === 'NotAllowedError' || name === 'SecurityError') {
    return 'Microphone access was blocked. Allow it in the browser address bar, or type the complaint instead.';
  }
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'No microphone was found on this device.';
  if (name === 'NotReadableError') return 'The microphone is in use by another application.';
  return 'Could not start recording. You can type the complaint instead.';
}

// Records a short voice note, sends it to /api/transcribe and hands the text back
// through onText (the caller appends it - the complaint is never overwritten).
export default function VoiceInput({ onText }) {
  const [state, setState] = useState('idle'); // idle | recording | transcribing
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);

  const supported = typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== 'undefined';

  const releaseMic = () => {
    clearInterval(timerRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
  };

  useEffect(
    () => () => {
      if (recorderRef.current && recorderRef.current.state !== 'inactive') {
        recorderRef.current.onstop = null;
        recorderRef.current.stop();
      }
      releaseMic();
    },
    [],
  );

  const upload = async (blob) => {
    setState('transcribing');
    try {
      const res = await api.transcribe(blob);
      const text = (res?.text || '').trim();
      if (text) {
        onText(text);
        setResult({ model: res.model, language: res.language });
      } else {
        setError('No speech was recognised. Try again a little closer to the microphone.');
      }
    } catch (err) {
      if (err.status === 503) setError('Voice input needs the language model, which is not configured on the server.');
      else if (err.status !== 401) setError(err.message || 'Transcription failed.');
    } finally {
      setState('idle');
    }
  };

  const start = async () => {
    setError(null);
    setResult(null);
    if (!supported) {
      setError('This browser cannot record audio. You can type the complaint instead.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mimeType = pickMimeType();
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = () => {
        releaseMic();
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' });
        if (blob.size < 1000) {
          setState('idle');
          setError('The recording was too short. Speak for a few seconds, then press Stop.');
          return;
        }
        upload(blob);
      };
      recorderRef.current = recorder;
      recorder.start();
      setSeconds(0);
      setState('recording');
      timerRef.current = setInterval(() => {
        setSeconds((s) => {
          if (s + 1 >= MAX_SECONDS && recorder.state === 'recording') recorder.stop();
          return s + 1;
        });
      }, 1000);
    } catch (err) {
      releaseMic();
      setState('idle');
      setError(micError(err));
    }
  };

  const stop = () => {
    if (recorderRef.current && recorderRef.current.state === 'recording') recorderRef.current.stop();
  };

  return (
    <div className="voice">
      {state === 'recording' ? (
        <button type="button" className="btn btn-sm btn-recording" onClick={stop} aria-label={`Stop recording, ${clock(seconds)} recorded`}>
          <span className="rec-dot" aria-hidden="true" />
          Stop · <span className="tnum">{clock(seconds)}</span>
        </button>
      ) : (
        <button type="button" className="btn btn-sm" onClick={start} disabled={state === 'transcribing'}>
          {state === 'transcribing' ? <Spinner size="sm" /> : <Icon name="mic" size={16} />}
          {state === 'transcribing' ? 'Transcribing…' : 'Speak'}
        </button>
      )}
      {error && (
        <p className="voice-note voice-note-error" role="alert">
          <Icon name="alert" size={14} />
          {error}
        </p>
      )}
      {!error && result && (
        <p className="voice-note">
          Transcribed with {result.model || 'speech model'}
          {result.language ? ` · language: ${result.language}` : ''}
        </p>
      )}
    </div>
  );
}
