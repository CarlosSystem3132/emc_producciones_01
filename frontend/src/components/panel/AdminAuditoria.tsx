/**
 * Auditoría (docs/03 §3.22): solo lectura. Tabla de fecha, usuario, acción,
 * entidad y detalle con filtros por usuario, acción, entidad y fechas, más
 * «Exportar» (CSV de las filas filtradas).
 *
 * La API `/v1/admin/audit` filtra por usuario, acción y entidad; el rango de
 * fechas se aplica sobre las filas cargadas porque el endpoint aún no acepta
 * fechas.
 */

import { useCallback, useEffect, useMemo, useState } from 'react';
import { Download, RefreshCw, ShieldCheck } from 'lucide-react';
import { api, ApiError } from '../../lib/panel/api';

// --- Contratos (backend/app/modules/audit/router.py) -------------------------

interface AuditOut {
  id: string;
  actor_user_id: string | null;
  actor_kind: string;
  action: string;
  entity: string;
  entity_id: string | null;
  diff: Record<string, unknown>;
  created_at: string;
}

interface AuditPage {
  items: AuditOut[];
  next_cursor: string | null;
}

interface UserRow {
  id: string;
  full_name: string;
  role: string;
}

interface UsersPage {
  items: UserRow[];
  next_cursor: string | null;
}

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

function diffText(diff: Record<string, unknown>): string {
  return Object.entries(diff)
    .map(([key, value]) => {
      const text =
        typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean'
          ? String(value)
          : JSON.stringify(value);
      return `${key}: ${text}`;
    })
    .join(' · ');
}

function toCsv(rows: string[][]): string {
  return rows
    .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
    .join('\n');
}

// --- Pantalla ---------------------------------------------------------------

export default function AdminAuditoria() {
  const [rows, setRows] = useState<AuditOut[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [users, setUsers] = useState<UserRow[]>([]);

  const [actor, setActor] = useState('');
  const [action, setAction] = useState('');
  const [entity, setEntity] = useState('');
  const [desde, setDesde] = useState('');
  const [hasta, setHasta] = useState('');

  const load = useCallback(
    async (cursor?: string) => {
      setLoading(true);
      setError('');
      try {
        const query = new URLSearchParams();
        if (actor) query.set('actor_user_id', actor);
        if (action.trim()) query.set('action', action.trim());
        if (entity.trim()) query.set('entity', entity.trim());
        query.set('limit', '50');
        if (cursor) query.set('cursor', cursor);
        const page = await api.get<AuditPage>(`/v1/admin/audit?${query}`);
        setRows((prev) => (cursor ? [...prev, ...page.items] : page.items));
        setNextCursor(page.next_cursor);
      } catch (e) {
        setError(messageOf(e, 'No pudimos cargar la auditoría.'));
        setFieldErrors(fieldsOf(e));
      } finally {
        setLoading(false);
      }
    },
    [actor, action, entity],
  );

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    void api
      .get<UsersPage>('/v1/admin/users?limit=100')
      .then((page) => setUsers(page.items))
      .catch(() => setUsers([]));
  }, []);

  const userNames = useMemo(() => {
    const map = new Map<string, string>();
    for (const user of users) map.set(user.id, user.full_name);
    return map;
  }, [users]);

  /** El filtro de fechas corre sobre las filas cargadas (la API no filtra por fecha). */
  const filtered = useMemo(() => {
    const from = desde ? new Date(`${desde}T00:00:00`).getTime() : null;
    const to = hasta ? new Date(`${hasta}T23:59:59`).getTime() : null;
    return rows.filter((row) => {
      const at = new Date(row.created_at).getTime();
      if (from !== null && !Number.isNaN(at) && at < from) return false;
      if (to !== null && !Number.isNaN(at) && at > to) return false;
      return true;
    });
  }, [rows, desde, hasta]);

  const actionOptions = useMemo(
    () => Array.from(new Set(rows.map((row) => row.action))).sort(),
    [rows],
  );
  const entityOptions = useMemo(
    () => Array.from(new Set(rows.map((row) => row.entity))).sort(),
    [rows],
  );

  function userName(row: AuditOut): string {
    if (row.actor_user_id) return userNames.get(row.actor_user_id) ?? row.actor_user_id;
    return row.actor_kind === 'sistema' ? 'Sistema' : row.actor_kind;
  }

  function exportCsv() {
    const header = ['Fecha', 'Usuario', 'Acción', 'Entidad', 'Detalle'];
    const body = filtered.map((row) => [
      formatDate(row.created_at),
      userName(row),
      row.action,
      row.entity_id ? `${row.entity} (${row.entity_id})` : row.entity,
      diffText(row.diff),
    ]);
    const csv = toCsv([header, ...body]);
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'auditoria.csv';
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Auditoría</h1>
          <p>Registro de acciones del sistema. Solo lectura.</p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-outline-dark" onClick={() => void load()}>
            <RefreshCw size={16} aria-hidden="true" /> Actualizar
          </button>
          <button className="btn btn-primary" onClick={exportCsv}>
            <Download size={16} aria-hidden="true" /> Exportar CSV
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

      <section className="panel-panel">
        <h2>
          <ShieldCheck size={16} aria-hidden="true" /> Eventos ({filtered.length})
        </h2>
        <div className="inner">
          <div className="panel-actions">
            <div className="panel-field">
              <label htmlFor="audit-user">Usuario</label>
              <select id="audit-user" value={actor} onChange={(e) => setActor(e.target.value)}>
                <option value="">Todos los usuarios</option>
                {users.map((user) => (
                  <option key={user.id} value={user.id}>
                    {user.full_name}
                  </option>
                ))}
              </select>
            </div>
            <div className="panel-field">
              <label htmlFor="audit-action">Acción</label>
              <input
                id="audit-action"
                list="audit-action-options"
                value={action}
                placeholder="Todas"
                onChange={(e) => setAction(e.target.value)}
              />
              <datalist id="audit-action-options">
                {actionOptions.map((option) => (
                  <option key={option} value={option} />
                ))}
              </datalist>
            </div>
            <div className="panel-field">
              <label htmlFor="audit-entity">Entidad</label>
              <input
                id="audit-entity"
                list="audit-entity-options"
                value={entity}
                placeholder="Todas"
                onChange={(e) => setEntity(e.target.value)}
              />
              <datalist id="audit-entity-options">
                {entityOptions.map((option) => (
                  <option key={option} value={option} />
                ))}
              </datalist>
            </div>
            <div className="panel-field">
              <label htmlFor="audit-from">Desde</label>
              <input
                id="audit-from"
                type="date"
                value={desde}
                onChange={(e) => setDesde(e.target.value)}
              />
            </div>
            <div className="panel-field">
              <label htmlFor="audit-to">Hasta</label>
              <input
                id="audit-to"
                type="date"
                value={hasta}
                onChange={(e) => setHasta(e.target.value)}
              />
            </div>
          </div>
          <p className="field-hint">
            Los filtros de usuario, acción y entidad se consultan a la API; el rango de fechas se
            aplica sobre las filas cargadas.
          </p>

          {filtered.length === 0 ? (
            <p className="panel-empty">{loading ? 'Cargando…' : 'No hay eventos con estos filtros.'}</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Fecha</th>
                  <th>Usuario</th>
                  <th>Acción</th>
                  <th>Entidad</th>
                  <th>Detalle</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((row) => (
                  <tr key={row.id}>
                    <td>{formatDate(row.created_at)}</td>
                    <td>{userName(row)}</td>
                    <td>{row.action}</td>
                    <td>
                      {row.entity}
                      {row.entity_id ? ` (${row.entity_id.slice(0, 8)}…)` : ''}
                    </td>
                    <td>{diffText(row.diff) || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {nextCursor && (
            <div className="panel-actions">
              <button
                className="btn btn-outline-dark"
                disabled={loading}
                onClick={() => void load(nextCursor)}
              >
                {loading ? 'Cargando…' : 'Cargar más'}
              </button>
            </div>
          )}
        </div>
      </section>
    </>
  );
}
