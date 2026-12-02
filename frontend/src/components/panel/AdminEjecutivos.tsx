/**
 * Ejecutivos del administrador (docs/03 §3.8): lista con métricas, alta y
 * edición, «Bloquear»/«Desbloquear», «Desactivar», «Restablecer contraseña»
 * (contraseña temporal visible una vez), «Reasignar cartera» y «Ver desempeño».
 *
 * Contratos usados: `/v1/admin/executives` (GET),
 * `/v1/admin/executives/{id}/performance`, `/v1/admin/users` (POST),
 * `/v1/admin/users/{id}` (PATCH), `/v1/admin/users/{id}/block|unblock|deactivate`,
 * `/v1/admin/users/{id}/reset-password`, `/v1/admin/leads` + `/v1/admin/leads/{id}/reassign`
 * y `/v1/admin/assignment/redistribute` (para la cartera).
 */

import { useCallback, useEffect, useState } from 'react';
import {
  KeyRound,
  Pencil,
  Plus,
  RefreshCcw,
  UserCheck,
  UserMinus,
  UserX,
  BarChart3,
} from 'lucide-react';
import { ApiError, api } from '../../lib/panel/api';

// --- Tipos locales (espejo de backend/app/modules/users/schemas.py) ---------

interface UserOut {
  id: string;
  email: string;
  full_name: string;
  role: string;
  status: string;
  must_change_password: boolean;
  created_at: string;
}

interface ProfileOut {
  display_name: string;
  job_title: string;
  experience: string;
  whatsapp_e164: string;
  public_email: string | null;
  accepts_assignments: boolean;
  sales_goal: string | number | null;
}

interface ExecutiveOut {
  user: UserOut;
  profile: ProfileOut | null;
  open_leads: number;
  sold_reservations: number;
  sold_amount: string | number;
}

interface UserCreated {
  user: UserOut;
  temp_password: string;
}

interface PerformanceOut {
  user_id: string;
  funnel: Record<string, number>;
  sold_reservations: number;
  sold_amount: string | number;
  sales_goal: string | number | null;
}

interface LeadIndexPage {
  items: Array<{ id: string; code: string }>;
  next_cursor: string | null;
}

// Valores literales del backend (models/identity.py).
const USER_STATUS = ['activo', 'bloqueado', 'inactivo'];

interface ExecutiveForm {
  email: string;
  full_name: string;
  password: string;
  job_title: string;
  whatsapp_e164: string;
  public_email: string;
  experience: string;
  accepts_assignments: boolean;
  sales_goal: string;
}

const EMPTY_FORM: ExecutiveForm = {
  email: '',
  full_name: '',
  password: '',
  job_title: '',
  whatsapp_e164: '',
  public_email: '',
  experience: '',
  accepts_assignments: true,
  sales_goal: '',
};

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

function money(value: string | number | null | undefined): string {
  return `$us ${Number(value ?? 0).toLocaleString('es-BO')}`;
}

function errorMessage(e: unknown, fallback: string): string {
  return e instanceof ApiError
    ? e.message
    : e instanceof Error
      ? e.message
      : fallback;
}

function conversion(perf: PerformanceOut | undefined): string {
  if (!perf) return '—';
  const total = Object.values(perf.funnel).reduce((acc, n) => acc + n, 0);
  if (total === 0) return '—';
  return `${Math.round(((perf.funnel.vendido ?? 0) / total) * 100)}%`;
}

function FieldError({ fields, name }: { fields: Record<string, string>; name: string }) {
  const message = fields[name];
  if (!message) return null;
  return <small className="panel-error">{message}</small>;
}

export default function AdminEjecutivos() {
  const [execs, setExecs] = useState<ExecutiveOut[]>([]);
  const [perfMap, setPerfMap] = useState<Record<string, PerformanceOut>>({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  // Formulario de alta/edición.
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<ExecutiveOut | null>(null);
  const [form, setForm] = useState<ExecutiveForm>(EMPTY_FORM);
  const [formErrors, setFormErrors] = useState<Record<string, string>>({});

  // Contraseña temporal (visible una vez).
  const [tempPassword, setTempPassword] = useState('');

  // «Ver desempeño».
  const [perfExec, setPerfExec] = useState<ExecutiveOut | null>(null);

  // «Reasignar cartera».
  const [reassignExec, setReassignExec] = useState<ExecutiveOut | null>(null);
  const [reassignMode, setReassignMode] = useState('');
  const [reassignReason, setReassignReason] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const list = await api.get<ExecutiveOut[]>('/v1/admin/executives');
      setExecs(list);
      // Conversión desde el embudo de cada ejecutivo (una llamada por fila).
      const entries = await Promise.all(
        list.map(async (row) => {
          try {
            const perf = await api.get<PerformanceOut>(
              `/v1/admin/executives/${row.user.id}/performance`,
            );
            return [row.user.id, perf] as const;
          } catch {
            return [row.user.id, null] as const;
          }
        }),
      );
      const map: Record<string, PerformanceOut> = {};
      for (const [id, perf] of entries) {
        if (perf) map[id] = perf;
      }
      setPerfMap(map);
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cargar los ejecutivos.'));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // --- Formulario -----------------------------------------------------------

  function openCreate() {
    setEditing(null);
    setFormErrors({});
    setForm({ ...EMPTY_FORM });
    setShowForm(true);
  }

  function openEdit(row: ExecutiveOut) {
    setEditing(row);
    setFormErrors({});
    setForm({
      email: row.user.email,
      full_name: row.user.full_name,
      password: '',
      job_title: row.profile?.job_title ?? '',
      whatsapp_e164: row.profile?.whatsapp_e164 ?? '',
      public_email: row.profile?.public_email ?? '',
      experience: row.profile?.experience ?? '',
      accepts_assignments: row.profile?.accepts_assignments ?? true,
      sales_goal: row.profile?.sales_goal != null ? String(row.profile.sales_goal) : '',
    });
    setShowForm(true);
  }

  async function saveExecutive() {
    setBusy(true);
    setError('');
    setFormErrors({});
    const profile = {
      job_title: form.job_title.trim(),
      whatsapp_e164: form.whatsapp_e164.trim(),
      public_email: form.public_email.trim() || null,
      experience: form.experience.trim(),
      accepts_assignments: form.accepts_assignments,
      sales_goal: form.sales_goal.trim() ? Number(form.sales_goal) : null,
    };
    try {
      if (editing) {
        await api.patch<UserOut>(`/v1/admin/users/${editing.user.id}`, {
          full_name: form.full_name.trim(),
          profile,
        });
        setNotice(`Ejecutivo «${form.full_name.trim()}» actualizado.`);
      } else {
        const created = await api.post<UserCreated>('/v1/admin/users', {
          email: form.email.trim(),
          full_name: form.full_name.trim(),
          role: 'ejecutivo',
          password: form.password.trim() || null,
          profile,
        });
        setNotice(`Ejecutivo «${created.user.full_name}» creado.`);
        setTempPassword(
          `Contraseña temporal de ${created.user.full_name} (${created.user.email}): ` +
            `${created.temp_password} — anótala ahora; no se vuelve a mostrar.`,
        );
      }
      setShowForm(false);
      setEditing(null);
      await load();
    } catch (e) {
      if (e instanceof ApiError && Object.keys(e.fields).length > 0) {
        setFormErrors(e.fields);
      }
      setError(errorMessage(e, 'No pudimos guardar el ejecutivo.'));
    } finally {
      setBusy(false);
    }
  }

  // --- Estados y contraseña -------------------------------------------------

  async function changeStatus(row: ExecutiveOut, action: 'block' | 'unblock' | 'deactivate') {
    const label = action === 'block' ? 'bloquear' : action === 'deactivate' ? 'desactivar' : 'reactivar';
    const warning =
      action === 'block' || action === 'deactivate'
        ? ` Sus ${row.open_leads} oportunidades abiertas quedarán marcadas para reasignación.`
        : '';
    if (!window.confirm(`¿${label} a ${row.user.full_name}?${warning}`)) return;
    let reason = '';
    if (action !== 'unblock') {
      const promptText = window.prompt(`Motivo para ${label} a ${row.user.full_name}:`, '');
      if (!promptText || !promptText.trim()) return;
      reason = promptText.trim();
    }
    setBusy(true);
    setError('');
    try {
      await api.post<UserOut>(`/v1/admin/users/${row.user.id}/${action}`, { reason });
      setNotice(`${row.user.full_name}: estado actualizado.`);
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cambiar el estado.'));
    } finally {
      setBusy(false);
    }
  }

  async function resetPassword(row: ExecutiveOut) {
    if (!window.confirm(`¿Restablecer la contraseña de ${row.user.full_name}?`)) return;
    setBusy(true);
    setError('');
    try {
      const result = await api.post<{ temp_password: string }>(
        `/v1/admin/users/${row.user.id}/reset-password`,
      );
      setTempPassword(
        `Contraseña temporal de ${row.user.full_name} (${row.user.email}): ` +
          `${result.temp_password} — anótala ahora; no se vuelve a mostrar.`,
      );
    } catch (e) {
      setError(errorMessage(e, 'No pudimos restablecer la contraseña.'));
    } finally {
      setBusy(false);
    }
  }

  // --- «Reasignar cartera» --------------------------------------------------

  async function openLeadsOf(executiveId: string): Promise<Array<{ id: string; code: string }>> {
    const leads: Array<{ id: string; code: string }> = [];
    let cursor: string | null = null;
    for (let page = 0; page < 5; page += 1) {
      const chunk: LeadIndexPage = await api.get<LeadIndexPage>(
        withQuery('/v1/admin/leads', {
          executive_id: executiveId,
          open_only: 'true',
          limit: 100,
          cursor,
        }),
      );
      leads.push(...chunk.items);
      cursor = chunk.next_cursor;
      if (!cursor) break;
    }
    return leads;
  }

  async function confirmReassignPortfolio() {
    if (!reassignExec || !reassignMode || !reassignReason.trim()) return;
    setBusy(true);
    setError('');
    try {
      const leads = await openLeadsOf(reassignExec.user.id);
      if (leads.length === 0) {
        setNotice(`${reassignExec.user.full_name} no tiene oportunidades abiertas.`);
        setReassignExec(null);
        return;
      }
      const targetLabel =
        reassignMode === 'equitativo'
          ? 'repartir equitativamente entre los ejecutivos activos'
          : `asignar a ${execs.find((e) => e.user.id === reassignMode)?.user.full_name ?? 'otro ejecutivo'}`;
      if (
        !window.confirm(
          `¿Transferir ${leads.length} oportunidad(es) abierta(s) de ${reassignExec.user.full_name} para ${targetLabel}?`,
        )
      ) {
        return;
      }
      if (reassignMode === 'equitativo') {
        await api.post('/v1/admin/assignment/redistribute', {
          lead_ids: leads.map((lead) => lead.id),
        });
      } else {
        for (const lead of leads) {
          await api.post(`/v1/admin/leads/${lead.id}/reassign`, {
            executive_id: reassignMode,
            reason: reassignReason.trim(),
          });
        }
      }
      setNotice(`Cartera de ${reassignExec.user.full_name} transferida (${leads.length} oportunidad(es)).`);
      setReassignExec(null);
      setReassignMode('');
      setReassignReason('');
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos transferir la cartera.'));
    } finally {
      setBusy(false);
    }
  }

  // --- «Ver desempeño» ------------------------------------------------------

  async function openPerformance(row: ExecutiveOut) {
    setPerfExec(row);
    if (!perfMap[row.user.id]) {
      try {
        const perf = await api.get<PerformanceOut>(
          `/v1/admin/executives/${row.user.id}/performance`,
        );
        setPerfMap((prev) => ({ ...prev, [row.user.id]: perf }));
      } catch (e) {
        setError(errorMessage(e, 'No pudimos cargar el desempeño.'));
      }
    }
  }

  const perf = perfExec ? perfMap[perfExec.user.id] : undefined;
  const goal = perf?.sales_goal != null ? Number(perf.sales_goal) : null;
  const sold = perf ? Number(perf.sold_amount) : 0;

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Ejecutivos</h1>
          <p>Equipo comercial de la Expo El Alto 2027: carga, ventas y estados.</p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-dark" onClick={openCreate}>
            <Plus size={16} aria-hidden="true" /> Crear ejecutivo
          </button>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-notice" role="status">{notice}</p>}
      {tempPassword && (
        <p className="panel-notice" role="status">
          {tempPassword}{' '}
          <button className="btn btn-outline-dark btn-sm" onClick={() => setTempPassword('')}>
            Ocultar
          </button>
        </p>
      )}

      <section className="panel-panel">
        <h2>Ejecutivos ({execs.length})</h2>
        <div className="inner">
          {execs.length === 0 ? (
            <p className="panel-empty">Aún no hay ejecutivos creados.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Nombre</th>
                  <th>Correo</th>
                  <th>WhatsApp</th>
                  <th>Estado</th>
                  <th>Oportunidades abiertas</th>
                  <th>Ventas</th>
                  <th>Conversión</th>
                  <th>Última conexión</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {execs.map((row) => (
                  <tr key={row.user.id}>
                    <td>{row.user.full_name}</td>
                    <td>{row.user.email}</td>
                    <td>{row.profile?.whatsapp_e164 || '—'}</td>
                    <td>
                      <span className={`panel-badge estado-${row.user.status}`}>{row.user.status}</span>
                      {row.profile && !row.profile.accepts_assignments && (
                        <span className="panel-badge">sin asignaciones</span>
                      )}
                    </td>
                    <td>{row.open_leads}</td>
                    <td>
                      {row.sold_reservations} · {money(row.sold_amount)}
                    </td>
                    <td>{conversion(perfMap[row.user.id])}</td>
                    <td>—</td>
                    <td>
                      <div className="panel-actions">
                        <button className="btn btn-outline-dark btn-sm"
                          onClick={() => openEdit(row)}>
                          <Pencil size={14} aria-hidden="true" /> Editar
                        </button>
                        {row.user.status === 'bloqueado' ? (
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => void changeStatus(row, 'unblock')}>
                            <UserCheck size={14} aria-hidden="true" /> Desbloquear
                          </button>
                        ) : (
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => void changeStatus(row, 'block')}>
                            <UserX size={14} aria-hidden="true" /> Bloquear
                          </button>
                        )}
                        {row.user.status !== 'inactivo' && (
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => void changeStatus(row, 'deactivate')}>
                            <UserMinus size={14} aria-hidden="true" /> Desactivar
                          </button>
                        )}
                        <button className="btn btn-outline-dark btn-sm"
                          onClick={() => void resetPassword(row)}>
                          <KeyRound size={14} aria-hidden="true" /> Restablecer contraseña
                        </button>
                        <button className="btn btn-outline-dark btn-sm"
                          onClick={() => {
                            setReassignExec(row);
                            setReassignMode('');
                            setReassignReason('');
                          }}>
                          <RefreshCcw size={14} aria-hidden="true" /> Reasignar cartera
                        </button>
                        <button className="btn btn-outline-dark btn-sm"
                          onClick={() => void openPerformance(row)}>
                          <BarChart3 size={14} aria-hidden="true" /> Ver desempeño
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="panel-empty">
            La última conexión no está expuesta por la API todavía.
          </p>
        </div>
      </section>

      {showForm && (
        <section className="panel-panel">
          <h2>{editing ? `Editar · ${editing.user.full_name}` : 'Crear ejecutivo'}</h2>
          <div className="inner panel-form-grid">
            <label>
              Nombre completo *
              <input value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
              <FieldError fields={formErrors} name="full_name" />
            </label>
            <label>
              Correo de acceso *
              <input type="email" value={form.email} disabled={Boolean(editing)}
                onChange={(e) => setForm({ ...form, email: e.target.value })} />
              <FieldError fields={formErrors} name="email" />
            </label>
            {!editing && (
              <label>
                Contraseña temporal (opcional, mínimo 10; se genera si se deja vacía)
                <input value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })} />
                <FieldError fields={formErrors} name="password" />
              </label>
            )}
            <label>
              Cargo
              <input value={form.job_title}
                onChange={(e) => setForm({ ...form, job_title: e.target.value })} />
            </label>
            <label>
              WhatsApp (E.164) *
              <input value={form.whatsapp_e164}
                onChange={(e) => setForm({ ...form, whatsapp_e164: e.target.value })} />
              <FieldError fields={formErrors} name="whatsapp_e164" />
            </label>
            <label>
              Correo público (Reply-To y firma)
              <input type="email" value={form.public_email}
                onChange={(e) => setForm({ ...form, public_email: e.target.value })} />
              <FieldError fields={formErrors} name="public_email" />
            </label>
            <label>
              Experiencia
              <input value={form.experience}
                onChange={(e) => setForm({ ...form, experience: e.target.value })} />
            </label>
            <label>
              Meta de ventas ($us)
              <input value={form.sales_goal}
                onChange={(e) => setForm({ ...form, sales_goal: e.target.value })} />
              <FieldError fields={formErrors} name="sales_goal" />
            </label>
            <label className="panel-filter-check">
              <input type="checkbox" checked={form.accepts_assignments}
                onChange={(e) => setForm({ ...form, accepts_assignments: e.target.checked })} />
              Recibe asignaciones *
            </label>
            <label>
              Estado *
              <select value={editing?.user.status ?? 'activo'} disabled>
                {USER_STATUS.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </label>
            {editing && (
              <p className="panel-empty">
                El estado se gestiona con «Bloquear», «Desbloquear» o «Desactivar».
              </p>
            )}
            <FieldError fields={formErrors} name="profile" />
            <div className="panel-actions">
              <button className="btn btn-dark"
                disabled={busy || !form.full_name.trim() || (!editing && !form.email.trim())}
                onClick={() => void saveExecutive()}>
                {busy ? 'Guardando…' : 'Guardar'}
              </button>
              <button className="btn btn-outline-dark"
                onClick={() => {
                  setShowForm(false);
                  setEditing(null);
                }}>
                Cancelar
              </button>
            </div>
          </div>
        </section>
      )}

      {reassignExec && (
        <section className="panel-panel">
          <h2>Reasignar cartera · {reassignExec.user.full_name}</h2>
          <div className="inner panel-form-grid">
            <label>
              Destino *
              <select value={reassignMode} onChange={(e) => setReassignMode(e.target.value)}>
                <option value="">Elige un destino…</option>
                <option value="equitativo">Equitativo entre ejecutivos activos</option>
                {execs
                  .filter((e) => e.user.id !== reassignExec.user.id && e.user.status === 'activo')
                  .map((e) => (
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
                disabled={busy || !reassignMode || !reassignReason.trim()}
                onClick={() => void confirmReassignPortfolio()}>
                Transferir oportunidades abiertas
              </button>
              <button className="btn btn-outline-dark" onClick={() => setReassignExec(null)}>
                Cancelar
              </button>
            </div>
            <p className="panel-empty">
              Se transfieren las oportunidades abiertas; las empresas conservan a su
              propietario.
            </p>
          </div>
        </section>
      )}

      {perfExec && (
        <section className="panel-panel">
          <h2>
            <BarChart3 size={16} aria-hidden="true" /> Desempeño · {perfExec.user.full_name}
          </h2>
          <div className="inner">
            <div className="panel-cards">
              <div className="panel-card">
                <div className="lbl">Ventas</div>
                <div className="val">{perf?.sold_reservations ?? 0}</div>
                <div className="sub">{money(perf?.sold_amount)}</div>
              </div>
              <div className="panel-card">
                <div className="lbl">Meta</div>
                <div className="val">{goal != null ? money(goal) : 'Sin meta'}</div>
                <div className="sub">
                  {goal ? `Progreso: ${Math.round((sold / goal) * 100)}%` : '—'}
                </div>
              </div>
              <div className="panel-card">
                <div className="lbl">Oportunidades abiertas</div>
                <div className="val">{perfExec.open_leads}</div>
                <div className="sub">Conversión: {conversion(perf)}</div>
              </div>
            </div>

            <h3>Embudo</h3>
            {!perf || Object.keys(perf.funnel).length === 0 ? (
              <p className="panel-empty">Sin oportunidades registradas.</p>
            ) : (
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Etapa</th>
                    <th>Oportunidades</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(perf.funnel).map(([stageName, count]) => (
                    <tr key={stageName}>
                      <td>
                        <span className={`panel-badge estado-${stageName}`}>{stageName}</span>
                      </td>
                      <td>{count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div className="panel-actions">
              <button className="btn btn-outline-dark" onClick={() => setPerfExec(null)}>
                Cerrar
              </button>
            </div>
          </div>
        </section>
      )}
    </>
  );
}
