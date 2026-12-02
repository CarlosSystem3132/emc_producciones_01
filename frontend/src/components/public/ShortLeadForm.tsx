/**
 * Formulario corto (docs/03 §1.4 y §1.5): botón de WhatsApp (AF-03) y
 * «Dejar mis datos» del chat (AF-09).
 *
 * Los dos orígenes comparten campos y diferieren solo en el endpoint y en que
 * el chat vincula la conversación con `session_id`.
 */

import { useCallback, useRef, useState } from 'react';
import { ArrowLeft, MessageCircle } from 'lucide-react';
import { ApiError, api } from '../../lib/api';
import {
  BOLIVIA_DEPARTMENTS,
  COUNTRIES,
  firstError,
  isBolivia,
  toE164,
  validateShortLead,
  type FieldErrors,
} from '../../lib/form';
import type { PublicRubro, ShortLeadIn, ShortLeadOut } from '../../lib/types';
import TurnstileWidget from './TurnstileWidget';

export type ShortLeadMode = 'whatsapp' | 'chat';

interface Props {
  rubros: PublicRubro[];
  mode: ShortLeadMode;
  /** Sesión del chat cuando `mode = 'chat'`. */
  sessionId?: string;
  /** Mensaje precargado (por ejemplo el texto de la consulta del chat). */
  initialMessage?: string;
  onDone?: (result: ShortLeadOut) => void;
  onCancel?: () => void;
}

const emptyForm = {
  legal_name: '',
  tax_id: '',
  rubro_id: '',
  country: 'Bolivia',
  department: '',
  city: '',
  contact_name: '',
  contact_position: '',
  contact_email: '',
  contact_whatsapp: '',
  message: '',
  data_consent: false,
};

export default function ShortLeadForm({
  rubros,
  mode,
  sessionId = '',
  initialMessage = '',
  onDone,
  onCancel,
}: Props) {
  const [form, setForm] = useState({ ...emptyForm, message: initialMessage });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState('');
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState<ShortLeadOut | null>(null);
  const [turnstileToken, setTurnstileToken] = useState('');
  const summaryRef = useRef<HTMLDivElement>(null);

  const setField = useCallback((name: keyof typeof emptyForm, value: string | boolean) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => {
      if (!prev[name]) return prev;
      const next = { ...prev };
      delete next[name];
      return next;
    });
  }, []);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError('');

    const clientErrors = validateShortLead({
      legal_name: form.legal_name,
      rubro_id: form.rubro_id,
      country: form.country,
      department: form.department,
      city: form.city,
      contact_name: form.contact_name,
      contact_position: form.contact_position,
      contact_email: form.contact_email,
      contact_whatsapp: form.contact_whatsapp,
      data_consent: form.data_consent,
    });
    if (form.message.trim().length < 2) clientErrors.message = 'Escribe tu consulta.';

    if (Object.keys(clientErrors).length > 0) {
      setErrors(clientErrors);
      setFormError(firstError(clientErrors));
      summaryRef.current?.focus();
      return;
    }

    setSending(true);
    const payload: ShortLeadIn = {
      session_id: sessionId,
      legal_name: form.legal_name.trim(),
      tax_id: form.tax_id.trim(),
      rubro_id: form.rubro_id,
      country: form.country,
      department: form.department.trim(),
      city: form.city.trim(),
      contact_name: form.contact_name.trim(),
      contact_position: form.contact_position.trim(),
      contact_email: form.contact_email.trim().toLowerCase(),
      contact_whatsapp: toE164(form.contact_whatsapp),
      message: form.message.trim(),
      data_consent: form.data_consent,
      website: '', // honeypot: siempre vacío
      turnstile_token: turnstileToken,
    };

    try {
      const path = mode === 'chat' ? '/v1/public/chat/lead' : '/v1/public/whatsapp-leads';
      const response = await api.post<ShortLeadOut>(path, payload);
      setResult(response);
      onDone?.(response);
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 429) {
          setFormError('Demasiados intentos, vuelve a intentar en unos minutos.');
        } else if (Object.keys(error.fields).length > 0) {
          setErrors(error.fields);
          setFormError(error.userMessage);
        } else {
          setFormError(error.userMessage);
        }
      } else {
        setFormError('No pudimos enviar tus datos. Revisa tu conexión e inténtalo de nuevo.');
      }
      summaryRef.current?.focus();
    } finally {
      setSending(false);
    }
  };

  // Tras registrarse: abrir wa.me; si el navegador lo bloquea, mostrar el botón.
  const [autoBlocked, setAutoBlocked] = useState(false);
  const openWhatsApp = useCallback((url: string) => {
    const win = window.open(url, '_blank', 'noopener,noreferrer');
    if (!win) setAutoBlocked(true);
  }, []);

  if (result) {
    return (
      <div className="short-lead-result" role="status" aria-live="polite">
        <span className="section-tag">Datos registrados</span>
        <h3>Gracias, {result.ejecutivo ? result.ejecutivo.nombre : 'un ejecutivo'} te contactará</h3>
        <p className="short-lead-code">
          Código de referencia: <strong>{result.codigo}</strong>
        </p>
        {result.enlace_whatsapp ? (
          <>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => openWhatsApp(result.enlace_whatsapp)}
            >
              <MessageCircle size={16} aria-hidden="true" /> Abrir WhatsApp
            </button>
            {autoBlocked && (
              <a
                className="btn btn-outline-dark"
                href={result.enlace_whatsapp}
                target="_blank"
                rel="noopener noreferrer"
              >
                Abrir WhatsApp (nueva pestaña)
              </a>
            )}
          </>
        ) : (
          <p>No pudimos generar el enlace de WhatsApp. Escríbenos desde el botón del sitio.</p>
        )}
        {onCancel && (
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            <ArrowLeft size={16} aria-hidden="true" /> Volver
          </button>
        )}
      </div>
    );
  }

  return (
    <form className="short-lead-form" onSubmit={handleSubmit} noValidate>
      <div className="short-lead-head">
        <span className="section-tag">
          {mode === 'chat' ? 'Dejar mis datos' : 'Consulta por WhatsApp'}
        </span>
        <h3>Completa estos datos</h3>
        <p>Registramos tu consulta y un ejecutivo te escribe por WhatsApp con tu código de referencia.</p>
      </div>

      {formError && (
        <div className="form-error-summary" role="alert" tabIndex={-1} ref={summaryRef}>
          {formError}
        </div>
      )}

      <div className="req-grid">
        <ShortField
          label="Razón social"
          required
          error={errors.legal_name}
          value={form.legal_name}
          onChange={(v) => setField('legal_name', v)}
          maxLength={150}
        />
        <ShortField
          label="Nombre del contacto"
          required
          error={errors.contact_name}
          value={form.contact_name}
          onChange={(v) => setField('contact_name', v)}
          maxLength={150}
          autoComplete="name"
        />
        <ShortField
          label="Cargo"
          required
          error={errors.contact_position}
          value={form.contact_position}
          onChange={(v) => setField('contact_position', v)}
          maxLength={120}
        />
        <ShortField
          label="Correo"
          type="email"
          required
          error={errors.contact_email}
          value={form.contact_email}
          onChange={(v) => setField('contact_email', v)}
          maxLength={254}
          autoComplete="email"
        />
        <ShortField
          label="WhatsApp (con prefijo)"
          required
          error={errors.contact_whatsapp}
          value={form.contact_whatsapp}
          onChange={(v) => setField('contact_whatsapp', v)}
          maxLength={20}
          autoComplete="tel"
          placeholder="+591 71234567"
        />
        <label className="req-field">
          <span>
            País <em>*</em>
          </span>
          <select value={form.country} onChange={(e) => setField('country', e.target.value)}>
            {COUNTRIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
        {isBolivia(form.country) ? (
          <label className="req-field">
            <span>
              Departamento <em>*</em>
            </span>
            <select
              value={form.department}
              onChange={(e) => setField('department', e.target.value)}
              aria-invalid={Boolean(errors.department)}
            >
              <option value="">Elige un departamento</option>
              {BOLIVIA_DEPARTMENTS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
            {errors.department && <span className="field-error">{errors.department}</span>}
          </label>
        ) : (
          <ShortField
            label="Departamento o región"
            required
            error={errors.department}
            value={form.department}
            onChange={(v) => setField('department', v)}
            maxLength={80}
          />
        )}
        <ShortField
          label="Ciudad"
          required
          error={errors.city}
          value={form.city}
          onChange={(v) => setField('city', v)}
          maxLength={80}
          autoComplete="address-level2"
        />
        <label className="req-field">
          <span>
            Rubro <em>*</em>
          </span>
          <select
            value={form.rubro_id}
            onChange={(e) => setField('rubro_id', e.target.value)}
            aria-invalid={Boolean(errors.rubro_id)}
          >
            <option value="">Elige un rubro</option>
            {rubros.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>
          {errors.rubro_id && <span className="field-error">{errors.rubro_id}</span>}
        </label>
      </div>

      <label className="req-field">
        <span>
          Mensaje de consulta <em>*</em>
        </span>
        <textarea
          rows={3}
          maxLength={500}
          value={form.message}
          onChange={(e) => setField('message', e.target.value)}
          aria-invalid={Boolean(errors.message)}
        />
        {errors.message ? (
          <span className="field-error">{errors.message}</span>
        ) : (
          <span className="field-hint">{form.message.length}/500</span>
        )}
      </label>

      <div className="hp-field" aria-hidden="true">
        <label htmlFor={`website-${mode}`}>Website</label>
        <input
          id={`website-${mode}`}
          name="website"
          type="text"
          tabIndex={-1}
          autoComplete="off"
          value=""
          onChange={() => undefined}
        />
      </div>

      <label className="req-consent">
        <input
          type="checkbox"
          checked={form.data_consent}
          onChange={(e) => setField('data_consent', e.target.checked)}
          aria-invalid={Boolean(errors.data_consent)}
        />
        <span>
          Acepto el <a href="/tratamiento-de-datos" target="_blank" rel="noopener noreferrer">tratamiento de mis datos</a>{' '}
          para fines de contacto y comercialización del evento. <em>*</em>
        </span>
      </label>
      {errors.data_consent && <span className="field-error">{errors.data_consent}</span>}

      <TurnstileWidget onToken={setTurnstileToken} />

      <div className="req-actions">
        <button type="submit" className="btn btn-primary" disabled={sending}>
          <MessageCircle size={16} aria-hidden="true" />
          {sending ? 'Enviando…' : 'Continuar a WhatsApp'}
        </button>
        {onCancel && (
          <button type="button" className="btn btn-ghost" onClick={onCancel} disabled={sending}>
            Cancelar
          </button>
        )}
      </div>
    </form>
  );
}

// --- Campo simple ---------------------------------------------------------------

interface ShortFieldProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  required?: boolean;
  type?: string;
  maxLength?: number;
  autoComplete?: string;
  placeholder?: string;
}

function ShortField({
  label,
  value,
  onChange,
  error,
  required,
  type = 'text',
  maxLength,
  autoComplete,
  placeholder,
}: ShortFieldProps) {
  const id = `sl-${label.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  return (
    <label className="req-field" htmlFor={id}>
      <span>
        {label} {required && <em>*</em>}
      </span>
      <input
        id={id}
        type={type}
        value={value}
        maxLength={maxLength}
        autoComplete={autoComplete}
        placeholder={placeholder}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : undefined}
        onChange={(e) => onChange(e.target.value)}
      />
      {error && (
        <span className="field-error" id={`${id}-error`}>
          {error}
        </span>
      )}
    </label>
  );
}
