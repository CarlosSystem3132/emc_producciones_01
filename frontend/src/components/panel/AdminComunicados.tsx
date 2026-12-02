/**
 * Comunicados (docs/03 §3.19): publicación a todos los ejecutivos o a uno,
 * prioridad normal/alta, vigencia desde/hasta, lecturas por comunicado
 * (`/reads`) y «Archivar» con confirmación. El backend no distingue estados de
 * borrador, así que «Guardar borrador» se omite hasta que exista el contrato.
 */

import { useCallback, useEffect, useState } from 'react';
import { Archive, BookOpen, Megaphone, Plus, Send } from 'lucide-react';
import { api, ApiError } from '../../lib/panel/api';

// --- Esquemas del backend (`modules/announcements/router.py`, `users`) -------

interface AnnouncementAdminOut {
  id: string;
  title: string;
  body: string;
  audience: string;
  audience_user_id: string | null;
  priority: string;
  starts_at: string;
  ends_at: string | null;
  published_by: string | null;
  reads: number;
}

interface AnnouncementReads {
  total: number;
  lectures: { nombre: string; leido_en: string }[];
  audiencia: number;
}

interface ExecutiveOption {
  user: { id: string; full_name: string; status: string };
}

interface AnnouncementForm {
  title: string;
  body: string;
  audience: 'todos' | 'ejecutivo';
  audience_user_id: string;
  priority: 'normal' | 'alta';
  starts_at: string;
  ends_at: string;
}

const EMPTY_FORM: AnnouncementForm = {
  title: '',
  body: '',
  audience: 'todos',
  audience_user_id: '',
  priority: 'normal',
  starts_at: '',
  ends_at: '',
};

function toIso(value: string): string | null {
  return value.trim() === '' ? null : new Date(value).toISOString();
}

function estadoDe(row: AnnouncementAdminOut): { key: string; label: string } {
  const now = Date.now();
  if (new Date(row.starts_at).getTime() > now) return { key: 'programado', label: 'programado' };
  if (row.ends_at && new Date(row.ends_at).getTime() <= now) {
    return { key: 'finalizado', label: 'finalizado' };
  }
  return { key: 'vigente', label: 'vigente' };
}

export default function AdminComunicados() {
  const [rows, setRows] = useState<AnnouncementAdminOut[]>([]);
  const [executives, setExecutives] = useState<ExecutiveOption[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<AnnouncementForm>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [reads, setReads] = useState<{ title: string; data: AnnouncementReads } | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const load = useCallback(async () => {
    try {
      const [list, execs] = await Promise.all([
        api.get<AnnouncementAdminOut[]>('/v1/admin/announcements'),
        api.get<ExecutiveOption[]>('/v1/admin/executives'),
      ]);
      setRows(list);
      setExecutives(execs);
    } catch {
      setError('No pudimos cargar los comunicados.');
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

  async function publish() {
    setSaving(true);
    setError('');
    setFieldErrors({});
    try {
      await api.post<AnnouncementAdminOut>('/v1/admin/announcements', {
        title: form.title.trim(),
        body: form.body.trim(),
        audience: form.audience,
        audience_user_id:
          form.audience === 'ejecutivo' && form.audience_user_id
            ? form.audience_user_id
            : null,
        priority: form.priority,
        starts_at: toIso(form.starts_at),
        ends_at: toIso(form.ends_at),
      });
      setForm(EMPTY_FORM);
      setShowForm(false);
      setNotice('Comunicado publicado: la audiencia ya lo ve en su panel.');
      await load();
    } catch (e) {
      handleError(e, 'No pudimos publicar el comunicado.');
    } finally {
      setSaving(false);
    }
  }

  async function archive(row: AnnouncementAdminOut) {
    if (
      !window.confirm(
        `¿Archivar el comunicado «${row.title}»? Dejará de mostrarse a su audiencia.`,
      )
    ) {
      return;
    }
    setError('');
    try {
      await api.post<AnnouncementAdminOut>(`/v1/admin/announcements/${row.id}/archive`);
      setNotice('Comunicado archivado.');
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos archivar el comunicado.');
    }
  }

  async function showReads(row: AnnouncementAdminOut) {
    setError('');
    try {
      const data = await api.get<AnnouncementReads>(
        `/v1/admin/announcements/${row.id}/reads`,
      );
      setReads({ title: row.title, data });
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos cargar las lecturas.');
    }
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Comunicados</h1>
          <p>
            Avisos a los ejecutivos. Los de prioridad alta también se muestran como banner y se
            envían por correo.
          </p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-dark" onClick={() => setShowForm((v) => !v)}>
            <Plus size={16} aria-hidden="true" /> Nuevo comunicado
          </button>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-notice" role="status">{notice}</p>}

      {showForm && (
        <section className="panel-panel">
          <h2>Nuevo comunicado</h2>
          <div className="inner panel-form-grid">
            <label>
              Título *
              <input
                value={form.title}
                maxLength={200}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
              />
              {fieldErrors.title && <span className="field-hint">{fieldErrors.title}</span>}
            </label>
            <label>
              Audiencia *
              <select
                value={form.audience}
                onChange={(e) =>
                  setForm({ ...form, audience: e.target.value as AnnouncementForm['audience'] })
                }
              >
                <option value="todos">Todos los ejecutivos</option>
                <option value="ejecutivo">Un ejecutivo</option>
              </select>
            </label>
            {form.audience === 'ejecutivo' && (
              <label>
                Ejecutivo destinatario *
                <select
                  value={form.audience_user_id}
                  onChange={(e) => setForm({ ...form, audience_user_id: e.target.value })}
                >
                  <option value="">Selecciona un ejecutivo</option>
                  {executives.map((ex) => (
                    <option key={ex.user.id} value={ex.user.id}>
                      {ex.user.full_name}
                    </option>
                  ))}
                </select>
                {fieldErrors.audience_user_id && (
                  <span className="field-hint">{fieldErrors.audience_user_id}</span>
                )}
              </label>
            )}
            <label>
              Prioridad *
              <select
                value={form.priority}
                onChange={(e) =>
                  setForm({ ...form, priority: e.target.value as AnnouncementForm['priority'] })
                }
              >
                <option value="normal">Normal</option>
                <option value="alta">Alta (se muestra como banner)</option>
              </select>
            </label>
            <label>
              Vigente desde (vacío = ahora)
              <input
                type="datetime-local"
                value={form.starts_at}
                onChange={(e) => setForm({ ...form, starts_at: e.target.value })}
              />
            </label>
            <label>
              Vigente hasta (vacío = sin vencimiento)
              <input
                type="datetime-local"
                value={form.ends_at}
                onChange={(e) => setForm({ ...form, ends_at: e.target.value })}
              />
              {fieldErrors.ends_at && <span className="field-hint">{fieldErrors.ends_at}</span>}
            </label>
            <label>
              Mensaje * (texto enriquecido básico)
              <textarea
                value={form.body}
                maxLength={5000}
                rows={6}
                onChange={(e) => setForm({ ...form, body: e.target.value })}
              />
              {fieldErrors.body && <span className="field-hint">{fieldErrors.body}</span>}
            </label>
            <div className="panel-actions">
              <button
                className="btn btn-dark"
                disabled={
                  saving ||
                  form.title.trim().length < 3 ||
                  !form.body.trim() ||
                  (form.audience === 'ejecutivo' && !form.audience_user_id)
                }
                onClick={() => void publish()}
              >
                <Send size={16} aria-hidden="true" /> {saving ? 'Publicando…' : 'Publicar'}
              </button>
              <button className="btn btn-outline-dark" onClick={() => setShowForm(false)}>
                Cancelar
              </button>
            </div>
            <p className="field-hint">
              «Guardar borrador» llegará cuando el backend distinga estados; hoy el comunicado se
              publica al guardarlo (o queda programado si indicas «vigente desde» en el futuro).
            </p>
          </div>
        </section>
      )}

      {reads && (
        <section className="panel-panel">
          <h2>
            <BookOpen size={16} aria-hidden="true" /> Lecturas de «{reads.title}»
          </h2>
          <div className="inner">
            <p>
              {reads.data.total} lecturas · audiencia: {reads.data.audiencia} usuarios activos.
            </p>
            {reads.data.lectures.length === 0 ? (
              <p className="panel-empty">Nadie lo ha leído todavía.</p>
            ) : (
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Ejecutivo</th>
                    <th>Leído el</th>
                  </tr>
                </thead>
                <tbody>
                  {reads.data.lectures.map((lecture) => (
                    <tr key={`${lecture.nombre}-${lecture.leido_en}`}>
                      <td>{lecture.nombre}</td>
                      <td>{new Date(lecture.leido_en).toLocaleString('es-BO')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div className="panel-actions">
              <button className="btn btn-outline-dark" onClick={() => setReads(null)}>
                Cerrar
              </button>
            </div>
          </div>
        </section>
      )}

      <section className="panel-panel">
        <h2>
          <Megaphone size={16} aria-hidden="true" /> Comunicados ({rows.length})
        </h2>
        <div className="inner">
          {rows.length === 0 ? (
            <p className="panel-empty">No hay comunicados publicados.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Título</th>
                  <th>Audiencia</th>
                  <th>Prioridad</th>
                  <th>Vigencia</th>
                  <th>Estado</th>
                  <th>Lecturas</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const estado = estadoDe(row);
                  return (
                    <tr key={row.id}>
                      <td>{row.title}</td>
                      <td>
                        {row.audience === 'todos'
                          ? 'Todos los ejecutivos'
                          : executives.find((ex) => ex.user.id === row.audience_user_id)?.user
                              .full_name ?? 'Un ejecutivo'}
                      </td>
                      <td>
                        <span className={`panel-badge prioridad-${row.priority}`}>
                          {row.priority}
                        </span>
                      </td>
                      <td>
                        {new Date(row.starts_at).toLocaleString('es-BO')}
                        {' — '}
                        {row.ends_at
                          ? new Date(row.ends_at).toLocaleString('es-BO')
                          : 'sin vencimiento'}
                      </td>
                      <td>
                        <span className={`panel-badge estado-${estado.key}`}>{estado.label}</span>
                      </td>
                      <td>
                        <button className="btn btn-outline-dark btn-sm" onClick={() => void showReads(row)}>
                          {row.reads} lecturas
                        </button>
                      </td>
                      <td>
                        {estado.key !== 'finalizado' && (
                          <button className="btn btn-outline-dark btn-sm" onClick={() => void archive(row)}>
                            <Archive size={14} aria-hidden="true" /> Archivar
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </>
  );
}
