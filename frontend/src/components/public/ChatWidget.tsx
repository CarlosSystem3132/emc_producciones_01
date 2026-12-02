/**
 * Chat flotante de atención (docs/03 §1.5, AF-09).
 *
 * Capa 1: preguntas frecuentes. Cuando el asistente no sabe, degrada a
 * `accion_ui = abrir_formulario` («Dejar mis datos») para que un ejecutivo
 * continúe. La sesión se conserva en `sessionStorage` y se borra con
 * «Nueva conversación».
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { MessageCircle, RotateCcw, Send, UserPlus, X } from 'lucide-react';
import { ApiError, api } from '../../lib/api';
import type { ChatIn, ChatOut, PublicRubro } from '../../lib/types';
import ShortLeadForm from './ShortLeadForm';

interface Props {
  rubros: PublicRubro[];
}

interface ChatMessage {
  role: 'user' | 'bot';
  text: string;
}

const SESSION_KEY = 'expoinco.chat.session.v1';
const HISTORY_KEY = 'expoinco.chat.history.v1';
const MAX_LENGTH = 500;

/** Sugerencias rápidas de `docs/03` §1.5. */
const QUICK_REPLIES = ['Precios', 'Paquetes', 'Ver plano', 'Hablar con un ejecutivo'];

const WELCOME =
  'Hola, soy el asistente virtual de EXPOINCO 2027. Puedo responder preguntas frecuentes ' +
  'sobre stands, paquetes y el evento. Si necesitas atención personalizada, un ejecutivo puede continuar.';

const NOTICE = 'Respuestas automáticas; la información final la confirma un ejecutivo.';

function loadHistory(): ChatMessage[] {
  // El prerender de Astro corre en el servidor, donde no existe `sessionStorage`.
  if (typeof sessionStorage === 'undefined') return [];
  try {
    const raw = sessionStorage.getItem(HISTORY_KEY);
    return raw ? (JSON.parse(raw) as ChatMessage[]) : [];
  } catch {
    return [];
  }
}

function loadSessionId(): string {
  return typeof sessionStorage === 'undefined' ? '' : (sessionStorage.getItem(SESSION_KEY) ?? '');
}

export default function ChatWidget({ rubros }: Props) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>(loadHistory);
  const [input, setInput] = useState('');
  const [sessionId, setSessionId] = useState(loadSessionId);
  const [typing, setTyping] = useState(false);
  const [leadForm, setLeadForm] = useState(false);
  const [error, setError] = useState('');
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    sessionStorage.setItem(HISTORY_KEY, JSON.stringify(messages.slice(-40)));
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages, typing, leadForm]);

  useEffect(() => {
    if (sessionId) sessionStorage.setItem(SESSION_KEY, sessionId);
  }, [sessionId]);

  const send = useCallback(
    async (text: string) => {
      const message = text.trim().slice(0, MAX_LENGTH);
      if (!message || typing) return;
      setError('');
      setInput('');
      setMessages((prev) => [...prev, { role: 'user', text: message }]);
      setTyping(true);

      try {
        const payload: ChatIn = { session_id: sessionId, message, website: '' };
        const response = await api.post<ChatOut>('/v1/public/chat', payload);
        setSessionId(response.session_id);
        setMessages((prev) => [...prev, { role: 'bot', text: response.respuesta }]);
        if (response.accion_ui === 'abrir_formulario') setLeadForm(true);
        if (response.accion_ui === 'reservar') {
          window.location.hash = 'plano';
          document.getElementById('plano')?.scrollIntoView({ behavior: 'smooth' });
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 429) {
          setError('Demasiados mensajes. Espera un momento e inténtalo de nuevo.');
        } else {
          setError('No pudimos responder ahora. Inténtalo en unos segundos.');
        }
      } finally {
        setTyping(false);
      }
    },
    [sessionId, typing],
  );

  const reset = () => {
    setMessages([]);
    setSessionId('');
    setLeadForm(false);
    setError('');
    sessionStorage.removeItem(SESSION_KEY);
    sessionStorage.removeItem(HISTORY_KEY);
    inputRef.current?.focus();
  };

  return (
    <>
      <button
        type="button"
        className="chat-float"
        aria-expanded={open}
        aria-label={open ? 'Minimizar el chat' : 'Abrir el chat de atención'}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? <X size={24} aria-hidden="true" /> : <MessageCircle size={24} aria-hidden="true" />}
      </button>

      <div className={`chat-panel ${open ? 'open' : ''}`} role="dialog" aria-label="Chat de atención">
        <header className="chat-header">
          <div>
            <strong>Asistente EXPOINCO</strong>
            <span>Respuestas automáticas</span>
          </div>
          <button type="button" className="chat-reset" onClick={reset} aria-label="Nueva conversación">
            <RotateCcw size={16} aria-hidden="true" /> Nueva conversación
          </button>
        </header>

        <div className="chat-messages" ref={listRef} aria-live="polite">
          <div className="chat-msg bot">{WELCOME}</div>
          {messages.map((m, index) => (
            <div className={`chat-msg ${m.role}`} key={`${m.role}-${index}`}>
              {m.text}
            </div>
          ))}
          {typing && <div className="chat-msg bot typing">escribiendo…</div>}
          {error && <div className="chat-msg bot error">{error}</div>}
        </div>

        {leadForm ? (
          <div className="chat-lead">
            <ShortLeadForm
              rubros={rubros}
              mode="chat"
              sessionId={sessionId}
              onCancel={() => setLeadForm(false)}
            />
          </div>
        ) : (
          <>
            <div className="chat-quick">
              {QUICK_REPLIES.map((text) => (
                <button type="button" key={text} onClick={() => send(text)} disabled={typing}>
                  {text}
                </button>
              ))}
              <button type="button" onClick={() => setLeadForm(true)} disabled={typing}>
                <UserPlus size={12} aria-hidden="true" /> Dejar mis datos
              </button>
            </div>

            <form
              className="chat-input"
              onSubmit={(e) => {
                e.preventDefault();
                send(input);
              }}
            >
              <textarea
                ref={inputRef}
                rows={1}
                maxLength={MAX_LENGTH}
                value={input}
                placeholder="Escribe tu consulta…"
                aria-label="Mensaje"
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    send(input);
                  }
                }}
              />
              <button type="submit" className="chat-send" disabled={typing || !input.trim()} aria-label="Enviar">
                <Send size={16} aria-hidden="true" />
              </button>
            </form>
          </>
        )}

        <footer className="chat-notice">{NOTICE}</footer>
      </div>
    </>
  );
}
