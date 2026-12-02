/**
 * Configuración (docs/03 §3.21): datos de la empresa (`org.profile`), reglas de
 * reserva (`hold.*`, `alerts.*`), precios y beneficios (`pricing.*`,
 * `stand.basic_benefits`), evento (`/v1/admin/event`), rubros
 * (`/v1/admin/rubros`) y textos legales (`legal.texts`). Las secciones de
 * fases posteriores (cuentas de envío SMTP, respaldos, agentes) se muestran
 * como «No disponible en esta fase».
 */

import { useCallback, useEffect, useState } from 'react';
import {
  Building2,
  CalendarDays,
  Clock4,
  DollarSign,
  Plus,
  Scale,
  Save,
  Tags,
} from 'lucide-react';
import { api, ApiError } from '../../lib/panel/api';

// --- Esquemas del backend (`modules/settings`, `seeds/seed.py`) --------------

interface SettingOut<T> {
  key: string;
  value: T;
}

interface LegalFieldRow {
  campo: string;
  valor: string;
}

/** Ajuste `org.profile` sembrado en `backend/app/seeds/seed.py`. */
interface OrgProfile {
  razon_social: string;
  nit: string;
  correo_envio: string;
  contacto: string;
  direccion: string;
  telefono: string;
  whatsapp: string;
  sitio_url: string;
  datos_legales: LegalFieldRow[];
}

/** Ajuste `legal.texts` sembrado en `backend/app/seeds/seed.py`. */
interface LegalTexts {
  leyenda_constancia: string;
  frase_baja: string;
  aviso_datos: string;
}

interface EventOut {
  id: string;
  name: string;
  event_date: string | null;
  venue: string;
  goals: Record<string, string | number>;
}

interface RubroOut {
  id: string;
  name: string;
  priority: number;
  active: boolean;
}

type SectionId =
  | 'empresa'
  | 'reserva'
  | 'precios'
  | 'evento'
  | 'rubros'
  | 'legales'
  | 'cuentas'
  | 'respaldos'
  | 'agentes';

function numberValue(value: unknown): string {
  return typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
}

function stringValue(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

function parseNumber(raw: string): number | null {
  const trimmed = raw.trim();
  if (trimmed === '') return null;
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : NaN;
}

export default function AdminConfiguracion() {
  const [profile, setProfile] = useState<OrgProfile>({
    razon_social: '',
    nit: '',
    correo_envio: '',
    contacto: '',
    direccion: '',
    telefono: '',
    whatsapp: '',
    sitio_url: '',
    datos_legales: [],
  });
  const [rules, setRules] = useState({
    hold_minutes: '',
    hold_max_stands: '',
    reserved_inactive_days: '',
    new_lead_hours: '',
  });
  const [pricing, setPricing] = useState({
    currency: '',
    base_per_m2: '',
    payment_terms: '',
    proposal_validity: '',
    benefits: '',
  });
  const [legal, setLegal] = useState<LegalTexts>({
    leyenda_constancia: '',
    frase_baja: '',
    aviso_datos: '',
  });
  const [event, setEvent] = useState<{
    name: string;
    event_date: string;
    venue: string;
    goals: LegalFieldRow[];
  }>({ name: '', event_date: '', venue: '', goals: [] });
  const [rubros, setRubros] = useState<RubroOut[]>([]);
  const [rubroForm, setRubroForm] = useState({ name: '', priority: '0', active: true });

  const [saving, setSaving] = useState<SectionId | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const load = useCallback(async () => {
    try {
      const [
        profileOut,
        holdMinutes,
        holdMaxStands,
        reservedDays,
        leadHours,
        currency,
        basePerM2,
        paymentTerms,
        proposalValidity,
        benefits,
        legalOut,
        eventOut,
        rubroRows,
      ] = await Promise.all([
        api.get<SettingOut<Partial<OrgProfile>>>('/v1/admin/settings/org.profile'),
        api.get<SettingOut<number>>('/v1/admin/settings/hold.minutes'),
        api.get<SettingOut<number>>('/v1/admin/settings/hold.max_stands'),
        api.get<SettingOut<number>>('/v1/admin/settings/alerts.reserved_inactive_days'),
        api.get<SettingOut<number>>('/v1/admin/settings/alerts.new_lead_hours'),
        api.get<SettingOut<string>>('/v1/admin/settings/pricing.currency'),
        api.get<SettingOut<number>>('/v1/admin/settings/pricing.base_per_m2'),
        api.get<SettingOut<string>>('/v1/admin/settings/pricing.payment_terms'),
        api.get<SettingOut<string>>('/v1/admin/settings/pricing.proposal_validity'),
        api.get<SettingOut<string[]>>('/v1/admin/settings/stand.basic_benefits'),
        api.get<SettingOut<Partial<LegalTexts>>>('/v1/admin/settings/legal.texts'),
        api.get<EventOut>('/v1/admin/event'),
        api.get<RubroOut[]>('/v1/admin/rubros'),
      ]);

      const p = profileOut.value ?? {};
      setProfile({
        razon_social: p.razon_social ?? '',
        nit: p.nit ?? '',
        correo_envio: p.correo_envio ?? '',
        contacto: p.contacto ?? '',
        direccion: p.direccion ?? '',
        telefono: p.telefono ?? '',
        whatsapp: p.whatsapp ?? '',
        sitio_url: p.sitio_url ?? '',
        datos_legales: (p.datos_legales ?? []).map((row) => ({
          campo: row.campo,
          valor: row.valor,
        })),
      });
      setRules({
        hold_minutes: numberValue(holdMinutes.value),
        hold_max_stands: numberValue(holdMaxStands.value),
        reserved_inactive_days: numberValue(reservedDays.value),
        new_lead_hours: numberValue(leadHours.value),
      });
      setPricing({
        currency: stringValue(currency.value),
        base_per_m2: numberValue(basePerM2.value),
        payment_terms: stringValue(paymentTerms.value),
        proposal_validity: stringValue(proposalValidity.value),
        benefits: (Array.isArray(benefits.value) ? benefits.value : []).join('\n'),
      });
      const l = legalOut.value ?? {};
      setLegal({
        leyenda_constancia: l.leyenda_constancia ?? '',
        frase_baja: l.frase_baja ?? '',
        aviso_datos: l.aviso_datos ?? '',
      });
      setEvent({
        name: eventOut.name,
        event_date: eventOut.event_date ?? '',
        venue: eventOut.venue ?? '',
        goals: Object.entries(eventOut.goals ?? {}).map(([campo, valor]) => ({
          campo,
          valor: String(valor),
        })),
      });
      setRubros(rubroRows);
    } catch {
      setError('No pudimos cargar la configuración.');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function handleError(e: unknown, fallback: string) {
    if (e instanceof ApiError && Object.keys(e.fields).length > 0) {
      setFieldErrors(e.fields);
    }
    setError(e instanceof Error ? e.message : fallback);
  }

  function putSetting(key: string, value: unknown): Promise<unknown> {
    return api.put(`/v1/admin/settings/${key}`, { value });
  }

  async function save(section: SectionId, fn: () => Promise<void>, okMessage: string) {
    setSaving(section);
    setError('');
    setFieldErrors({});
    try {
      await fn();
      setNotice(okMessage);
    } catch (e) {
      handleError(e, 'No pudimos guardar la configuración.');
    } finally {
      setSaving(null);
    }
  }

  async function saveProfile() {
    await putSetting('org.profile', {
      ...profile,
      razon_social: profile.razon_social.trim(),
      nit: profile.nit.trim(),
      correo_envio: profile.correo_envio.trim(),
      contacto: profile.contacto.trim(),
      direccion: profile.direccion.trim(),
      datos_legales: profile.datos_legales.filter((row) => row.campo.trim() !== ''),
    });
  }

  async function saveRules() {
    const values = {
      'hold.minutes': parseNumber(rules.hold_minutes),
      'hold.max_stands': parseNumber(rules.hold_max_stands),
      'alerts.reserved_inactive_days': parseNumber(rules.reserved_inactive_days),
      'alerts.new_lead_hours': parseNumber(rules.new_lead_hours),
    };
    for (const [key, value] of Object.entries(values)) {
      if (value === null || Number.isNaN(value) || value < 0) {
        setFieldErrors({ [key]: 'Ingresa un número mayor o igual a cero.' });
        throw new Error('Revisa los valores de las reglas de reserva.');
      }
    }
    await Promise.all(
      Object.entries(values).map(([key, value]) => putSetting(key, value)),
    );
  }

  async function savePricing() {
    const base = parseNumber(pricing.base_per_m2);
    if (base === null || Number.isNaN(base) || base < 0) {
      setFieldErrors({ 'pricing.base_per_m2': 'Ingresa un precio válido.' });
      throw new Error('Revisa el precio base por m².');
    }
    await Promise.all([
      putSetting('pricing.currency', pricing.currency.trim()),
      putSetting('pricing.base_per_m2', base),
      putSetting('pricing.payment_terms', pricing.payment_terms.trim()),
      putSetting('pricing.proposal_validity', pricing.proposal_validity.trim()),
      putSetting(
        'stand.basic_benefits',
        pricing.benefits
          .split('\n')
          .map((line) => line.trim())
          .filter((line) => line.length > 0),
      ),
    ]);
  }

  async function saveLegal() {
    await putSetting('legal.texts', {
      leyenda_constancia: legal.leyenda_constancia,
      frase_baja: legal.frase_baja,
      aviso_datos: legal.aviso_datos,
    });
  }

  async function saveEvent() {
    const goals: Record<string, string | number> = {};
    for (const row of event.goals) {
      const campo = row.campo.trim();
      if (campo === '') continue;
      const asNumber = parseNumber(row.valor);
      goals[campo] =
        row.valor.trim() !== '' && asNumber !== null && !Number.isNaN(asNumber)
          ? asNumber
          : row.valor.trim();
    }
    await api.put<EventOut>('/v1/admin/event', {
      name: event.name.trim(),
      event_date: event.event_date.trim() === '' ? null : event.event_date.trim(),
      venue: event.venue.trim(),
      goals,
    });
  }

  async function createRubro() {
    setError('');
    setFieldErrors({});
    try {
      await api.post<RubroOut>('/v1/admin/rubros', {
        name: rubroForm.name.trim(),
        priority: parseNumber(rubroForm.priority) ?? 0,
        active: rubroForm.active,
      });
      setRubroForm({ name: '', priority: '0', active: true });
      setNotice('Rubro creado.');
      setRubros(await api.get<RubroOut[]>('/v1/admin/rubros'));
    } catch (e) {
      handleError(e, 'No pudimos crear el rubro.');
    }
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Configuración</h1>
          <p>Datos de la empresa, reglas comerciales, evento, rubros y textos legales.</p>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-notice" role="status">{notice}</p>}

      {/* --- Datos de la empresa ------------------------------------------ */}
      <section className="panel-panel">
        <h2>
          <Building2 size={16} aria-hidden="true" /> Datos de la empresa
        </h2>
        <div className="inner panel-form-grid">
          <label>
            Razón social *
            <input
              value={profile.razon_social}
              onChange={(e) => setProfile({ ...profile, razon_social: e.target.value })}
            />
            {fieldErrors.razon_social && (
              <span className="field-hint">{fieldErrors.razon_social}</span>
            )}
          </label>
          <label>
            NIT *
            <input
              value={profile.nit}
              onChange={(e) => setProfile({ ...profile, nit: e.target.value })}
            />
            {fieldErrors.nit && <span className="field-hint">{fieldErrors.nit}</span>}
          </label>
          <label>
            Correo de envío *
            <input
              type="email"
              value={profile.correo_envio}
              onChange={(e) => setProfile({ ...profile, correo_envio: e.target.value })}
            />
            {fieldErrors.correo_envio && (
              <span className="field-hint">{fieldErrors.correo_envio}</span>
            )}
          </label>
          <label>
            Contacto *
            <input
              value={profile.contacto}
              onChange={(e) => setProfile({ ...profile, contacto: e.target.value })}
            />
            {fieldErrors.contacto && <span className="field-hint">{fieldErrors.contacto}</span>}
          </label>
          <label>
            Dirección *
            <input
              value={profile.direccion}
              onChange={(e) => setProfile({ ...profile, direccion: e.target.value })}
            />
            {fieldErrors.direccion && <span className="field-hint">{fieldErrors.direccion}</span>}
          </label>
          <label>
            Teléfono
            <input
              value={profile.telefono}
              onChange={(e) => setProfile({ ...profile, telefono: e.target.value })}
            />
          </label>
          <label>
            WhatsApp
            <input
              value={profile.whatsapp}
              onChange={(e) => setProfile({ ...profile, whatsapp: e.target.value })}
            />
          </label>
          <label>
            Sitio web
            <input
              value={profile.sitio_url}
              onChange={(e) => setProfile({ ...profile, sitio_url: e.target.value })}
            />
          </label>
          <div>
            <span className="field-hint">Datos legales adicionales (campo y valor)</span>
            {profile.datos_legales.map((row, i) => (
              <div className="panel-actions" key={i}>
                <input
                  placeholder="Campo"
                  value={row.campo}
                  onChange={(e) => {
                    const datos = [...profile.datos_legales];
                    datos[i] = { ...row, campo: e.target.value };
                    setProfile({ ...profile, datos_legales: datos });
                  }}
                />
                <input
                  placeholder="Valor"
                  value={row.valor}
                  onChange={(e) => {
                    const datos = [...profile.datos_legales];
                    datos[i] = { ...row, valor: e.target.value };
                    setProfile({ ...profile, datos_legales: datos });
                  }}
                />
                <button
                  className="btn btn-outline-dark btn-sm"
                  onClick={() =>
                    setProfile({
                      ...profile,
                      datos_legales: profile.datos_legales.filter((_, j) => j !== i),
                    })
                  }
                >
                  Quitar
                </button>
              </div>
            ))}
            <button
              className="btn btn-outline-dark btn-sm"
              onClick={() =>
                setProfile({
                  ...profile,
                  datos_legales: [...profile.datos_legales, { campo: '', valor: '' }],
                })
              }
            >
              <Plus size={14} aria-hidden="true" /> Agregar dato legal
            </button>
          </div>
          <div className="panel-actions">
            <button
              className="btn btn-dark"
              disabled={
                saving === 'empresa' ||
                !profile.razon_social.trim() ||
                !profile.nit.trim() ||
                !profile.correo_envio.trim() ||
                !profile.contacto.trim() ||
                !profile.direccion.trim()
              }
              onClick={() => void save('empresa', saveProfile, 'Datos de la empresa guardados.')}
            >
              <Save size={16} aria-hidden="true" />
              {saving === 'empresa' ? 'Guardando…' : 'Guardar datos de la empresa'}
            </button>
          </div>
        </div>
      </section>

      {/* --- Reglas de reserva -------------------------------------------- */}
      <section className="panel-panel">
        <h2>
          <Clock4 size={16} aria-hidden="true" /> Reglas de reserva
        </h2>
        <div className="inner panel-form-grid">
          <label>
            Duración del bloqueo (minutos)
            <input
              type="number"
              min={0}
              value={rules.hold_minutes}
              onChange={(e) => setRules({ ...rules, hold_minutes: e.target.value })}
            />
            {fieldErrors['hold.minutes'] && (
              <span className="field-hint">{fieldErrors['hold.minutes']}</span>
            )}
          </label>
          <label>
            Máximo de stands por solicitud
            <input
              type="number"
              min={0}
              value={rules.hold_max_stands}
              onChange={(e) => setRules({ ...rules, hold_max_stands: e.target.value })}
            />
            {fieldErrors['hold.max_stands'] && (
              <span className="field-hint">{fieldErrors['hold.max_stands']}</span>
            )}
          </label>
          <label>
            Días de alerta por reserva inactiva
            <input
              type="number"
              min={0}
              value={rules.reserved_inactive_days}
              onChange={(e) => setRules({ ...rules, reserved_inactive_days: e.target.value })}
            />
            {fieldErrors['alerts.reserved_inactive_days'] && (
              <span className="field-hint">{fieldErrors['alerts.reserved_inactive_days']}</span>
            )}
          </label>
          <label>
            Horas de alerta por lead sin contacto
            <input
              type="number"
              min={0}
              value={rules.new_lead_hours}
              onChange={(e) => setRules({ ...rules, new_lead_hours: e.target.value })}
            />
            {fieldErrors['alerts.new_lead_hours'] && (
              <span className="field-hint">{fieldErrors['alerts.new_lead_hours']}</span>
            )}
          </label>
          <div className="panel-actions">
            <button
              className="btn btn-dark"
              disabled={saving === 'reserva'}
              onClick={() => void save('reserva', saveRules, 'Reglas de reserva guardadas.')}
            >
              <Save size={16} aria-hidden="true" />
              {saving === 'reserva' ? 'Guardando…' : 'Guardar reglas de reserva'}
            </button>
          </div>
        </div>
      </section>

      {/* --- Precios y beneficios ----------------------------------------- */}
      <section className="panel-panel">
        <h2>
          <DollarSign size={16} aria-hidden="true" /> Precios y beneficios
        </h2>
        <div className="inner panel-form-grid">
          <label>
            Moneda
            <input
              value={pricing.currency}
              onChange={(e) => setPricing({ ...pricing, currency: e.target.value })}
            />
          </label>
          <label>
            Precio base por m²
            <input
              type="number"
              min={0}
              value={pricing.base_per_m2}
              onChange={(e) => setPricing({ ...pricing, base_per_m2: e.target.value })}
            />
            {fieldErrors['pricing.base_per_m2'] && (
              <span className="field-hint">{fieldErrors['pricing.base_per_m2']}</span>
            )}
          </label>
          <label>
            Forma de pago
            <textarea
              rows={2}
              value={pricing.payment_terms}
              onChange={(e) => setPricing({ ...pricing, payment_terms: e.target.value })}
            />
          </label>
          <label>
            Vigencia de propuestas
            <input
              value={pricing.proposal_validity}
              onChange={(e) => setPricing({ ...pricing, proposal_validity: e.target.value })}
            />
          </label>
          <label>
            Beneficios estándar del stand (uno por línea)
            <textarea
              rows={4}
              value={pricing.benefits}
              onChange={(e) => setPricing({ ...pricing, benefits: e.target.value })}
            />
          </label>
          <div className="panel-actions">
            <button
              className="btn btn-dark"
              disabled={saving === 'precios'}
              onClick={() =>
                void save('precios', savePricing, 'Precios y beneficios guardados.')
              }
            >
              <Save size={16} aria-hidden="true" />
              {saving === 'precios' ? 'Guardando…' : 'Guardar precios y beneficios'}
            </button>
          </div>
        </div>
      </section>

      {/* --- Evento ------------------------------------------------------- */}
      <section className="panel-panel">
        <h2>
          <CalendarDays size={16} aria-hidden="true" /> Evento
        </h2>
        <div className="inner panel-form-grid">
          <label>
            Nombre del evento *
            <input
              value={event.name}
              onChange={(e) => setEvent({ ...event, name: e.target.value })}
            />
            {fieldErrors.name && <span className="field-hint">{fieldErrors.name}</span>}
          </label>
          <label>
            Fecha del evento
            <input
              type="date"
              value={event.event_date}
              onChange={(e) => setEvent({ ...event, event_date: e.target.value })}
            />
          </label>
          <label>
            Lugar
            <input
              value={event.venue}
              onChange={(e) => setEvent({ ...event, venue: e.target.value })}
            />
          </label>
          <div>
            <span className="field-hint">Metas generales (campo y valor)</span>
            {event.goals.map((row, i) => (
              <div className="panel-actions" key={i}>
                <input
                  placeholder="Meta (ej.: ocupacion_stands)"
                  value={row.campo}
                  onChange={(e) => {
                    const goals = [...event.goals];
                    goals[i] = { ...row, campo: e.target.value };
                    setEvent({ ...event, goals });
                  }}
                />
                <input
                  placeholder="Valor"
                  value={row.valor}
                  onChange={(e) => {
                    const goals = [...event.goals];
                    goals[i] = { ...row, valor: e.target.value };
                    setEvent({ ...event, goals });
                  }}
                />
                <button
                  className="btn btn-outline-dark btn-sm"
                  onClick={() =>
                    setEvent({ ...event, goals: event.goals.filter((_, j) => j !== i) })
                  }
                >
                  Quitar
                </button>
              </div>
            ))}
            <button
              className="btn btn-outline-dark btn-sm"
              onClick={() =>
                setEvent({ ...event, goals: [...event.goals, { campo: '', valor: '' }] })
              }
            >
              <Plus size={14} aria-hidden="true" /> Agregar meta
            </button>
          </div>
          <div className="panel-actions">
            <button
              className="btn btn-dark"
              disabled={saving === 'evento' || event.name.trim().length < 2}
              onClick={() => void save('evento', saveEvent, 'Evento actualizado.')}
            >
              <Save size={16} aria-hidden="true" />
              {saving === 'evento' ? 'Guardando…' : 'Guardar evento'}
            </button>
          </div>
        </div>
      </section>

      {/* --- Rubros ------------------------------------------------------- */}
      <section className="panel-panel">
        <h2>
          <Tags size={16} aria-hidden="true" /> Rubros ({rubros.length})
        </h2>
        <div className="inner">
          <div className="panel-form-grid">
            <label>
              Nuevo rubro *
              <input
                value={rubroForm.name}
                onChange={(e) => setRubroForm({ ...rubroForm, name: e.target.value })}
              />
              {fieldErrors.name && <span className="field-hint">{fieldErrors.name}</span>}
            </label>
            <label>
              Prioridad (orden)
              <input
                type="number"
                value={rubroForm.priority}
                onChange={(e) => setRubroForm({ ...rubroForm, priority: e.target.value })}
              />
            </label>
            <label className="panel-filter-check">
              <input
                type="checkbox"
                checked={rubroForm.active}
                onChange={(e) => setRubroForm({ ...rubroForm, active: e.target.checked })}
              />{' '}
              Activo
            </label>
            <div className="panel-actions">
              <button
                className="btn btn-dark"
                disabled={rubroForm.name.trim().length < 2}
                onClick={() => void createRubro()}
              >
                <Plus size={16} aria-hidden="true" /> Crear rubro
              </button>
            </div>
          </div>

          {rubros.length === 0 ? (
            <p className="panel-empty">No hay rubros registrados.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Nombre</th>
                  <th>Prioridad</th>
                  <th>Activo</th>
                </tr>
              </thead>
              <tbody>
                {rubros.map((rubro) => (
                  <tr key={rubro.id}>
                    <td>{rubro.name}</td>
                    <td>{rubro.priority}</td>
                    <td>
                      <span className={`panel-badge ${rubro.active ? 'estado-disponible' : ''}`}>
                        {rubro.active ? 'sí' : 'no'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="field-hint">
            La edición, el reordenamiento y la activación de rubros existentes se habilitan cuando
            el backend exponga su actualización (hoy solo permite crear y listar).
          </p>
        </div>
      </section>

      {/* --- Textos legales ----------------------------------------------- */}
      <section className="panel-panel">
        <h2>
          <Scale size={16} aria-hidden="true" /> Textos legales
        </h2>
        <div className="inner panel-form-grid">
          <label>
            Leyenda de la constancia
            <textarea
              rows={3}
              value={legal.leyenda_constancia}
              onChange={(e) => setLegal({ ...legal, leyenda_constancia: e.target.value })}
            />
          </label>
          <label>
            Frase de baja de las invitaciones
            <textarea
              rows={2}
              value={legal.frase_baja}
              onChange={(e) => setLegal({ ...legal, frase_baja: e.target.value })}
            />
          </label>
          <label>
            Aviso de datos (tratamiento de datos personales)
            <textarea
              rows={3}
              value={legal.aviso_datos}
              onChange={(e) => setLegal({ ...legal, aviso_datos: e.target.value })}
            />
          </label>
          <div className="panel-actions">
            <button
              className="btn btn-dark"
              disabled={saving === 'legales'}
              onClick={() => void save('legales', saveLegal, 'Textos legales guardados.')}
            >
              <Save size={16} aria-hidden="true" />
              {saving === 'legales' ? 'Guardando…' : 'Guardar textos legales'}
            </button>
          </div>
        </div>
      </section>

      {/* --- Secciones de fases posteriores -------------------------------- */}
      <section className="panel-panel">
        <h2>Cuentas de envío</h2>
        <div className="inner">
          <p className="panel-empty">
            No disponible en esta fase: las cuentas SMTP se registran junto con n8n.
          </p>
        </div>
      </section>

      <section className="panel-panel">
        <h2>Respaldos</h2>
        <div className="inner">
          <p className="panel-empty">No disponible en esta fase.</p>
        </div>
      </section>

      <section className="panel-panel">
        <h2>Agentes de IA</h2>
        <div className="inner">
          <p className="panel-empty">No disponible en esta fase.</p>
        </div>
      </section>
    </>
  );
}
