/**
 * Asignación (docs/03 §3.9): modo vigente «Equitativa por carga», tabla de
 * carga por ejecutivo, «Reasignar oportunidades» (selección múltiple y destino
 * con motivo obligatorio) y «Redistribuir equitativamente» (confirma), más el
 * historial de asignaciones.
 *
 * La vista y la redistribución salen de `/v1/admin/assignment`; la reasignación
 * manual de cada oportunidad usa `POST /v1/admin/leads/{id}/reassign` (registra
 * `assignment_history` y auditoría en el backend).
 */

import { useCallback, useEffect, useState } from 'react';
import { History, RefreshCw, Shuffle, UserCheck, Users } from 'lucide-react';
import { api, ApiError } from '../../lib/panel/api';

// --- Contratos (backend/app/modules/assignment/router.py y leads) ------------

interface LoadRow {
  user_id: string;
  full_name: string;
  open_leads: number;
  new_without_contact: number;
  companies_without_channel: number;
  accepts_assignments: boolean;
}

interface HistoryRow {
  id: string;
  lead_id: string;
  lead_code: string;
  from_executive: string | null;
  to_executive: string | null;
  reason: string;
  by_user: string | null;
}

interface AssignmentView {
  mode: string;
  load: LoadRow[];
  history: HistoryRow[];
}

interface RedistributeResponse {
  redistributed: number;
}

interface LeadRow {
  id: string;
  code: string;
  company_name: string | null;
  stage: string;
  executive_id: string | null;
  last_activity_at: string;
}

interface LeadsPage {
  items: LeadRow[];
  next_cursor: string | null;
}

interface UserRow {
  id: string;
  full_name: string;
}

interface UsersPage {
  items: UserRow[];
  next_cursor: string | null;
}

// --- Constantes -------------------------------------------------------------

const MODE_LABELS: Record<string, string> = {
  equitativa_por_carga: 'Equitativa por carga',
};

// --- Helpers ----------------------------------------------------------------

function messageOf(e: unknown, fallback: string): string {
  return e instanceof Error ? e.message : fallback;
}

function fieldsOf(e: unknown): Record<string, string> {
  return e instanceof ApiError ? e.fields : {};
}

function formatDate(value: string): string {
  const at = new Date(value);
  return Number.isNaN(at.getTime()) ? value : at.toLocaleString('es-BO');
}

// --- Pantalla ---------------------------------------------------------------

export default function AdminAsignacion() {
  const [view, setView] = useState<AssignmentView | null>(null);
  const [leads, setLeads] = useState<LeadRow[]>([]);
  const [names, setNames] = useState<Map<string, string>>(new Map());
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const [destination, setDestination] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [assignmentView, leadPage, userPage] = await Promise.all([
        api.get<AssignmentView>('/v1/admin/assignment'),
        api.get<LeadsPage>('/v1/admin/leads?open_only=true&limit=100'),
        api.get<UsersPage>('/v1/admin/users?limit=100'),
      ]);
      setView(assignmentView);
      setLeads(leadPage.items);
      const map = new Map<string, string>();
      for (const user of userPage.items) map.set(user.id, user.full_name);
      for (const row of assignmentView.load) map.set(row.user_id, row.full_name);
      setNames(map);
    } catch (e) {
      setError(messageOf(e, 'No pudimos cargar la asignación.'));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function nameOf(id: string | null): string {
    if (!id) return '—';
    return names.get(id) ?? '—';
  }

  function toggleSelected(id: string) {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  /** Reasignación masiva con motivo obligatorio (patrón de ExecPlan). */
  async function onReassign() {
    if (selected.length === 0 || !destination) return;
    const reason = window.prompt('Motivo de la reasignación:', '');
    if (!reason || !reason.trim()) return;
    setBusy(true);
    setError('');
    setFieldErrors({});
    setNotice('');
    let done = 0;
    let failed = 0;
    let firstError = '';
    for (const leadId of selected) {
      try {
        await api.post(`/v1/admin/leads/${leadId}/reassign`, {
          executive_id: destination,
          reason: reason.trim(),
        });
        done += 1;
      } catch (e) {
        failed += 1;
        if (!firstError) firstError = messageOf(e, '');
      }
    }
    setNotice(
      `Oportunidades reasignadas: ${done} de ${selected.length}.` +
        (failed > 0 ? ` No reasignadas: ${failed}${firstError ? ` (${firstError})` : ''}.` : ''),
    );
    setSelected([]);
    setBusy(false);
    await load();
  }

  /** Reparto equitativo de las seleccionadas o de las marcadas para reasignación. */
  async function onRedistribute() {
    const scope =
      selected.length > 0
        ? `las ${selected.length} oportunidades seleccionadas`
        : 'las oportunidades marcadas para reasignación';
    const ok = window.confirm(`¿Redistribuir equitativamente ${scope}?`);
    if (!ok) return;
    setBusy(true);
    setError('');
    setFieldErrors({});
    setNotice('');
    try {
      const body = selected.length > 0 ? { lead_ids: selected } : {};
      const result = await api.post<RedistributeResponse>(
        '/v1/admin/assignment/redistribute',
        body,
      );
      setNotice(`Oportunidades redistribuidas: ${result.redistributed}.`);
      setSelected([]);
      await load();
    } catch (e) {
      setError(messageOf(e, 'No pudimos redistribuir las oportunidades.'));
      setFieldErrors(fieldsOf(e));
    } finally {
      setBusy(false);
    }
  }

  const mode = view ? (MODE_LABELS[view.mode] ?? view.mode) : '';

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Asignación</h1>
          <p>Modo vigente: <strong>{mode || 'cargando…'}</strong>. Carga por ejecutivo, reasignación manual y reparto equitativo.</p>
        </div>
        <div className="panel-actions">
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
      {Object.entries(fieldErrors).length > 0 && (
        <ul className="panel-error" role="alert">
          {Object.entries(fieldErrors).map(([field, message]) => (
            <li key={field}>
              {field}: {message}
            </li>
          ))}
        </ul>
      )}
      {notice && (
        <p className="panel-ok" role="status">
          {notice}
        </p>
      )}

      <section className="panel-panel">
        <h2>
          <Users size={16} aria-hidden="true" /> Carga por ejecutivo
        </h2>
        <div className="inner">
          {!view || view.load.length === 0 ? (
            <p className="panel-empty">No hay ejecutivos registrados.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Ejecutivo</th>
                  <th>Abiertas</th>
                  <th>Nuevas sin contactar</th>
                  <th>Sin contacto</th>
                  <th>Recibe asignaciones</th>
                </tr>
              </thead>
              <tbody>
                {view.load.map((row) => (
                  <tr key={row.user_id}>
                    <td>{row.full_name}</td>
                    <td>{row.open_leads}</td>
                    <td>{row.new_without_contact}</td>
                    <td>{row.companies_without_channel}</td>
                    <td>
                      <span className={`pill ${row.accepts_assignments ? 'disponible' : 'descartado'}`}>
                        {row.accepts_assignments ? 'Sí' : 'No'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="field-hint">
            «Sin contacto» son empresas sin correo, WhatsApp ni teléfono: requieren seguimiento
            manual (docs/03 §4.3).
          </p>
        </div>
      </section>

      <section className="panel-panel">
        <h2>
          <UserCheck size={16} aria-hidden="true" /> Reasignar oportunidades
        </h2>
        <div className="inner">
          <div className="panel-actions">
            <div className="panel-field">
              <label htmlFor="assign-destination">Destino</label>
              <select
                id="assign-destination"
                value={destination}
                onChange={(e) => setDestination(e.target.value)}
              >
                <option value="">Elige un ejecutivo…</option>
                {(view?.load ?? []).map((row) => (
                  <option key={row.user_id} value={row.user_id}>
                    {row.full_name}
                    {row.accepts_assignments ? '' : ' (no recibe asignaciones)'}
                  </option>
                ))}
              </select>
            </div>
            <button
              className="btn btn-primary"
              disabled={busy || selected.length === 0 || !destination}
              onClick={() => void onReassign()}
            >
              Reasignar seleccionadas ({selected.length})
            </button>
            <button
              className="btn btn-outline-dark"
              disabled={busy}
              onClick={() => void onRedistribute()}
            >
              <Shuffle size={16} aria-hidden="true" /> Redistribuir equitativamente
            </button>
          </div>
          <p className="field-hint">
            «Reasignar» exige un motivo y registra el historial. «Redistribuir equitativamente»
            reparte las seleccionadas (o, sin selección, las marcadas para reasignación) entre los
            ejecutivos activos según su carga.
          </p>

          {leads.length === 0 ? (
            <p className="panel-empty">No hay oportunidades abiertas.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th></th>
                  <th>Código</th>
                  <th>Empresa</th>
                  <th>Etapa</th>
                  <th>Ejecutivo</th>
                  <th>Última actividad</th>
                </tr>
              </thead>
              <tbody>
                {leads.map((lead) => (
                  <tr key={lead.id}>
                    <td>
                      <input
                        type="checkbox"
                        className="panel-filter-check"
                        aria-label={`Seleccionar ${lead.code}`}
                        checked={selected.includes(lead.id)}
                        onChange={() => toggleSelected(lead.id)}
                      />
                    </td>
                    <td>{lead.code}</td>
                    <td>{lead.company_name ?? '—'}</td>
                    <td>
                      <span className={`pill ${lead.stage}`}>{lead.stage}</span>
                    </td>
                    <td>{nameOf(lead.executive_id)}</td>
                    <td>{formatDate(lead.last_activity_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>
          <History size={16} aria-hidden="true" /> Historial de asignaciones
        </h2>
        <div className="inner">
          {!view || view.history.length === 0 ? (
            <p className="panel-empty">Aún no hay reasignaciones registradas.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Oportunidad</th>
                  <th>De</th>
                  <th>A</th>
                  <th>Motivo</th>
                  <th>Registrado por</th>
                </tr>
              </thead>
              <tbody>
                {view.history.map((row) => (
                  <tr key={row.id}>
                    <td>{row.lead_code || row.lead_id}</td>
                    <td>{nameOf(row.from_executive)}</td>
                    <td>{nameOf(row.to_executive)}</td>
                    <td>{row.reason || '—'}</td>
                    <td>{nameOf(row.by_user)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="field-hint">
            El historial que expone la API no incluye fecha por registro.
          </p>
        </div>
      </section>
    </>
  );
}
