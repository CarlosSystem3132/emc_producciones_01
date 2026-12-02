/**
 * Chat y preguntas frecuentes (docs/03 §3.18): pestañas «Preguntas frecuentes»
 * (alta, edición, activar/desactivar y «Probar» contra `faq/test`),
 * «Conversaciones» (listado con cursor y transcripción) y «Límites»
 * (ajuste `chat.limits`). «Convertir en lead» no está expuesto por el backend
 * y se omite hasta que exista el endpoint.
 */

import { useCallback, useEffect, useState } from 'react';
import { FlaskConical, ListChecks, MessageSquare, Plus, Save } from 'lucide-react';
import { api, ApiError } from '../../lib/panel/api';

// --- Esquemas del backend (`modules/faq/schemas.py`, `modules/settings`) -----

interface FaqItemOut {
  id: string;
  question: string;
  answer: string;
  keywords: string[];
  language: string;
  active: boolean;
}

interface FaqTestOut {
  matched: FaqItemOut | null;
}

interface ChatMessageOut {
  role: string;
  content: string;
  created_at: string;
}

interface ConversationOut {
  id: string;
  session_id: string;
  lead_id: string | null;
  intent: string;
  status: string;
  created_at: string;
  updated_at: string;
}

interface ConversationDetailOut extends ConversationOut {
  messages: ChatMessageOut[];
}

interface ConversationsPage {
  items: ConversationOut[];
  next_cursor: string | null;
}

interface SettingOut<T> {
  key: string;
  value: T;
}

/** Ajuste `chat.limits` sembrado en `backend/app/seeds/seed.py`. */
interface ChatLimits {
  ip_mensajes: number;
  ip_minutos: number;
  conversacion_mensajes: number | null;
}

const INTENT_LABELS: Record<string, string> = {
  '': '—',
  faq: 'Pregunta frecuente',
  sin_respuesta: 'Sin respuesta',
};

const TABS = [
  { id: 'faq', label: 'Preguntas frecuentes' },
  { id: 'conversaciones', label: 'Conversaciones' },
  { id: 'limites', label: 'Límites' },
] as const;

type TabId = (typeof TABS)[number]['id'];

interface FaqForm {
  question: string;
  answer: string;
  keywords: string;
  language: string;
  active: boolean;
}

const EMPTY_FORM: FaqForm = {
  question: '',
  answer: '',
  keywords: '',
  language: 'es',
  active: true,
};

export default function AdminFaq() {
  const [tab, setTab] = useState<TabId>('faq');

  const [faqs, setFaqs] = useState<FaqItemOut[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FaqForm>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  // `undefined`: sin probar todavía; `null`: sin coincidencia.
  const [testResult, setTestResult] = useState<FaqItemOut | null | undefined>(undefined);

  const [conversations, setConversations] = useState<ConversationOut[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [detail, setDetail] = useState<ConversationDetailOut | null>(null);

  const [limits, setLimits] = useState<ChatLimits | null>(null);
  const [limitsForm, setLimitsForm] = useState({
    ip_mensajes: '',
    ip_minutos: '',
    conversacion_mensajes: '',
  });
  const [limitsDirty, setLimitsDirty] = useState(false);

  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const load = useCallback(async () => {
    try {
      const [faqRows, convPage, limitsOut] = await Promise.all([
        api.get<FaqItemOut[]>('/v1/admin/faq'),
        api.get<ConversationsPage>('/v1/admin/conversations?limit=25'),
        api.get<SettingOut<ChatLimits>>('/v1/admin/settings/chat.limits'),
      ]);
      setFaqs(faqRows);
      setConversations(convPage.items);
      setNextCursor(convPage.next_cursor);
      setLimits(limitsOut.value ?? null);
    } catch {
      setError('No pudimos cargar el chat y las preguntas frecuentes.');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (limits && !limitsDirty) {
      setLimitsForm({
        ip_mensajes: limits.ip_mensajes != null ? String(limits.ip_mensajes) : '',
        ip_minutos: limits.ip_minutos != null ? String(limits.ip_minutos) : '',
        conversacion_mensajes:
          limits.conversacion_mensajes != null ? String(limits.conversacion_mensajes) : '',
      });
    }
  }, [limits, limitsDirty]);

  function startCreate() {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setFieldErrors({});
    setShowForm(true);
    setTestResult(undefined);
  }

  function startEdit(item: FaqItemOut) {
    setEditingId(item.id);
    setForm({
      question: item.question,
      answer: item.answer,
      keywords: item.keywords.join(', '),
      language: item.language,
      active: item.active,
    });
    setFieldErrors({});
    setShowForm(true);
    setTestResult(undefined);
  }

  function handleError(e: unknown, fallback: string) {
    if (e instanceof ApiError && Object.keys(e.fields).length > 0) {
      setFieldErrors(e.fields);
    }
    setError(e instanceof Error ? e.message : fallback);
  }

  async function saveFaq() {
    setSaving(true);
    setError('');
    setFieldErrors({});
    const payload = {
      question: form.question.trim(),
      answer: form.answer.trim(),
      keywords: form.keywords
        .split(',')
        .map((k) => k.trim())
        .filter((k) => k.length > 0),
      language: form.language.trim() || 'es',
      active: form.active,
    };
    try {
      if (editingId) {
        await api.patch<FaqItemOut>(`/v1/admin/faq/${editingId}`, payload);
        setNotice('Pregunta frecuente actualizada.');
      } else {
        await api.post<FaqItemOut>('/v1/admin/faq', payload);
        setNotice('Pregunta frecuente creada.');
      }
      setShowForm(false);
      await load();
    } catch (e) {
      handleError(e, 'No pudimos guardar la pregunta frecuente.');
    } finally {
      setSaving(false);
    }
  }

  async function toggleActive(item: FaqItemOut) {
    setError('');
    try {
      if (item.active) {
        if (!window.confirm(`¿Desactivar la pregunta «${item.question}»? El chat dejará de usarla.`)) {
          return;
        }
        await api.delete<FaqItemOut>(`/v1/admin/faq/${item.id}`);
        setNotice('Pregunta frecuente desactivada.');
      } else {
        await api.patch<FaqItemOut>(`/v1/admin/faq/${item.id}`, { active: true });
        setNotice('Pregunta frecuente activada.');
      }
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos cambiar el estado de la pregunta.');
    }
  }

  async function testFaq() {
    const message = window.prompt('Mensaje de prueba para el chat:', '');
    if (!message || !message.trim()) return;
    setError('');
    try {
      const out = await api.post<FaqTestOut>('/v1/admin/faq/test', { message: message.trim() });
      setTestResult(out.matched);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos probar el mensaje.');
    }
  }

  async function loadMoreConversations() {
    if (!nextCursor) return;
    try {
      const page = await api.get<ConversationsPage>(
        `/v1/admin/conversations?limit=25&cursor=${encodeURIComponent(nextCursor)}`,
      );
      setConversations((rows) => [...rows, ...page.items]);
      setNextCursor(page.next_cursor);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos cargar más conversaciones.');
    }
  }

  async function openConversation(row: ConversationOut) {
    setError('');
    try {
      setDetail(await api.get<ConversationDetailOut>(`/v1/admin/conversations/${row.id}`));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos abrir la conversación.');
    }
  }

  async function saveLimits() {
    setError('');
    const value: ChatLimits = {
      ip_mensajes: Number(limitsForm.ip_mensajes),
      ip_minutos: Number(limitsForm.ip_minutos),
      conversacion_mensajes:
        limitsForm.conversacion_mensajes.trim() === ''
          ? null
          : Number(limitsForm.conversacion_mensajes),
    };
    if (
      !Number.isFinite(value.ip_mensajes) ||
      value.ip_mensajes < 0 ||
      !Number.isFinite(value.ip_minutos) ||
      value.ip_minutos < 0 ||
      (value.conversacion_mensajes !== null &&
        (!Number.isFinite(value.conversacion_mensajes) || value.conversacion_mensajes < 0))
    ) {
      setFieldErrors({ chat_limits: 'Los límites deben ser números mayores o iguales a cero.' });
      return;
    }
    setFieldErrors({});
    try {
      const out = await api.put<SettingOut<ChatLimits>>('/v1/admin/settings/chat.limits', { value });
      setLimits(out.value ?? value);
      setLimitsDirty(false);
      setNotice('Límites del chat guardados.');
    } catch (e) {
      handleError(e, 'No pudimos guardar los límites del chat.');
    }
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Chat y preguntas frecuentes</h1>
          <p>Respuestas del chat público, conversaciones visitantes y límites de uso.</p>
        </div>
        <div className="panel-actions">
          {tab === 'faq' && (
            <>
              <button className="btn btn-dark" onClick={startCreate}>
                <Plus size={16} aria-hidden="true" /> Nueva
              </button>
              <button className="btn btn-outline-dark" onClick={() => void testFaq()}>
                <FlaskConical size={16} aria-hidden="true" /> Probar
              </button>
            </>
          )}
        </div>
      </div>

      <div className="panel-actions" role="tablist" aria-label="Secciones del chat">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            className={`btn ${tab === t.id ? 'btn-dark' : 'btn-outline-dark'}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-notice" role="status">{notice}</p>}

      {tab === 'faq' && (
        <>
          {testResult !== undefined && (
            <section className="panel-panel">
              <h2>
                <FlaskConical size={16} aria-hidden="true" /> Resultado de la prueba
              </h2>
              <div className="inner">
                {testResult === null ? (
                  <p>
                    Sin coincidencia: el chat responderá con el mensaje de respaldo y ofrecerá
                    el formulario de contacto.
                  </p>
                ) : (
                  <>
                    <p>
                      <strong>{testResult.question}</strong>
                    </p>
                    <p>{testResult.answer}</p>
                    <p className="field-hint">
                      Palabras clave: {testResult.keywords.join(', ') || '—'} · idioma:{' '}
                      {testResult.language}
                    </p>
                  </>
                )}
              </div>
            </section>
          )}

          {showForm && (
            <section className="panel-panel">
              <h2>{editingId ? 'Editar pregunta frecuente' : 'Nueva pregunta frecuente'}</h2>
              <div className="inner panel-form-grid">
                <label>
                  Pregunta *
                  <input
                    value={form.question}
                    maxLength={300}
                    onChange={(e) => setForm({ ...form, question: e.target.value })}
                  />
                  {fieldErrors.question && <span className="field-hint">{fieldErrors.question}</span>}
                </label>
                <label>
                  Idioma
                  <input
                    value={form.language}
                    maxLength={10}
                    onChange={(e) => setForm({ ...form, language: e.target.value })}
                  />
                </label>
                <label>
                  Respuesta *
                  <textarea
                    value={form.answer}
                    maxLength={2000}
                    rows={4}
                    onChange={(e) => setForm({ ...form, answer: e.target.value })}
                  />
                  {fieldErrors.answer && <span className="field-hint">{fieldErrors.answer}</span>}
                </label>
                <label>
                  Palabras clave (separadas por coma)
                  <input
                    value={form.keywords}
                    onChange={(e) => setForm({ ...form, keywords: e.target.value })}
                  />
                  {fieldErrors.keywords && <span className="field-hint">{fieldErrors.keywords}</span>}
                </label>
                <label className="panel-filter-check">
                  <input
                    type="checkbox"
                    checked={form.active}
                    onChange={(e) => setForm({ ...form, active: e.target.checked })}
                  />{' '}
                  Activa
                </label>
                <div className="panel-actions">
                  <button
                    className="btn btn-dark"
                    disabled={saving || form.question.trim().length < 3 || !form.answer.trim()}
                    onClick={() => void saveFaq()}
                  >
                    <Save size={16} aria-hidden="true" /> {saving ? 'Guardando…' : 'Guardar'}
                  </button>
                  <button className="btn btn-outline-dark" onClick={() => setShowForm(false)}>
                    Cancelar
                  </button>
                </div>
              </div>
            </section>
          )}

          <section className="panel-panel">
            <h2>
              <ListChecks size={16} aria-hidden="true" /> Preguntas frecuentes ({faqs.length})
            </h2>
            <div className="inner">
              {faqs.length === 0 ? (
                <p className="panel-empty">No hay preguntas frecuentes cargadas.</p>
              ) : (
                <table className="panel-table">
                  <thead>
                    <tr>
                      <th>Pregunta</th>
                      <th>Respuesta</th>
                      <th>Palabras clave</th>
                      <th>Idioma</th>
                      <th>Activa</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {faqs.map((item) => (
                      <tr key={item.id}>
                        <td>{item.question}</td>
                        <td>{item.answer}</td>
                        <td>{item.keywords.join(', ') || '—'}</td>
                        <td>{item.language}</td>
                        <td>
                          <span className={`panel-badge ${item.active ? 'estado-disponible' : ''}`}>
                            {item.active ? 'sí' : 'no'}
                          </span>
                        </td>
                        <td>
                          <div className="panel-actions">
                            <button className="btn btn-outline-dark btn-sm" onClick={() => startEdit(item)}>
                              Editar
                            </button>
                            <button
                              className="btn btn-outline-dark btn-sm"
                              onClick={() => void toggleActive(item)}
                            >
                              {item.active ? 'Desactivar' : 'Activar'}
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </section>
        </>
      )}

      {tab === 'conversaciones' && (
        <>
          {detail && (
            <section className="panel-panel">
              <h2>
                <MessageSquare size={16} aria-hidden="true" /> Transcripción
              </h2>
              <div className="inner">
                <p className="field-hint">
                  Intención: {INTENT_LABELS[detail.intent] ?? detail.intent} · estado:{' '}
                  {detail.status} · sesión: {detail.session_id}
                </p>
                {detail.messages.length === 0 ? (
                  <p className="panel-empty">La conversación no tiene mensajes.</p>
                ) : (
                  <ul className="panel-timeline">
                    {detail.messages.map((m, i) => (
                      <li key={`${m.created_at}-${i}`}>
                        <div className="when">{new Date(m.created_at).toLocaleString('es-BO')}</div>
                        <div className="title">
                          {m.role === 'usuario' ? 'Visitante' : m.role === 'asistente' ? 'Asistente' : m.role}
                        </div>
                        <div className="detail">{m.content}</div>
                      </li>
                    ))}
                  </ul>
                )}
                <div className="panel-actions">
                  <button className="btn btn-outline-dark" onClick={() => setDetail(null)}>
                    Cerrar transcripción
                  </button>
                </div>
              </div>
            </section>
          )}

          <section className="panel-panel">
            <h2>
              <MessageSquare size={16} aria-hidden="true" /> Conversaciones ({conversations.length})
            </h2>
            <div className="inner">
              {conversations.length === 0 ? (
                <p className="panel-empty">Todavía no hay conversaciones del chat.</p>
              ) : (
                <table className="panel-table">
                  <thead>
                    <tr>
                      <th>Fecha</th>
                      <th>Intención</th>
                      <th>Derivada</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {conversations.map((row) => (
                      <tr key={row.id}>
                        <td>{new Date(row.created_at).toLocaleString('es-BO')}</td>
                        <td>{INTENT_LABELS[row.intent] ?? row.intent}</td>
                        <td>
                          <span className={`panel-badge ${row.status === 'derivada' ? 'estado-reservado' : ''}`}>
                            {row.status === 'derivada' ? 'sí' : 'no'}
                          </span>
                        </td>
                        <td>
                          <button className="btn btn-outline-dark btn-sm" onClick={() => void openConversation(row)}>
                            Ver transcripción
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {nextCursor && (
                <div className="panel-actions">
                  <button className="btn btn-outline-dark" onClick={() => void loadMoreConversations()}>
                    Cargar más
                  </button>
                </div>
              )}
            </div>
          </section>
        </>
      )}

      {tab === 'limites' && (
        <section className="panel-panel">
          <h2>
            <MessageSquare size={16} aria-hidden="true" /> Límites del chat
          </h2>
          <div className="inner panel-form-grid">
            <label>
              Mensajes por IP
              <input
                type="number"
                min={0}
                value={limitsForm.ip_mensajes}
                onChange={(e) => {
                  setLimitsDirty(true);
                  setLimitsForm({ ...limitsForm, ip_mensajes: e.target.value });
                }}
              />
            </label>
            <label>
              Ventana por IP (minutos)
              <input
                type="number"
                min={0}
                value={limitsForm.ip_minutos}
                onChange={(e) => {
                  setLimitsDirty(true);
                  setLimitsForm({ ...limitsForm, ip_minutos: e.target.value });
                }}
              />
            </label>
            <label>
              Mensajes por conversación (vacío = sin límite)
              <input
                type="number"
                min={0}
                value={limitsForm.conversacion_mensajes}
                onChange={(e) => {
                  setLimitsDirty(true);
                  setLimitsForm({ ...limitsForm, conversacion_mensajes: e.target.value });
                }}
              />
            </label>
            {fieldErrors.chat_limits && (
              <p className="panel-error" role="alert">{fieldErrors.chat_limits}</p>
            )}
            <div className="panel-actions">
              <button className="btn btn-dark" onClick={() => void saveLimits()}>
                <Save size={16} aria-hidden="true" /> Guardar límites
              </button>
            </div>
            <p className="field-hint">
              El mensaje que usa el chat cuando no puede responder está definido en el backend
              («En este momento no puedo responder, déjanos tus datos y un ejecutivo te
              contactará.») y no es editable desde el panel en esta fase.
            </p>
          </div>
        </section>
      )}
    </>
  );
}
