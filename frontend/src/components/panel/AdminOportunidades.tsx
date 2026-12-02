/**
 * Oportunidades del administrador (docs/03 §3.7): vista de lista y Kanban por
 * etapa, filtros (ejecutivo, etapa, origen, sin actividad, incluir cerradas),
 * fila con código, empresa, stands, paquete, ejecutivo, etapa, última actividad
 * y días sin actividad; acciones «Ver», «Reasignar» y «Cambiar etapa».
 *
 * Contratos usados: `/v1/admin/leads` (GET, con filtros del router),
 * `/v1/admin/leads/{id}` (GET, para hidratar stands/paquete que el listado
 * devuelve vacíos), `/v1/admin/leads/{id}/reassign`,
 * `/v1/admin/leads/{id}/stage`, `/v1/admin/leads/{id}/discard`,
 * `/v1/admin/executives` (selects), `/v1/admin/stands` (códigos de stand) y
 * `/v1/admin/packages` (nombres de paquete).
 */

import { useCallback, useEffect, useState } from 'react';
import { ArrowLeftRight, Columns3, List, Pencil } from 'lucide-react';
import { ApiError, api } from '../../lib/panel/api';

// --- Tipos locales (espejo de backend/app/modules/leads/schemas.py) ----------

interface LeadItemOut {
  id: string;
  stand_id: string;
  package_id: string | null;
  package_group_id: string | null;
  price_snapshot: Record<string, unknown>;
  discount_pct: string;
  discount_reason: string;
}

interface LeadOut {
  id: string;
  code: string;
  company_id: string;
  contact_id: string | null;
  executive_id: string | null;
  stage: string;
  origin: string;
  interest_level: string | null;
  message: string;
  first_contact_at: string | null;
  last_activity_at: string;
  next_action_at: string | null;
  discard_reason: string | null;
  created_at: string;
  company_name: string | null;
  contact_name: string;
  contact_email: string;
  contact_whatsapp: string;
  contact_phone: string;
  items: LeadItemOut[];
}

interface LeadPage {
  items: LeadOut[];
  next_cursor: string | null;
}

interface ExecutiveRow {
  user: { id: string; full_name: string; status: string };
}

interface StandRow {
  id: string;
  code: string;
}

interface PackageRow {
  id: string;
  name: string;
}

interface PageOf<T> {
  items: T[];
  next_cursor: string | null;
}

// Valores literales del backend (models/commercial.py).
const STAGES = [
  'nuevo',
  'contactado',
  'interesado',
  'propuesta_enviada',
  'negociacion',
  'reservado',
  'vendido',
  'descartado',
];
const ORIGINS = ['', 'carga_ejecutivo', 'carga_admin', 'web', 'chat', 'whatsapp', 'campana', 'prospeccion'];
const WITHOUT_ACTIVITY = ['', '3', '7', '14', '30'];

function withQuery(
  path: string,
  params: Record<string, string | number | boolean | null | undefined>,
): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') query.set(key, String(value));
  }
  const suffix = query.toString();
  return suffix ? `${path}?${suffix}` : path;
}

function fmtDate(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString('es-BO') : '—';
}

function daysSince(iso: string): number {
  return Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 86400000));
}

function errorMessage(e: unknown, fallback: string): string {
  return e instanceof ApiError
    ? e.message
    : e instanceof Error
      ? e.message
      : fallback;
}

export default function AdminOportunidades() {
  const [rows, setRows] = useState<LeadOut[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [executives, setExecutives] = useState<ExecutiveRow[]>([]);
  const [standCodes, setStandCodes] = useState<Record<string, string>>({});
  const [packageNames, setPackageNames] = useState<Record<string, string>>({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState<'lista' | 'kanban'>('lista');

  // Filtros (docs/03 §3.7).
  const [executiveId, setExecutiveId] = useState('');
  const [stage, setStage] = useState('');
  const [origin, setOrigin] = useState('');
  const [withoutActivity, setWithoutActivity] = useState('');
  const [includeClosed, setIncludeClosed] = useState(false);

  // Acciones.
  const [reassignLead, setReassignLead] = useState<LeadOut | null>(null);
  const [reassignTarget, setReassignTarget] = useState('');
  const [reassignReason, setReassignReason] = useState('');
  const [stageLead, setStageLead] = useState<LeadOut | null>(null);
  const [stageTarget, setStageTarget] = useState('');
  const [stageReason, setStageReason] = useState('');

  const executiveName = useCallback(
    (id: string | null): string => {
      if (!id) return 'Sin asignar';
      return executives.find((e) => e.user.id === id)?.user.full_name ?? '—';
    },
    [executives],
  );

  const filterParams = useCallback(
    () => ({
      executive_id: executiveId,
      stage,
      origin,
      without_activity_days: withoutActivity,
      open_only: includeClosed ? 'false' : 'true',
    }),
    [executiveId, stage, origin, withoutActivity, includeClosed],
  );

  const load = useCallback(async () => {
    setError('');
    try {
      const page = await api.get<LeadPage>(
        withQuery('/v1/admin/leads', { ...filterParams(), limit: 25 }),
      );
      // El listado devuelve `items` vacíos: se hidrata cada fila con su detalle
      // para mostrar stands y paquete (docs/03 §3.7).
      const detailed = await Promise.all(
        page.items.map((row) =>
          api.get<LeadOut>(`/v1/admin/leads/${row.id}`).catch(() => row),
        ),
      );
      setRows(detailed);
      setNextCursor(page.next_cursor);
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cargar las oportunidades.'));
    }
  }, [filterParams]);

  const loadMore = useCallback(async () => {
    if (!nextCursor) return;
    setBusy(true);
    try {
      const page = await api.get<LeadPage>(
        withQuery('/v1/admin/leads', { ...filterParams(), limit: 25, cursor: nextCursor }),
      );
      const detailed = await Promise.all(
        page.items.map((row) =>
          api.get<LeadOut>(`/v1/admin/leads/${row.id}`).catch(() => row),
        ),
      );
      setRows((prev) => [...prev, ...detailed]);
      setNextCursor(page.next_cursor);
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cargar más oportunidades.'));
    } finally {
      setBusy(false);
    }
  }, [filterParams, nextCursor]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    void api
      .get<ExecutiveRow[]>('/v1/admin/executives')
      .then(setExecutives)
      .catch(() => setExecutives([]));
    void api
      .get<PageOf<StandRow>>('/v1/admin/stands?limit=100')
      .then((page) => {
        const map: Record<string, string> = {};
        for (const stand of page.items) map[stand.id] = stand.code;
        setStandCodes(map);
      })
      .catch(() => setStandCodes({}));
    void api
      .get<PackageRow[]>('/v1/admin/packages')
      .then((packages) => {
        const map: Record<string, string> = {};
        for (const pack of packages) map[pack.id] = pack.name;
        setPackageNames(map);
      })
      .catch(() => setPackageNames({}));
  }, []);

  function standsLabel(lead: LeadOut): string {
    if (lead.items.length === 0) return '—';
    return lead.items
      .map((item) => standCodes[item.stand_id] ?? item.stand_id.slice(0, 8))
      .join(', ');
  }

  function packageLabel(lead: LeadOut): string {
    const packageId = lead.items.find((item) => item.package_id)?.package_id;
    if (!packageId) return '—';
    return packageNames[packageId] ?? packageId.slice(0, 8);
  }

  // --- Acciones de fila -----------------------------------------------------

  async function confirmReassign() {
    if (!reassignLead || !reassignTarget || !reassignReason.trim()) return;
    setBusy(true);
    setError('');
    try {
      await api.post<LeadOut>(`/v1/admin/leads/${reassignLead.id}/reassign`, {
        executive_id: reassignTarget,
        reason: reassignReason.trim(),
      });
      setNotice(`Oportunidad ${reassignLead.code} reasignada.`);
      setReassignLead(null);
      setReassignTarget('');
      setReassignReason('');
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos reasignar la oportunidad.'));
    } finally {
      setBusy(false);
    }
  }

  async function confirmStage() {
    if (!stageLead || !stageTarget || !stageReason.trim()) return;
    if (!window.confirm(`¿Cambiar la etapa de ${stageLead.code} a «${stageTarget}»?`)) return;
    setBusy(true);
    setError('');
    try {
      if (stageTarget === 'descartado') {
        // «Descartado» libera los stands; usa el endpoint dedicado.
        await api.post<LeadOut>(`/v1/admin/leads/${stageLead.id}/discard`, {
          reason: stageReason.trim(),
        });
      } else {
        await api.post<LeadOut>(`/v1/admin/leads/${stageLead.id}/stage`, {
          stage: stageTarget,
          reason: stageReason.trim(),
        });
      }
      setNotice(`Oportunidad ${stageLead.code} ahora está en «${stageTarget}».`);
      setStageLead(null);
      setStageTarget('');
      setStageReason('');
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cambiar la etapa.'));
    } finally {
      setBusy(false);
    }
  }

  function rowActions(lead: LeadOut) {
    return (
      <div className="panel-actions">
        <a className="btn btn-outline-dark btn-sm" href={`/panel/oportunidad?id=${lead.id}`}>
          Ver
        </a>
        <button className="btn btn-outline-dark btn-sm"
          onClick={() => {
            setReassignLead(lead);
            setReassignTarget('');
            setReassignReason('');
          }}>
          <ArrowLeftRight size={14} aria-hidden="true" /> Reasignar
        </button>
        <button className="btn btn-outline-dark btn-sm"
          onClick={() => {
            setStageLead(lead);
            setStageTarget('');
            setStageReason('');
          }}>
          <Pencil size={14} aria-hidden="true" /> Cambiar etapa
        </button>
      </div>
    );
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Oportunidades</h1>
          <p>Embudo completo de la Expo El Alto 2027 en lista o Kanban por etapa.</p>
        </div>
        <div className="panel-actions">
          <button className={`btn ${view === 'lista' ? 'btn-dark' : 'btn-outline-dark'}`}
            onClick={() => setView('lista')}>
            <List size={16} aria-hidden="true" /> Lista
          </button>
          <button className={`btn ${view === 'kanban' ? 'btn-dark' : 'btn-outline-dark'}`}
            onClick={() => setView('kanban')}>
            <Columns3 size={16} aria-hidden="true" /> Kanban
          </button>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-notice" role="status">{notice}</p>}

      <section className="panel-panel">
        <h2>Filtros</h2>
        <div className="inner">
          <div className="panel-filters">
            <select value={executiveId} onChange={(e) => setExecutiveId(e.target.value)}
              aria-label="Ejecutivo">
              <option value="">Todos los ejecutivos</option>
              {executives.map((e) => (
                <option key={e.user.id} value={e.user.id}>{e.user.full_name}</option>
              ))}
            </select>
            <select value={stage} onChange={(e) => setStage(e.target.value)} aria-label="Etapa">
              <option value="">Todas las etapas</option>
              {STAGES.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
            <select value={origin} onChange={(e) => setOrigin(e.target.value)} aria-label="Origen">
              {ORIGINS.map((o) => (
                <option key={o} value={o}>{o || 'Todos los orígenes'}</option>
              ))}
            </select>
            <select value={withoutActivity} aria-label="Sin actividad"
              onChange={(e) => setWithoutActivity(e.target.value)}>
              {WITHOUT_ACTIVITY.map((d) => (
                <option key={d} value={d}>
                  {d ? `Sin actividad hace ${d}+ días` : 'Cualquier actividad'}
                </option>
              ))}
            </select>
            <label className="panel-filter-check">
              <input type="checkbox" checked={includeClosed}
                onChange={(e) => setIncludeClosed(e.target.checked)} />
              Incluir cerradas (vendido/descartado)
            </label>
          </div>
        </div>
      </section>

      {reassignLead && (
        <section className="panel-panel">
          <h2>Reasignar {reassignLead.code} · {reassignLead.company_name ?? '—'}</h2>
          <div className="inner panel-form-grid">
            <label>
              Nuevo ejecutivo *
              <select value={reassignTarget} onChange={(e) => setReassignTarget(e.target.value)}>
                <option value="">Elige un ejecutivo…</option>
                {executives.map((e) => (
                  <option key={e.user.id} value={e.user.id}>{e.user.full_name}</option>
                ))}
              </select>
            </label>
            <label>
              Motivo *
              <input value={reassignReason}
                onChange={(e) => setReassignReason(e.target.value)} />
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark"
                disabled={busy || !reassignTarget || !reassignReason.trim()}
                onClick={() => void confirmReassign()}>
                Confirmar reasignación
              </button>
              <button className="btn btn-outline-dark" onClick={() => setReassignLead(null)}>
                Cancelar
              </button>
            </div>
          </div>
        </section>
      )}

      {stageLead && (
        <section className="panel-panel">
          <h2>Cambiar etapa · {stageLead.code}</h2>
          <div className="inner panel-form-grid">
            <label>
              Nueva etapa *
              <select value={stageTarget} onChange={(e) => setStageTarget(e.target.value)}>
                <option value="">Elige una etapa…</option>
                {STAGES.filter((s) => s !== stageLead.stage).map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </label>
            <label>
              Motivo *
              <input value={stageReason} onChange={(e) => setStageReason(e.target.value)} />
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark"
                disabled={busy || !stageTarget || !stageReason.trim()}
                onClick={() => void confirmStage()}>
                Confirmar cambio
              </button>
              <button className="btn btn-outline-dark" onClick={() => setStageLead(null)}>
                Cancelar
              </button>
            </div>
            <p className="panel-empty">
              «descartado» descarta la oportunidad y libera sus stands.
            </p>
          </div>
        </section>
      )}

      {view === 'lista' ? (
        <section className="panel-panel">
          <h2>Oportunidades ({rows.length})</h2>
          <div className="inner">
            {rows.length === 0 ? (
              <p className="panel-empty">No hay oportunidades con estos filtros.</p>
            ) : (
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Código</th>
                    <th>Empresa</th>
                    <th>Stands</th>
                    <th>Paquete</th>
                    <th>Ejecutivo</th>
                    <th>Etapa</th>
                    <th>Última actividad</th>
                    <th>Días sin actividad</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((lead) => (
                    <tr key={lead.id}>
                      <td>
                        <a href={`/panel/oportunidad?id=${lead.id}`}>{lead.code}</a>
                      </td>
                      <td>{lead.company_name ?? '—'}</td>
                      <td>{standsLabel(lead)}</td>
                      <td>{packageLabel(lead)}</td>
                      <td>{executiveName(lead.executive_id)}</td>
                      <td>
                        <span className={`panel-badge estado-${lead.stage}`}>{lead.stage}</span>
                      </td>
                      <td>{fmtDate(lead.last_activity_at)}</td>
                      <td>{daysSince(lead.last_activity_at)}</td>
                      <td>{rowActions(lead)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {nextCursor && (
              <div className="panel-actions">
                <button className="btn btn-outline-dark" disabled={busy}
                  onClick={() => void loadMore()}>
                  Cargar más
                </button>
              </div>
            )}
          </div>
        </section>
      ) : (
        <section className="panel-panel">
          <h2>Kanban por etapa ({rows.length})</h2>
          <div className="inner panel-cards">
            {STAGES.map((column) => {
              const cards = rows.filter((lead) => lead.stage === column);
              return (
                <div className="panel-card" key={column}>
                  <div className="lbl">
                    {column} ({cards.length})
                  </div>
                  {cards.length === 0 ? (
                    <p className="panel-empty">Sin oportunidades.</p>
                  ) : (
                    cards.map((lead) => (
                      <div key={lead.id}>
                        <a href={`/panel/oportunidad?id=${lead.id}`}>{lead.code}</a>{' '}
                        · {lead.company_name ?? '—'}
                        <br />
                        <small>
                          {executiveName(lead.executive_id)} · {daysSince(lead.last_activity_at)} día(s)
                          sin actividad
                        </small>
                        <div className="panel-actions">
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => {
                              setStageLead(lead);
                              setStageTarget('');
                              setStageReason('');
                            }}>
                            Cambiar etapa
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              );
            })}
          </div>
        </section>
      )}
    </>
  );
}
