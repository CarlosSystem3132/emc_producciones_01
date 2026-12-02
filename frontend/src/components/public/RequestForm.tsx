/**
 * Formulario de solicitud con bloqueo (docs/03 §1.2, AF-01).
 *
 * Envía `POST /v1/public/requests` con `Idempotency-Key` estable por intento de
 * envío: si la red falla y el usuario reintenta, la API devuelve la misma
 * solicitud en lugar de duplicarla. Los errores de negocio se traducen a la
 * acción sugerida de `docs/03` §1.2 (409 → volver al plano; 429 → esperar).
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, Send, ShieldCheck } from 'lucide-react';
import { ApiError, api } from '../../lib/api';
import {
  BOLIVIA_DEPARTMENTS,
  COUNTRIES,
  firstError,
  isBolivia,
  toE164,
  validateRequest,
  type FieldErrors,
} from '../../lib/form';
import type {
  PublicPackage,
  PublicRubro,
  PublicStand,
  RequestIn,
  RequestOut,
} from '../../lib/types';
import { computeTotal, setPackage, type Selection } from '../../lib/selection';
import ConfirmationPanel from './ConfirmationPanel';
import TurnstileWidget from './TurnstileWidget';

interface Props {
  stands: PublicStand[];
  packages: PublicPackage[];
  rubros: PublicRubro[];
  selection: Selection;
  onSelectionChange: (selection: Selection) => void;
  /** Vuelve al plano (enlace «Volver al plano» y tras un 409). */
  onBackToPlan: () => void;
}

const LEGAL_TEXT_URL = '/tratamiento-de-datos';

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
  contact_phone: '',
  comments: '',
  data_consent: false,
};

export default function RequestForm({
  stands,
  packages,
  rubros,
  selection,
  onSelectionChange,
  onBackToPlan,
}: Props) {
  const [form, setForm] = useState(emptyForm);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState('');
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState<RequestOut | null>(null);
  const [turnstileToken, setTurnstileToken] = useState('');
  /** Stands que la API reportó como ya no disponibles (409). */
  const [conflictCodes, setConflictCodes] = useState<string[]>([]);

  // Una sola clave por intento de envío: los reintentos reutilizan la clave.
  const idempotencyKey = useRef<string>(crypto.randomUUID());
  const summaryRef = useRef<HTMLDivElement>(null);

  const total = useMemo(
    () => computeTotal(selection, stands, packages),
    [selection, stands, packages],
  );
  const byId = useMemo(() => new Map(stands.map((s) => [s.id, s])), [stands]);

  const setField = useCallback((name: keyof typeof emptyForm, value: string | boolean) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => {
      if (!prev[name]) return prev;
      const next = { ...prev };
      delete next[name];
      return next;
    });
  }, []);

  // Al cambiar la selección, el formulario queda en un intento nuevo.
  useEffect(() => {
    idempotencyKey.current = crypto.randomUUID();
  }, [selection]);

  useEffect(() => {
    if (formError && summaryRef.current) summaryRef.current.focus();
  }, [formError]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError('');

    const clientErrors = validateRequest({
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

    if (selection.items.length === 0) {
      setFormError('Elige al menos un stand en el plano.');
      return;
    }
    if (total.warnings.length > 0) {
      setFormError(total.warnings[0]);
      return;
    }
    if (Object.keys(clientErrors).length > 0) {
      setErrors(clientErrors);
      setFormError(firstError(clientErrors));
      return;
    }

    setSending(true);
    setConflictCodes([]);
    const payload: RequestIn = {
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
      contact_phone: form.contact_phone.trim(),
      stands: selection.items.map((i) => ({ stand_id: i.standId, package_id: i.packageId })),
      comments: form.comments.trim(),
      data_consent: form.data_consent,
      website: '', // honeypot: siempre vacío
      turnstile_token: turnstileToken,
    };

    try {
      const response = await api.post<RequestOut>(
        '/v1/public/requests',
        payload,
        idempotencyKey.current,
      );
      setResult(response);
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 409) {
          // docs/03 §1.2: volver al plano con el stand marcado. La API responde
          // `errors = { stands: "01" }`: los VALORES son los códigos en conflicto.
          const codes = Object.values(error.fields).filter(Boolean);
          setConflictCodes(codes.length > 0 ? codes : selection.items.map((i) => i.code));
          setFormError('Uno de los stands ya no está disponible. Vuelve al plano para elegir otro.');
        } else if (error.status === 429) {
          setFormError('Demasiados intentos, vuelve a intentar en unos minutos.');
        } else if (Object.keys(error.fields).length > 0) {
          setErrors(error.fields);
          setFormError(error.userMessage);
        } else {
          setFormError(error.userMessage);
        }
      } else {
        setFormError('No pudimos enviar la solicitud. Revisa tu conexión e inténtalo de nuevo.');
      }
    } finally {
      setSending(false);
    }
  };

  if (result) {
    return (
      <ConfirmationPanel
        result={result}
        onBackToPlan={() => {
          setResult(null);
          setForm(emptyForm);
          onBackToPlan();
        }}
      />
    );
  }

  const handlePackageChange = (standId: string, value: string) => {
    onSelectionChange(setPackage(selection, standId, value === 'solo' ? null : value));
  };

  return (
    <form className="req-form" onSubmit={handleSubmit} noValidate>
      <div className="req-form-head">
        <span className="section-tag">Solicitud de reserva</span>
        <h2>Completa tus datos</h2>
        <p>
          Con esta solicitud bloqueamos tus stands por {30} minutos mientras un ejecutivo valida la
          información. No constituye una venta confirmada.
        </p>
      </div>

      {formError && (
        <div className="form-error-summary" role="alert" tabIndex={-1} ref={summaryRef}>
          {formError}
          {conflictCodes.length > 0 && (
            <button type="button" className="btn btn-ghost" onClick={onBackToPlan}>
              <ArrowLeft size={16} aria-hidden="true" /> Volver al plano
            </button>
          )}
        </div>
      )}

      {/* Selección de stands: solo lectura de los stands, con opción de compra. */}
      <fieldset className="req-fieldset">
        <legend>Stands seleccionados ({selection.items.length}/4)</legend>
        {selection.items.length === 0 ? (
          <p className="req-empty">
            Aún no elegiste stands.{' '}
            <button type="button" className="linklike" onClick={onBackToPlan}>
              Ir al plano
            </button>
          </p>
        ) : (
          <div className="req-stands">
            {selection.items.map((item) => {
              const stand = byId.get(item.standId);
              const options = packages.filter((p) => !stand || p.aplica_a === 'ambos' || p.aplica_a === stand.tipo);
              return (
                <div className="req-stand-row" key={item.standId}>
                  <div className="req-stand-info">
                    <strong>Stand {item.code}</strong>
                    <span>
                      {stand ? `${stand.area_m2} m² · ${stand.zona} · ${stand.tipo}` : ''}
                    </span>
                    {conflictCodes.includes(item.code) && (
                      <span className="req-conflict">Ya no está disponible</span>
                    )}
                  </div>
                  <label className="req-stand-option">
                    <span>Opción de compra</span>
                    <select
                      value={item.packageId ?? 'solo'}
                      onChange={(e) => handlePackageChange(item.standId, e.target.value)}
                    >
                      <option value="solo">Solo stand (beneficios estándar)</option>
                      {options.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} · $us {p.price.toLocaleString('es-BO')} ({p.stands_count} stand
                          {p.stands_count === 1 ? '' : 's'})
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
              );
            })}
          </div>
        )}

        {total.lines.length > 0 && (
          <div className="req-total">
            {total.lines.map((line) => (
              <div className="req-total-line" key={line.label}>
                <span>{line.label}</span>
                <span>$us {line.amount.toLocaleString('es-BO')}</span>
              </div>
            ))}
            <div className="req-total-line grand">
              <span>Total referencial</span>
              <span>
                $us {total.total.toLocaleString('es-BO')} {total.moneda}
              </span>
            </div>
          </div>
        )}
        {total.warnings.map((warning) => (
          <p className="field-error" key={warning}>
            {warning}
          </p>
        ))}
      </fieldset>

      {/* Datos de la empresa */}
      <fieldset className="req-fieldset">
        <legend>Empresa</legend>
        <div className="req-grid">
          <Field
            label="Razón social"
            required
            error={errors.legal_name}
            value={form.legal_name}
            onChange={(v) => setField('legal_name', v)}
            maxLength={150}
            autoComplete="organization"
          />
          <Field
            label="NIT"
            value={form.tax_id}
            onChange={(v) => setField('tax_id', v)}
            maxLength={40}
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
            <Field
              label="Departamento o región"
              required
              error={errors.department}
              value={form.department}
              onChange={(v) => setField('department', v)}
              maxLength={80}
            />
          )}

          <Field
            label="Ciudad"
            required
            error={errors.city}
            value={form.city}
            onChange={(v) => setField('city', v)}
            maxLength={80}
            autoComplete="address-level2"
          />
        </div>
      </fieldset>

      {/* Datos del contacto */}
      <fieldset className="req-fieldset">
        <legend>Contacto</legend>
        <div className="req-grid">
          <Field
            label="Nombre del contacto"
            required
            error={errors.contact_name}
            value={form.contact_name}
            onChange={(v) => setField('contact_name', v)}
            maxLength={150}
            autoComplete="name"
          />
          <Field
            label="Cargo"
            required
            error={errors.contact_position}
            value={form.contact_position}
            onChange={(v) => setField('contact_position', v)}
            maxLength={120}
            autoComplete="organization-title"
          />
          <Field
            label="Correo"
            type="email"
            required
            error={errors.contact_email}
            value={form.contact_email}
            onChange={(v) => setField('contact_email', v)}
            maxLength={254}
            autoComplete="email"
          />
          <Field
            label="WhatsApp (con prefijo, ej. +591 71234567)"
            required
            error={errors.contact_whatsapp}
            value={form.contact_whatsapp}
            onChange={(v) => setField('contact_whatsapp', v)}
            maxLength={20}
            autoComplete="tel"
            placeholder="+591 71234567"
          />
          <Field
            label="Teléfono"
            value={form.contact_phone}
            onChange={(v) => setField('contact_phone', v)}
            maxLength={30}
            autoComplete="tel"
          />
        </div>
      </fieldset>

      <fieldset className="req-fieldset">
        <legend>Comentarios</legend>
        <label className="req-field">
          <span>¿Algo que debamos saber? (opcional)</span>
          <textarea
            rows={4}
            maxLength={500}
            value={form.comments}
            onChange={(e) => setField('comments', e.target.value)}
          />
          <span className="field-hint">{form.comments.length}/500</span>
        </label>
      </fieldset>

      {/* Honeypot: invisible para el usuario, visible para los bots. */}
      <div className="hp-field" aria-hidden="true">
        <label htmlFor="website">Website</label>
        <input
          id="website"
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
          Acepto el <a href={LEGAL_TEXT_URL} target="_blank" rel="noopener noreferrer">tratamiento de mis datos</a>{' '}
          para fines de contacto y comercialización del evento. <em>*</em>
        </span>
      </label>
      {errors.data_consent && <span className="field-error">{errors.data_consent}</span>}

      <TurnstileWidget onToken={setTurnstileToken} />

      <div className="req-actions">
        <button type="submit" className="btn btn-primary" disabled={sending || selection.items.length === 0}>
          <Send size={16} aria-hidden="true" />
          {sending ? 'Enviando…' : 'Enviar solicitud'}
        </button>
        <button type="button" className="btn btn-ghost" onClick={onBackToPlan} disabled={sending}>
          <ArrowLeft size={16} aria-hidden="true" /> Volver al plano
        </button>
      </div>

      <p className="req-secure">
        <ShieldCheck size={14} aria-hidden="true" /> Conexión cifrada. No compartimos tus datos con
        terceros.
      </p>
    </form>
  );
}

// --- Campo simple ---------------------------------------------------------------

interface FieldProps {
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

function Field({
  label,
  value,
  onChange,
  error,
  required,
  type = 'text',
  maxLength,
  autoComplete,
  placeholder,
}: FieldProps) {
  const id = `req-${label.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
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
