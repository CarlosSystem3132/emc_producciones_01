/**
 * Duplicados (docs/03 §3.5): cola de posibles duplicados que decide el
 * administrador. Cada par trae puntaje y señales; la comparación lado a lado
 * muestra lo que expone la API (nombres, puntaje y señales) y las acciones son:
 * vincular al registro existente (opcionalmente con ejecutivo), mantener como
 * distintas, fusionar (confirma) o dejar en revisión.
 *
 * La resolución es por par (`POST /v1/admin/duplicates/{id}/resolve`); la API no
 * tiene operación masiva, así que la acción masiva se ejecuta en secuencia.
 */

import { Fragment, useCallback, useEffect, useState } from 'react';
import { Clock, GitMerge, Layers, Link2, RefreshCw, Split } from 'lucide-react';
import { api, ApiError } from '../../lib/panel/api';

// --- Contratos (backend/app/modules/duplicates/router.py) --------------------

type ResolveAction = 'vincular' | 'distinto' | 'fusionar' | 'revision';

interface DuplicateOut {
  id: string;
  company_a: string;
  company_b: string;
  company_a_name: string;
  company_b_name: string;
  score: string;
  signals: Record<string, unknown>;
  status: string;
}

interface DuplicatesPage {
  items: DuplicateOut[];
  next_cursor: string | null;
}

interface ResolveRequest {
  action: ResolveAction;
  link_to_loader?: string | null;
}

interface ResolveResponse {
  id: string;
  status: string;
}

interface ExecutiveUserOut {
  user: { id: string; full_name: string; status: string };
}

// --- Constantes -------------------------------------------------------------

const SIGNAL_LABELS: Record<string, string> = {
  nombre_exacto: 'Nombre exacto',
  nombre_similar: 'Nombre similar',
  nit: 'NIT',
  correo: 'Correo',
  telefono: 'Teléfono',
};

const STATUS_OPTIONS: Array<{ value: string; label: string }> = [
  { value: 'pendiente', label: 'Pendientes' },
  { value: '', label: 'Todos los estados' },
  { value: 'vinculado', label: 'Vinculados' },
  { value: 'distinto', label: 'Distintos' },
  { value: 'fusionado', label: 'Fusionados' },
];

const STATUS_PILL: Record<string, string> = {
  pendiente: 'pill bloqueado_temporal',
  vinculado: 'pill reservado',
  distinto: 'pill descartado',
  fusionado: 'pill disponible',
};

const STATUS_LABELS: Record<string, string> = {
  pendiente: 'Pendiente',
  vinculado: 'Vinculado',
  distinto: 'Distinto',
  fusionado: 'Fusionado',
};

// --- Helpers ----------------------------------------------------------------

function messageOf(e: unknown, fallback: string): string {
  return e instanceof Error ? e.message : fallback;
}

function fieldsOf(e: unknown): Record<string, string> {
  return e instanceof ApiError ? e.fields : {};
}

function signalText(signals: Record<string, unknown>): string {
  return Object.entries(signals)
    .filter(([, value]) => Boolean(value))
    .map(([key]) => SIGNAL_LABELS[key] ?? key)
    .join(' · ');
}

// --- Pantalla ---------------------------------------------------------------

export default function AdminDuplicados() {
  const [items, setItems] = useState<DuplicateOut[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState('pendiente');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState('');
  const [executives, setExecutives] = useState<ExecutiveUserOut[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [compareId, setCompareId] = useState<string | null>(null);
  const [linkId, setLinkId] = useState<string | null>(null);
  const [linkExec, setLinkExec] = useState('');

  const load = useCallback(
    async (cursor?: string) => {
      setLoading(true);
      setError('');
      try {
        const query = new URLSearchParams();
        query.set('status', statusFilter);
        query.set('limit', '50');
        if (cursor) query.set('cursor', cursor);
        const page = await api.get<DuplicatesPage>(`/v1/admin/duplicates?${query}`);
        setItems((prev) => (cursor ? [...prev, ...page.items] : page.items));
        setNextCursor(page.next_cursor);
        setSelected([]);
      } catch (e) {
        setError(messageOf(e, 'No pudimos cargar los duplicados.'));
      } finally {
        setLoading(false);
      }
    },
    [statusFilter],
  );

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    void api
      .get<ExecutiveUserOut[]>('/v1/admin/executives')
      .then((rows) => setExecutives(rows.filter((e) => e.user.status === 'activo')))
      .catch(() => setExecutives([]));
  }, []);

  async function resolve(
    pair: DuplicateOut,
    action: ResolveAction,
    linkToLoader: string | null = null,
  ): Promise<string> {
    const payload: ResolveRequest = { action, link_to_loader: linkToLoader };
    const response = await api.post<ResolveResponse>(
      `/v1/admin/duplicates/${pair.id}/resolve`,
      payload,
    );
    return response.status;
  }

  async function onResolve(pair: DuplicateOut, action: ResolveAction, linkToLoader: string | null = null) {
    setError('');
    setFieldErrors({});
    setNotice('');
    try {
      const status = await resolve(pair, action, linkToLoader);
      if (action === 'revision') {
        setNotice('El par queda en revisión (sin cambios).');
      } else {
        setNotice(`Par resuelto: «${pair.company_a_name}» / «${pair.company_b_name}» → ${STATUS_LABELS[status] ?? status}.`);
        setItems((prev) => prev.filter((row) => row.id !== pair.id));
      }
      setLinkId(null);
      setLinkExec('');
    } catch (e) {
      setError(messageOf(e, 'No pudimos resolver el duplicado.'));
      setFieldErrors(fieldsOf(e));
    }
  }

  function onDistinct(pair: DuplicateOut) {
    const ok = window.confirm(
      `¿Mantener «${pair.company_a_name}» y «${pair.company_b_name}» como empresas distintas?`,
    );
    if (ok) void onResolve(pair, 'distinto');
  }

  function onMerge(pair: DuplicateOut) {
    const ok = window.confirm(
      `¿Fusionar los registros? Los contactos y oportunidades de «${pair.company_b_name}» ` +
        `pasarán a «${pair.company_a_name}» y «${pair.company_b_name}» quedará descartada. ` +
        'Esta acción no se puede deshacer.',
    );
    if (ok) void onResolve(pair, 'fusionar');
  }

  async function onBulkDistinct() {
    const pending = items.filter((row) => selected.includes(row.id));
    if (pending.length === 0) return;
    const ok = window.confirm(`¿Marcar ${pending.length} pares como empresas distintas?`);
    if (!ok) return;
    setError('');
    setNotice('');
    let done = 0;
    for (const pair of pending) {
      try {
        await resolve(pair, 'distinto');
        done += 1;
      } catch {
        // Se cuenta lo resuelto; los fallos quedan en la lista.
      }
    }
    setNotice(`Pares marcados como distintos: ${done} de ${pending.length}.`);
    setSelected([]);
    await load();
  }

  function toggleSelected(id: string) {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Duplicados</h1>
          <p>
            Pares de posibles duplicados detectados por nombre, NIT, correo o teléfono. Solo el
            administrador decide; nunca se fusiona automáticamente.
          </p>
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
          <Layers size={16} aria-hidden="true" /> Cola de duplicados
        </h2>
        <div className="inner">
          <div className="panel-actions">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Estado"
            >
              {STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            {selected.length > 0 && (
              <button className="btn btn-outline-dark" onClick={() => void onBulkDistinct()}>
                <Split size={16} aria-hidden="true" /> Mantener como distintas ({selected.length})
              </button>
            )}
          </div>

          {items.length === 0 ? (
            <p className="panel-empty">
              {loading ? 'Cargando…' : 'No hay duplicados en este estado.'}
            </p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th></th>
                  <th>Empresas del par</th>
                  <th>Puntaje</th>
                  <th>Señales</th>
                  <th>Estado</th>
                  <th>Acciones</th>
                </tr>
              </thead>
              <tbody>
                {items.map((pair) => (
                  <Fragment key={pair.id}>
                    <tr>
                      <td>
                        {pair.status === 'pendiente' && (
                          <input
                            type="checkbox"
                            className="panel-filter-check"
                            aria-label={`Seleccionar par ${pair.company_a_name} / ${pair.company_b_name}`}
                            checked={selected.includes(pair.id)}
                            onChange={() => toggleSelected(pair.id)}
                          />
                        )}
                      </td>
                      <td>
                        {pair.company_a_name || '(sin nombre)'} ↔ {pair.company_b_name || '(sin nombre)'}
                      </td>
                      <td>{pair.score}</td>
                      <td>{signalText(pair.signals) || '—'}</td>
                      <td>
                        <span className={STATUS_PILL[pair.status] ?? 'pill'}>
                          {STATUS_LABELS[pair.status] ?? pair.status}
                        </span>
                      </td>
                      <td>
                        {pair.status === 'pendiente' ? (
                          <>
                            <div className="panel-actions">
                              <button
                                className="btn btn-outline-dark btn-sm"
                                onClick={() => setCompareId(compareId === pair.id ? null : pair.id)}
                              >
                                <Layers size={14} aria-hidden="true" /> Comparar
                              </button>
                              <button
                                className="btn btn-outline-dark btn-sm"
                                onClick={() => {
                                  setLinkId(linkId === pair.id ? null : pair.id);
                                  setLinkExec('');
                                }}
                              >
                                <Link2 size={14} aria-hidden="true" /> Vincular al registro existente
                              </button>
                              <button className="btn btn-outline-dark btn-sm" onClick={() => onDistinct(pair)}>
                                <Split size={14} aria-hidden="true" /> Mantener como distintas
                              </button>
                              <button className="btn btn-outline-dark btn-sm" onClick={() => onMerge(pair)}>
                                <GitMerge size={14} aria-hidden="true" /> Fusionar
                              </button>
                              <button
                                className="btn btn-outline-dark btn-sm"
                                onClick={() => void onResolve(pair, 'revision')}
                              >
                                <Clock size={14} aria-hidden="true" /> Dejar en revisión
                              </button>
                            </div>
                            {linkId === pair.id && (
                              <div className="panel-form">
                                <div className="panel-field">
                                  <label htmlFor={`link-exec-${pair.id}`}>
                                    Asignar además la empresa al ejecutivo (opcional)
                                  </label>
                                  <select
                                    id={`link-exec-${pair.id}`}
                                    value={linkExec}
                                    onChange={(e) => setLinkExec(e.target.value)}
                                  >
                                    <option value="">Sin cambio de ejecutivo</option>
                                    {executives.map((e) => (
                                      <option key={e.user.id} value={e.user.id}>
                                        {e.user.full_name}
                                      </option>
                                    ))}
                                  </select>
                                  <span className="field-hint">
                                    «Vincular» asocia el registro nuevo al existente y deja la
                                    decisión sobre el ejecutivo a tu elección.
                                  </span>
                                </div>
                                <div className="panel-actions">
                                  <button
                                    className="btn btn-primary"
                                    onClick={() => void onResolve(pair, 'vincular', linkExec || null)}
                                  >
                                    <Link2 size={16} aria-hidden="true" /> Vincular
                                  </button>
                                  <button className="btn btn-ghost" onClick={() => setLinkId(null)}>
                                    Cancelar
                                  </button>
                                </div>
                              </div>
                            )}
                          </>
                        ) : (
                          <span className="field-hint">Resuelto</span>
                        )}
                      </td>
                    </tr>
                    {compareId === pair.id && (
                      <tr>
                        <td colSpan={6}>
                          <table className="panel-table">
                            <thead>
                              <tr>
                                <th>Registro existente (A)</th>
                                <th>Registro nuevo (B)</th>
                              </tr>
                            </thead>
                            <tbody>
                              <tr>
                                <td>
                                  <strong>{pair.company_a_name || '(sin nombre)'}</strong>
                                  <span className="field-hint">{pair.company_a}</span>
                                </td>
                                <td>
                                  <strong>{pair.company_b_name || '(sin nombre)'}</strong>
                                  <span className="field-hint">{pair.company_b}</span>
                                </td>
                              </tr>
                            </tbody>
                          </table>
                          <p className="field-hint">
                            Puntaje {pair.score} · Señales: {signalText(pair.signals) || '—'}.
                            La API de duplicados expone solo nombres y señales del par; las
                            oportunidades y los ejecutivos de cada empresa se consultan en su
                            ficha.
                          </p>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          )}

          {nextCursor && (
            <div className="panel-actions">
              <button className="btn btn-outline-dark" disabled={loading} onClick={() => void load(nextCursor)}>
                {loading ? 'Cargando…' : 'Cargar más'}
              </button>
            </div>
          )}
        </div>
      </section>
    </>
  );
}
