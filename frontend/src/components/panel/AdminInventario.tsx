/**
 * Plano e inventario del administrador (docs/03 §3.10): tabla de stands con
 * filtros por zona/tipo/estado, alta y edición, cambio de estado con motivo,
 * inhabilitar/habilitar, historial de eventos (`stand_events`) y ajuste masivo
 * del precio por m² con vista previa.
 *
 * El listado admin de stands (`StandOut`) no expone empresa ni ejecutivo; las
 * columnas internas se completan con las reservas activas
 * (`/v1/admin/reservations`) y las oportunidades (`/v1/admin/leads`). El plano
 * interactivo (`InteractivePlano.tsx`) no se incrusta porque solo existe en
 * modo público con bandeja de compra; ver informe de la Fase 2.
 */

import { useCallback, useEffect, useMemo, useState } from 'react';
import { DollarSign, History, Pencil, Plus, Power, RefreshCw } from 'lucide-react';
import { ApiError, api } from '../../lib/panel/api';

// --- Contratos de la API (backend/app/modules/stands/schemas.py) -----------

interface ZoneOut {
  id: string;
  name: string;
}

interface StandRow {
  id: string;
  code: string;
  zone_id: string;
  type: string;
  area_m2: string;
  price_per_m2: string;
  currency: string;
  status: string;
  enabled: boolean;
  hold_expires_at: string | null;
  held_by_lead_id: string | null;
  map_ref: Record<string, unknown>;
  notes: string;
}

interface StandEventRow {
  id: string;
  from_status: string | null;
  to_status: string;
  actor_kind: string;
  actor_id: string | null;
  lead_id: string | null;
  reason: string;
  created_at: string;
}

interface PageOut<T> {
  items: T[];
  next_cursor: string | null;
}

/** Fila mínima de reservas para enriquecer empresa y ejecutivo. */
interface ReservationRef {
  id: string;
  stand_id: string;
  lead_id: string;
  executive_id: string;
  status: string;
}

interface LeadRef {
  id: string;
  code: string;
  company_name: string | null;
}

interface ExecutiveRef {
  user: { id: string; full_name: string };
}

// --- Constantes de la pantalla ---------------------------------------------

const TYPES = ['interior', 'exterior'];
const STATUSES = ['disponible', 'bloqueado_temporal', 'reservado', 'vendido'];

const STATUS_LABEL: Record<string, string> = {
  disponible: 'Disponible',
  bloqueado_temporal: 'Bloqueado temporal',
  reservado: 'Reservado',
  vendido: 'Vendido',
};

const TYPE_LABEL: Record<string, string> = {
  interior: 'Interior',
  exterior: 'Exterior',
};

/**
 * Transiciones permitidas al administrador (backend `stands/service.py`
 * `TRANSITION_RULES`, docs/04 §2). El resto lo rechaza la API.
 */
const TRANSITIONS: Record<string, string[]> = {
  disponible: ['reservado', 'vendido'],
  bloqueado_temporal: ['disponible', 'reservado'],
  reservado: ['vendido', 'disponible'],
  vendido: ['disponible'],
};

const PROBLEM_TEXT: Record<string, string> = {
  stand_exists: 'Ya existe un stand con ese código.',
  stand_type_invalid: 'El tipo debe ser interior o exterior.',
  stand_not_found: 'Uno de los stands ya no existe.',
  transition_not_allowed: 'Esa transición de estado no está permitida.',
  stand_has_reservation:
    'El stand tiene una reserva o venta activa: libera o cancela la reserva antes de inhabilitarlo.',
  stand_disabled: 'El stand está inhabilitado.',
  stand_conflict: 'El stand ya no está disponible.',
  zone_not_allowed: 'Las zonas válidas son: este, oeste, norte y sur.',
  zone_exists: 'La zona ya existe.',
};

function errorMessage(e: unknown, fallback: string): string {
  if (e instanceof ApiError) return PROBLEM_TEXT[e.code] ?? e.message ?? fallback;
  return e instanceof Error && e.message ? e.message : fallback;
}

async function fetchAllPages<T>(path: string, maxPages = 5): Promise<T[]> {
  const items: T[] = [];
  let cursor: string | null = null;
  for (let page = 0; page < maxPages; page += 1) {
    const sep = path.includes('?') ? '&' : '?';
    const suffix = cursor ? `${sep}cursor=${encodeURIComponent(cursor)}` : '';
    const out: PageOut<T> = await api.get<PageOut<T>>(`${path}${suffix}`);
    items.push(...out.items);
    cursor = out.next_cursor;
    if (!cursor) break;
  }
  return items;
}

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleString('es-BO') : '—';
}

function FieldError({ message }: { message?: string }) {
  return message ? <span className="panel-error">{message}</span> : null;
}

// --- Formulario de stand ----------------------------------------------------

interface StandForm {
  code: string;
  zone_id: string;
  type: string;
  area_m2: string;
  price_per_m2: string;
  map_ref: string;
  notes: string;
}

const EMPTY_FORM: StandForm = {
  code: '',
  zone_id: '',
  type: 'interior',
  area_m2: '9',
  price_per_m2: '',
  map_ref: '',
  notes: '',
};

// --- Pantalla ---------------------------------------------------------------

export default function AdminInventario() {
  const [zones, setZones] = useState<ZoneOut[]>([]);
  const [stands, setStands] = useState<StandRow[]>([]);
  const [reservations, setReservations] = useState<Map<string, ReservationRef>>(new Map());
  const [leads, setLeads] = useState<Map<string, LeadRef>>(new Map());
  const [executives, setExecutives] = useState<Map<string, string>>(new Map());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [zone, setZone] = useState('');
  const [type, setType] = useState('');
  const [status, setStatus] = useState('');

  const [form, setForm] = useState<StandForm | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  const [eventsFor, setEventsFor] = useState<StandRow | null>(null);
  const [events, setEvents] = useState<StandEventRow[]>([]);

  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [bulkPrice, setBulkPrice] = useState('');
  const [bulkPreview, setBulkPreview] = useState<StandRow[] | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [zoneRows, standRows] = await Promise.all([
        api.get<ZoneOut[]>('/v1/admin/zones'),
        fetchAllPages<StandRow>('/v1/admin/stands?limit=100'),
      ]);
      setZones(zoneRows);
      setStands(standRows);
      // Enriquecimiento opcional (empresa/ejecutivo de la reserva activa).
      try {
        const [resRows, leadRows, execRows] = await Promise.all([
          fetchAllPages<ReservationRef>('/v1/admin/reservations?limit=100', 2),
          fetchAllPages<LeadRef>('/v1/admin/leads?open_only=false&limit=100', 3),
          api.get<ExecutiveRef[]>('/v1/admin/executives'),
        ]);
        const resMap = new Map<string, ReservationRef>();
        for (const r of resRows) {
          if (r.status === 'reservado' || r.status === 'vendido') resMap.set(r.stand_id, r);
        }
        setReservations(resMap);
        setLeads(new Map(leadRows.map((l) => [l.id, l])));
        setExecutives(new Map(execRows.map((x) => [x.user.id, x.user.full_name])));
      } catch {
        // Sin enriquecimiento: la tabla muestra «—» en empresa y ejecutivo.
      }
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cargar el inventario.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const zoneName = useCallback(
    (id: string) => zones.find((z) => z.id === id)?.name ?? '—',
    [zones],
  );

  const filtered = useMemo(
    () =>
      stands.filter(
        (s) =>
          (!zone || s.zone_id === zone) &&
          (!type || s.type === type) &&
          (!status || s.status === status),
      ),
    [stands, zone, type, status],
  );

  // --- Alta y edición ------------------------------------------------------

  function openCreate() {
    setEditingId(null);
    setFieldErrors({});
    setForm({ ...EMPTY_FORM, zone_id: zones[0]?.id ?? '' });
  }

  function openEdit(stand: StandRow) {
    setEditingId(stand.id);
    setFieldErrors({});
    setForm({
      code: stand.code,
      zone_id: stand.zone_id,
      type: stand.type,
      area_m2: String(stand.area_m2),
      price_per_m2: String(stand.price_per_m2),
      map_ref: Object.keys(stand.map_ref).length > 0 ? JSON.stringify(stand.map_ref) : '',
      notes: stand.notes,
    });
  }

  async function saveStand() {
    if (!form) return;
    setFieldErrors({});
    let mapRef: Record<string, unknown> = {};
    if (form.map_ref.trim()) {
      try {
        const parsed: unknown = JSON.parse(form.map_ref);
        if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
          setFieldErrors({ map_ref: 'Debe ser un objeto JSON, por ejemplo {"sector": "Pabellón Central"}.' });
          return;
        }
        mapRef = parsed as Record<string, unknown>;
      } catch {
        setFieldErrors({ map_ref: 'La referencia del plano no es un JSON válido.' });
        return;
      }
    }
    const payload = {
      code: form.code.trim(),
      zone_id: form.zone_id,
      type: form.type,
      area_m2: Number(form.area_m2),
      price_per_m2: Number(form.price_per_m2),
      map_ref: mapRef,
      notes: form.notes,
    };
    const errs: Record<string, string> = {};
    if (!payload.code) errs.code = 'El código es obligatorio.';
    if (!payload.zone_id) errs.zone_id = 'Elige una zona.';
    if (!(payload.area_m2 > 0)) errs.area_m2 = 'El área debe ser mayor que cero.';
    if (!(payload.price_per_m2 > 0)) errs.price_per_m2 = 'El precio debe ser mayor que cero.';
    if (Object.keys(errs).length > 0) {
      setFieldErrors(errs);
      return;
    }
    setSaving(true);
    try {
      if (editingId) {
        await api.patch<StandRow>(`/v1/admin/stands/${editingId}`, payload);
        setNotice(`Stand ${payload.code} actualizado. El precio nuevo no altera lo ya ofrecido.`);
      } else {
        await api.post<StandRow>('/v1/admin/stands', { ...payload, currency: 'USD' });
        setNotice(`Stand ${payload.code} creado.`);
      }
      setForm(null);
      setEditingId(null);
      await load();
    } catch (e) {
      if (e instanceof ApiError) setFieldErrors(e.fields ?? {});
      setError(errorMessage(e, 'No pudimos guardar el stand.'));
    } finally {
      setSaving(false);
    }
  }

  // --- Estados y habilitación ---------------------------------------------

  async function changeStatus(stand: StandRow, to: string) {
    if (!to) return;
    const reason = window.prompt(
      `Motivo para cambiar el stand ${stand.code} a «${STATUS_LABEL[to] ?? to}»:`,
      '',
    );
    if (!reason || !reason.trim()) return;
    if (!window.confirm(`¿Cambiar el stand ${stand.code} a «${STATUS_LABEL[to] ?? to}»?`)) return;
    setError('');
    try {
      await api.post<StandRow>(`/v1/admin/stands/${stand.id}/transition`, {
        to_status: to,
        reason: reason.trim(),
      });
      setNotice(
        `Stand ${stand.code}: ${STATUS_LABEL[stand.status] ?? stand.status} → ${STATUS_LABEL[to] ?? to}.`,
      );
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cambiar el estado del stand.'));
    }
  }

  async function toggleEnabled(stand: StandRow) {
    const disabling = stand.enabled;
    const question = disabling
      ? `¿Inhabilitar el stand ${stand.code}? Saldrá de la venta hasta volver a habilitarlo.`
      : `¿Habilitar el stand ${stand.code} para la venta?`;
    if (!window.confirm(question)) return;
    setError('');
    try {
      await api.post<StandRow>(`/v1/admin/stands/${stand.id}/${disabling ? 'disable' : 'enable'}`);
      setNotice(`Stand ${stand.code} ${disabling ? 'inhabilitado' : 'habilitado'}.`);
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cambiar la habilitación del stand.'));
    }
  }

  // --- Historial -----------------------------------------------------------

  async function showEvents(stand: StandRow) {
    setEventsFor(stand);
    setEvents([]);
    setError('');
    try {
      setEvents(await api.get<StandEventRow[]>(`/v1/admin/stands/${stand.id}/events`));
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cargar el historial del stand.'));
    }
  }

  // --- Ajuste masivo de precio --------------------------------------------

  function toggleSelected(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
    setBulkPreview(null);
  }

  function toggleSelectAll() {
    setSelected((prev) => (prev.size >= filtered.length ? new Set() : new Set(filtered.map((s) => s.id))));
    setBulkPreview(null);
  }

  async function previewBulkPrice() {
    setError('');
    if (!(Number(bulkPrice) > 0)) {
      setError('El precio por m² debe ser mayor que cero.');
      return;
    }
    try {
      setBulkPreview(
        await api.post<StandRow[]>('/v1/admin/stands/bulk-price', {
          stand_ids: [...selected],
          price_per_m2: Number(bulkPrice),
          dry_run: true,
        }),
      );
    } catch (e) {
      setError(errorMessage(e, 'No pudimos calcular la vista previa.'));
    }
  }

  async function applyBulkPrice() {
    if (!bulkPreview) return;
    if (!window.confirm(`¿Aplicar $us ${bulkPrice} por m² a ${bulkPreview.length} stands?`)) return;
    setError('');
    try {
      await api.post<StandRow[]>('/v1/admin/stands/bulk-price', {
        stand_ids: bulkPreview.map((s) => s.id),
        price_per_m2: Number(bulkPrice),
        dry_run: false,
      });
      setNotice(`Precio por m² actualizado en ${bulkPreview.length} stands.`);
      setBulkPreview(null);
      setSelected(new Set());
      setBulkPrice('');
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos aplicar el ajuste de precio.'));
    }
  }

  // --- Render --------------------------------------------------------------

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Plano e inventario</h1>
          <p>Stands de la Expo El Alto 2027: estados, precios y habilitación para la venta.</p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-dark" onClick={openCreate}>
            <Plus size={16} aria-hidden="true" /> Crear stand
          </button>
          <button className="btn btn-outline-dark" onClick={() => void load()}>
            <RefreshCw size={16} aria-hidden="true" /> Actualizar
          </button>
        </div>
      </div>

      {error && (
        <p className="panel-error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="panel-notice" role="status">
          {notice}
        </p>
      )}

      {form && (
        <section className="panel-panel">
          <h2>{editingId ? 'Editar stand' : 'Crear stand'}</h2>
          <div className="inner panel-form-grid">
            <label>
              Código *
              <input value={form.code}
                onChange={(e) => setForm({ ...form, code: e.target.value })} />
              <FieldError message={fieldErrors.code} />
            </label>
            <label>
              Zona *
              <select value={form.zone_id}
                onChange={(e) => setForm({ ...form, zone_id: e.target.value })}>
                <option value="">Elige una zona…</option>
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>{z.name}</option>
                ))}
              </select>
              <FieldError message={fieldErrors.zone_id} />
            </label>
            <label>
              Tipo *
              <select value={form.type}
                onChange={(e) => setForm({ ...form, type: e.target.value })}>
                {TYPES.map((t) => (
                  <option key={t} value={t}>{TYPE_LABEL[t]}</option>
                ))}
              </select>
              <FieldError message={fieldErrors.type} />
            </label>
            <label>
              Área (m²) *
              <input type="number" min="0" step="0.01" value={form.area_m2}
                onChange={(e) => setForm({ ...form, area_m2: e.target.value })} />
              <FieldError message={fieldErrors.area_m2} />
            </label>
            <label>
              Precio por m² ($us) *
              <input type="number" min="0" step="0.01" value={form.price_per_m2}
                onChange={(e) => setForm({ ...form, price_per_m2: e.target.value })} />
              <FieldError message={fieldErrors.price_per_m2} />
            </label>
            <label>
              Referencia del plano (JSON)
              <input value={form.map_ref}
                placeholder='{"sector": "Pabellón Central", "x": 1, "y": 2}'
                onChange={(e) => setForm({ ...form, map_ref: e.target.value })} />
              <FieldError message={fieldErrors.map_ref} />
            </label>
            <label>
              Notas
              <input value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })} />
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark" disabled={saving} onClick={() => void saveStand()}>
                {saving ? 'Guardando…' : 'Guardar'}
              </button>
              <button className="btn btn-outline-dark"
                onClick={() => {
                  setForm(null);
                  setEditingId(null);
                }}>
                Cancelar
              </button>
            </div>
            <p className="panel-empty">
              El precio nuevo no altera los precios ya ofrecidos (quedan congelados en cada
              solicitud, reserva y venta).
            </p>
          </div>
        </section>
      )}

      <section className="panel-panel">
        <h2>
          <DollarSign size={16} aria-hidden="true" /> Ajustar precio por m² (masivo)
        </h2>
        <div className="inner">
          <p>
            Selecciona stands en la tabla y define el nuevo precio. Primero se muestra la vista
            previa; nada cambia hasta confirmar.
          </p>
          <div className="panel-filters">
            <input type="number" min="0" step="0.01" placeholder="Nuevo precio por m² ($us)"
              value={bulkPrice} onChange={(e) => setBulkPrice(e.target.value)}
              aria-label="Nuevo precio por m²" />
            <button className="btn btn-outline-dark btn-sm" disabled={selected.size === 0}
              onClick={() => void previewBulkPrice()}>
              Vista previa ({selected.size} seleccionados)
            </button>
          </div>
          {bulkPreview && (
            <>
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Código</th>
                    <th>Área</th>
                    <th>Precio actual</th>
                    <th>Precio nuevo</th>
                  </tr>
                </thead>
                <tbody>
                  {bulkPreview.map((s) => (
                    <tr key={s.id}>
                      <td>{s.code}</td>
                      <td>{s.area_m2} m²</td>
                      <td>$us {s.price_per_m2}</td>
                      <td>$us {bulkPrice}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="panel-actions">
                <button className="btn btn-dark" onClick={() => void applyBulkPrice()}>
                  Confirmar ajuste
                </button>
                <button className="btn btn-outline-dark" onClick={() => setBulkPreview(null)}>
                  Cancelar
                </button>
              </div>
            </>
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>
          Stands ({filtered.length}
          {filtered.length !== stands.length ? ` de ${stands.length}` : ''})
        </h2>
        <div className="inner">
          <div className="panel-filters">
            <select value={zone} onChange={(e) => setZone(e.target.value)} aria-label="Zona">
              <option value="">Todas las zonas</option>
              {zones.map((z) => (
                <option key={z.id} value={z.id}>{z.name}</option>
              ))}
            </select>
            <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Tipo">
              <option value="">Todos los tipos</option>
              {TYPES.map((t) => (
                <option key={t} value={t}>{TYPE_LABEL[t]}</option>
              ))}
            </select>
            <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Estado">
              <option value="">Todos los estados</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>{STATUS_LABEL[s]}</option>
              ))}
            </select>
          </div>

          {loading ? (
            <p className="panel-empty">Cargando inventario…</p>
          ) : filtered.length === 0 ? (
            <p className="panel-empty">No hay stands con esos filtros.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>
                    <input type="checkbox"
                      checked={filtered.length > 0 && selected.size >= filtered.length}
                      onChange={toggleSelectAll}
                      aria-label="Seleccionar todos" />
                  </th>
                  <th>Código</th>
                  <th>Zona</th>
                  <th>Tipo</th>
                  <th>Área</th>
                  <th>Precio/m²</th>
                  <th>Estado</th>
                  <th>Empresa</th>
                  <th>Ejecutivo</th>
                  <th>Expira en</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((s) => {
                  const res = reservations.get(s.id);
                  const lead = res ? leads.get(res.lead_id) : undefined;
                  return (
                    <tr key={s.id}>
                      <td>
                        <input type="checkbox" checked={selected.has(s.id)}
                          onChange={() => toggleSelected(s.id)}
                          aria-label={`Seleccionar ${s.code}`} />
                      </td>
                      <td>{s.code}</td>
                      <td>{zoneName(s.zone_id)}</td>
                      <td>{TYPE_LABEL[s.type] ?? s.type}</td>
                      <td>{s.area_m2} m²</td>
                      <td>$us {s.price_per_m2}</td>
                      <td>
                        <span className={`panel-badge estado-${s.status}`}>
                          {STATUS_LABEL[s.status] ?? s.status}
                        </span>
                        {!s.enabled && <span className="panel-badge">inhabilitado</span>}
                      </td>
                      <td>{lead?.company_name ?? '—'}</td>
                      <td>{res ? (executives.get(res.executive_id) ?? '—') : '—'}</td>
                      <td>{s.status === 'bloqueado_temporal' ? formatDate(s.hold_expires_at) : '—'}</td>
                      <td>
                        <div className="panel-actions">
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => openEdit(s)}>
                            <Pencil size={14} aria-hidden="true" /> Editar
                          </button>
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => void showEvents(s)}>
                            <History size={14} aria-hidden="true" /> Historial
                          </button>
                          {(TRANSITIONS[s.status] ?? []).length > 0 && (
                            <select value=""
                              onChange={(e) => void changeStatus(s, e.target.value)}
                              aria-label={`Cambiar estado de ${s.code}`}>
                              <option value="">Cambiar estado…</option>
                              {(TRANSITIONS[s.status] ?? []).map((t) => (
                                <option key={t} value={t}>{STATUS_LABEL[t] ?? t}</option>
                              ))}
                            </select>
                          )}
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => void toggleEnabled(s)}>
                            <Power size={14} aria-hidden="true" />
                            {s.enabled ? 'Inhabilitar' : 'Habilitar'}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </section>

      {eventsFor && (
        <section className="panel-panel">
          <h2>
            <History size={16} aria-hidden="true" /> Historial · {eventsFor.code}
          </h2>
          <div className="inner">
            {events.length === 0 ? (
              <p className="panel-empty">Este stand todavía no tiene eventos registrados.</p>
            ) : (
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Desde</th>
                    <th>Hasta</th>
                    <th>Origen</th>
                    <th>Motivo</th>
                  </tr>
                </thead>
                <tbody>
                  {events.map((ev) => (
                    <tr key={ev.id}>
                      <td>{formatDate(ev.created_at)}</td>
                      <td>{ev.from_status ? STATUS_LABEL[ev.from_status] ?? ev.from_status : '—'}</td>
                      <td>{STATUS_LABEL[ev.to_status] ?? ev.to_status}</td>
                      <td>{ev.actor_kind}</td>
                      <td>{ev.reason || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div className="panel-actions">
              <button className="btn btn-outline-dark" onClick={() => setEventsFor(null)}>
                Cerrar
              </button>
            </div>
          </div>
        </section>
      )}
    </>
  );
}
