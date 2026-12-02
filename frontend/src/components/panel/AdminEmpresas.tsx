/**
 * Empresas del administrador (docs/03 §3.3): lista con búsqueda y filtros,
 * alta y edición, «Marcar No contactar» con motivo, acciones masivas
 * (reasignar, no-contactar, cambiar estado), ficha con datos, contactos y
 * oportunidades, y exportación CSV del filtro vigente.
 *
 * Contratos usados: `/v1/admin/companies` (GET/POST/PATCH),
 * `/v1/admin/companies/bulk-reassign`, `/v1/admin/companies/{id}/do-not-contact`,
 * `/v1/exec/companies/{id}/contacts` (GET/POST; el admin hereda el rol
 * ejecutivo), `/v1/admin/leads` (para la pestaña de oportunidades) y
 * `/v1/admin/executives` (selects de ejecutivo).
 */

import { useCallback, useEffect, useState } from 'react';
import { Building2, Download, Eye, Pencil, Plus, UserX } from 'lucide-react';
import { ApiError, api, publicRubros } from '../../lib/panel/api';

// --- Tipos locales (espejo de backend/app/modules/companies/schemas.py) ------

interface ContactOut {
  id: string;
  full_name: string;
  position: string;
  email: string | null;
  whatsapp_e164: string | null;
  phone: string | null;
  is_primary: boolean;
  email_valid: boolean;
}

interface CompanyOut {
  id: string;
  legal_name: string;
  rubro_id: string | null;
  country: string;
  department: string;
  city: string;
  tax_id: string | null;
  website: string;
  social: Record<string, unknown>;
  origin: string;
  owner_executive_id: string | null;
  contact_status: string;
  do_not_contact: boolean;
  status: string;
  created_at: string;
  rubro_name: string | null;
  last_activity_at: string | null;
  contact: ContactOut | null;
}

interface CompanyPage {
  items: CompanyOut[];
  next_cursor: string | null;
}

interface ExecutiveRow {
  user: { id: string; full_name: string; status: string };
}

interface RubroOption {
  id: string;
  name: string;
}

interface LeadRow {
  id: string;
  code: string;
  company_id: string;
  stage: string;
  last_activity_at: string;
}

interface LeadPage {
  items: LeadRow[];
  next_cursor: string | null;
}

// Valores literales del backend (models/commercial.py).
const COMPANY_STATUS = ['', 'sugerida', 'prospecto', 'en_gestion', 'cliente', 'descartada'];
const ORIGINS = ['', 'carga_ejecutivo', 'carga_admin', 'web', 'chat', 'whatsapp', 'campana', 'prospeccion'];
const CONTACT_STATUS = ['', 'con_contacto', 'sin_contacto'];
const CSV_HEADER = [
  'Razón social', 'Rubro', 'Ciudad', 'Contacto principal', 'Correo', 'WhatsApp',
  'Ejecutivo', 'Estado', 'Origen', 'Última actividad',
];

interface CompanyForm {
  legal_name: string;
  tax_id: string;
  rubro_id: string;
  country: string;
  department: string;
  city: string;
  website: string;
  social_instagram: string;
  social_facebook: string;
  social_linkedin: string;
  status: string;
  owner: string;
}

const EMPTY_FORM: CompanyForm = {
  legal_name: '',
  tax_id: '',
  rubro_id: '',
  country: 'Bolivia',
  department: '',
  city: '',
  website: '',
  social_instagram: '',
  social_facebook: '',
  social_linkedin: '',
  status: 'prospecto',
  owner: '',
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

function fmtDate(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString('es-BO') : '—';
}

function socialText(social: Record<string, unknown>): string {
  return Object.entries(social)
    .map(([key, value]) => `${key}: ${String(value)}`)
    .join(' · ');
}

function downloadCsv(filename: string, rows: string[][]): void {
  const csv = rows
    .map((row) => row.map((cell) => `"${cell.replace(/"/g, '""')}"`).join(','))
    .join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function errorMessage(e: unknown, fallback: string): string {
  return e instanceof ApiError
    ? e.message
    : e instanceof Error
      ? e.message
      : fallback;
}

function FieldError({ fields, name }: { fields: Record<string, string>; name: string }) {
  const message = fields[name];
  if (!message) return null;
  return <small className="panel-error">{message}</small>;
}

export default function AdminEmpresas() {
  const [companies, setCompanies] = useState<CompanyOut[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [rubros, setRubros] = useState<RubroOption[]>([]);
  const [executives, setExecutives] = useState<ExecutiveRow[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  // Filtros (docs/03 §3.3).
  const [q, setQ] = useState('');
  const [rubroId, setRubroId] = useState('');
  const [status, setStatus] = useState('');
  const [origin, setOrigin] = useState('');
  const [contactStatus, setContactStatus] = useState('');
  const [doNotContact, setDoNotContact] = useState('');
  const [ownerId, setOwnerId] = useState('');

  // Formulario de alta/edición.
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<CompanyOut | null>(null);
  const [form, setForm] = useState<CompanyForm>(EMPTY_FORM);
  const [formErrors, setFormErrors] = useState<Record<string, string>>({});

  // Selección y acciones masivas.
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [bulkAction, setBulkAction] = useState<'reassign' | 'status' | null>(null);
  const [bulkValue, setBulkValue] = useState('');

  // Ficha («Ver»).
  const [detail, setDetail] = useState<CompanyOut | null>(null);
  const [detailContacts, setDetailContacts] = useState<ContactOut[]>([]);
  const [detailLeads, setDetailLeads] = useState<LeadRow[]>([]);
  const [contactForm, setContactForm] = useState({
    full_name: '',
    position: '',
    email: '',
    whatsapp: '',
    phone: '',
  });

  const executiveName = useCallback(
    (id: string | null): string => {
      if (!id) return 'Sin asignar';
      return executives.find((e) => e.user.id === id)?.user.full_name ?? '—';
    },
    [executives],
  );

  const filterParams = useCallback(
    () => ({
      q: q.trim(),
      rubro_id: rubroId,
      status,
      origin,
      contact_status: contactStatus,
      do_not_contact: doNotContact,
      owner_executive_id: ownerId,
    }),
    [q, rubroId, status, origin, contactStatus, doNotContact, ownerId],
  );

  const load = useCallback(async () => {
    setError('');
    try {
      const page = await api.get<CompanyPage>(
        withQuery('/v1/admin/companies', { ...filterParams(), limit: 25 }),
      );
      setCompanies(page.items);
      setNextCursor(page.next_cursor);
      setSelected(new Set());
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cargar las empresas.'));
    }
  }, [filterParams]);

  const loadMore = useCallback(async () => {
    if (!nextCursor) return;
    setBusy(true);
    try {
      const page = await api.get<CompanyPage>(
        withQuery('/v1/admin/companies', { ...filterParams(), limit: 25, cursor: nextCursor }),
      );
      setCompanies((rows) => [...rows, ...page.items]);
      setNextCursor(page.next_cursor);
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cargar más empresas.'));
    } finally {
      setBusy(false);
    }
  }, [filterParams, nextCursor]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    void publicRubros()
      .then((rows) => setRubros(rows.map((r) => ({ id: r.id, name: r.name }))))
      .catch(() => setRubros([]));
    void api
      .get<ExecutiveRow[]>('/v1/admin/executives')
      .then(setExecutives)
      .catch(() => setExecutives([]));
  }, []);

  // --- Formulario -----------------------------------------------------------

  function openCreate() {
    setEditing(null);
    setFormErrors({});
    setForm({ ...EMPTY_FORM, owner: 'equitativo' });
    setShowForm(true);
  }

  function openEdit(company: CompanyOut) {
    setEditing(company);
    setFormErrors({});
    setForm({
      legal_name: company.legal_name,
      tax_id: company.tax_id ?? '',
      rubro_id: company.rubro_id ?? '',
      country: company.country,
      department: company.department,
      city: company.city,
      website: company.website,
      social_instagram: String(company.social.instagram ?? ''),
      social_facebook: String(company.social.facebook ?? ''),
      social_linkedin: String(company.social.linkedin ?? ''),
      status: company.status,
      owner: company.owner_executive_id ?? '',
    });
    setShowForm(true);
  }

  async function saveCompany() {
    setBusy(true);
    setError('');
    setFormErrors({});
    const social: Record<string, string> = {};
    if (form.social_instagram.trim()) social.instagram = form.social_instagram.trim();
    if (form.social_facebook.trim()) social.facebook = form.social_facebook.trim();
    if (form.social_linkedin.trim()) social.linkedin = form.social_linkedin.trim();
    const payload: Record<string, unknown> = {
      legal_name: form.legal_name.trim(),
      tax_id: form.tax_id.trim() || null,
      rubro_id: form.rubro_id || null,
      country: form.country.trim(),
      department: form.department.trim(),
      city: form.city.trim(),
      website: form.website.trim(),
      social,
      status: form.status,
      // «Equitativo» solo existe al crear (CompanyPatch exige UUID o null).
      owner_executive_id: form.owner || null,
    };
    try {
      if (editing) {
        await api.patch<CompanyOut>(`/v1/admin/companies/${editing.id}`, payload);
        setNotice(`Empresa «${form.legal_name.trim()}» actualizada.`);
      } else {
        await api.post<CompanyOut>('/v1/admin/companies', payload);
        setNotice(`Empresa «${form.legal_name.trim()}» creada.`);
      }
      setShowForm(false);
      setEditing(null);
      await load();
    } catch (e) {
      if (e instanceof ApiError && Object.keys(e.fields).length > 0) {
        setFormErrors(e.fields);
      }
      setError(errorMessage(e, 'No pudimos guardar la empresa.'));
    } finally {
      setBusy(false);
    }
  }

  // --- Acciones sobre la lista ---------------------------------------------

  async function markDoNotContact(company: CompanyOut) {
    const reason = window.prompt(`Motivo para «No contactar» (${company.legal_name}):`, '');
    if (!reason || !reason.trim()) return;
    setBusy(true);
    setError('');
    try {
      await api.post(`/v1/admin/companies/${company.id}/do-not-contact`, {
        reason: reason.trim(),
      });
      setNotice(`«${company.legal_name}» marcada como No contactar.`);
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos marcar la empresa.'));
    } finally {
      setBusy(false);
    }
  }

  function toggleSelected(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function runBulkDnc() {
    const reason = window.prompt(
      `Motivo para marcar «No contactar» ${selected.size} empresa(s):`,
      '',
    );
    if (!reason || !reason.trim()) return;
    setBusy(true);
    setError('');
    try {
      let count = 0;
      for (const id of selected) {
        await api.post(`/v1/admin/companies/${id}/do-not-contact`, { reason: reason.trim() });
        count += 1;
      }
      setNotice(`${count} empresa(s) marcada(s) como No contactar.`);
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos completar la acción masiva.'));
    } finally {
      setBusy(false);
    }
  }

  async function runBulk() {
    if (!bulkAction || !bulkValue || selected.size === 0) return;
    setBusy(true);
    setError('');
    try {
      if (bulkAction === 'reassign') {
        await api.post('/v1/admin/companies/bulk-reassign', {
          company_ids: [...selected],
          to_executive: bulkValue,
        });
        setNotice(`${selected.size} empresa(s) reasignada(s).`);
      } else {
        let count = 0;
        for (const id of selected) {
          await api.patch(`/v1/admin/companies/${id}`, { status: bulkValue });
          count += 1;
        }
        setNotice(`${count} empresa(s) con estado «${bulkValue}».`);
      }
      setBulkAction(null);
      setBulkValue('');
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos completar la acción masiva.'));
    } finally {
      setBusy(false);
    }
  }

  async function exportCsv() {
    setError('');
    try {
      // «Exportar» (CSV filtrado): recorre los cursores hasta 500 filas.
      const rows: CompanyOut[] = [];
      let cursor: string | null = null;
      for (let page = 0; page < 5; page += 1) {
        const chunk: CompanyPage = await api.get<CompanyPage>(
          withQuery('/v1/admin/companies', { ...filterParams(), limit: 100, cursor }),
        );
        rows.push(...chunk.items);
        cursor = chunk.next_cursor;
        if (!cursor) break;
      }
      downloadCsv('empresas.csv', [
        CSV_HEADER,
        ...rows.map((c) => [
          c.legal_name,
          c.rubro_name ?? '',
          c.city,
          c.contact?.full_name ?? '',
          c.contact?.email ?? '',
          c.contact?.whatsapp_e164 ?? '',
          executiveName(c.owner_executive_id),
          c.status,
          c.origin,
          c.last_activity_at ? fmtDate(c.last_activity_at) : '',
        ]),
      ]);
      setNotice(`CSV exportado con ${rows.length} empresa(s).`);
    } catch (e) {
      setError(errorMessage(e, 'No pudimos exportar el CSV.'));
    }
  }

  // --- Ficha («Ver») --------------------------------------------------------

  async function openDetail(company: CompanyOut) {
    setDetail(company);
    setDetailContacts([]);
    setDetailLeads([]);
    setContactForm({ full_name: '', position: '', email: '', whatsapp: '', phone: '' });
    try {
      const contacts = await api.get<ContactOut[]>(`/v1/exec/companies/${company.id}/contacts`);
      setDetailContacts(contacts);
    } catch {
      setDetailContacts([]);
    }
    try {
      // El listado de oportunidades no filtra por empresa: se filtra en cliente.
      const page = await api.get<LeadPage>(
        withQuery('/v1/admin/leads', { open_only: 'false', limit: 100 }),
      );
      setDetailLeads(page.items.filter((lead) => lead.company_id === company.id));
    } catch {
      setDetailLeads([]);
    }
  }

  async function addContact() {
    if (!detail) return;
    setBusy(true);
    setError('');
    try {
      await api.post(`/v1/exec/companies/${detail.id}/contacts`, {
        full_name: contactForm.full_name.trim(),
        position: contactForm.position.trim(),
        email: contactForm.email.trim() || null,
        whatsapp: contactForm.whatsapp.trim() || null,
        phone: contactForm.phone.trim() || null,
      });
      setNotice('Contacto agregado.');
      setContactForm({ full_name: '', position: '', email: '', whatsapp: '', phone: '' });
      const contacts = await api.get<ContactOut[]>(`/v1/exec/companies/${detail.id}/contacts`);
      setDetailContacts(contacts);
    } catch (e) {
      setError(errorMessage(e, 'No pudimos agregar el contacto.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Empresas</h1>
          <p>Toda la cartera de la Expo El Alto 2027: búsqueda, filtros y acciones masivas.</p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-dark" onClick={openCreate}>
            <Plus size={16} aria-hidden="true" /> Nueva empresa
          </button>
          <a className="btn btn-outline-dark" href="/panel/importar">
            Importar Excel
          </a>
          <button className="btn btn-outline-dark" onClick={() => void exportCsv()}>
            <Download size={16} aria-hidden="true" /> Exportar CSV
          </button>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-notice" role="status">{notice}</p>}

      <section className="panel-panel">
        <h2>
          <Building2 size={16} aria-hidden="true" /> Empresas ({companies.length})
        </h2>
        <div className="inner">
          <div className="panel-filters">
            <input
              value={q}
              placeholder="Buscar razón social, correo o WhatsApp"
              aria-label="Búsqueda"
              onChange={(e) => setQ(e.target.value)}
            />
            <select value={rubroId} onChange={(e) => setRubroId(e.target.value)} aria-label="Rubro">
              <option value="">Todos los rubros</option>
              {rubros.map((r) => (
                <option key={r.id} value={r.id}>{r.name}</option>
              ))}
            </select>
            <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Estado">
              {COMPANY_STATUS.map((s) => (
                <option key={s} value={s}>{s || 'Todos los estados'}</option>
              ))}
            </select>
            <select value={origin} onChange={(e) => setOrigin(e.target.value)} aria-label="Origen">
              {ORIGINS.map((o) => (
                <option key={o} value={o}>{o || 'Todos los orígenes'}</option>
              ))}
            </select>
            <select
              value={contactStatus}
              onChange={(e) => setContactStatus(e.target.value)}
              aria-label="Contacto"
            >
              {CONTACT_STATUS.map((c) => (
                <option key={c} value={c}>{c || 'Con o sin contacto'}</option>
              ))}
            </select>
            <select
              value={doNotContact}
              onChange={(e) => setDoNotContact(e.target.value)}
              aria-label="No contactar"
            >
              <option value="">Todas</option>
              <option value="false">Contactables</option>
              <option value="true">No contactar</option>
            </select>
            <select value={ownerId} onChange={(e) => setOwnerId(e.target.value)} aria-label="Ejecutivo">
              <option value="">Todos los ejecutivos</option>
              {executives.map((e) => (
                <option key={e.user.id} value={e.user.id}>{e.user.full_name}</option>
              ))}
            </select>
          </div>

          <div className="panel-actions">
            <button
              className="btn btn-outline-dark btn-sm"
              disabled={selected.size === 0}
              onClick={() => {
                setBulkAction('reassign');
                setBulkValue('');
              }}
            >
              Reasignar a… ({selected.size})
            </button>
            <button
              className="btn btn-outline-dark btn-sm"
              disabled={selected.size === 0}
              onClick={() => void runBulkDnc()}
            >
              <UserX size={14} aria-hidden="true" /> Marcar No contactar ({selected.size})
            </button>
            <button
              className="btn btn-outline-dark btn-sm"
              disabled={selected.size === 0}
              onClick={() => {
                setBulkAction('status');
                setBulkValue('');
              }}
            >
              Cambiar estado ({selected.size})
            </button>
          </div>

          {bulkAction && (
            <div className="inner panel-form-grid">
              <label>
                {bulkAction === 'reassign' ? 'Reasignar seleccionadas a' : 'Nuevo estado'}
                {bulkAction === 'reassign' ? (
                  <select value={bulkValue} onChange={(e) => setBulkValue(e.target.value)}>
                    <option value="">Elige un ejecutivo…</option>
                    {executives.map((e) => (
                      <option key={e.user.id} value={e.user.id}>{e.user.full_name}</option>
                    ))}
                  </select>
                ) : (
                  <select value={bulkValue} onChange={(e) => setBulkValue(e.target.value)}>
                    <option value="">Elige un estado…</option>
                    {COMPANY_STATUS.filter(Boolean).map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                )}
              </label>
              <div className="panel-actions">
                <button className="btn btn-dark" disabled={!bulkValue || busy}
                  onClick={() => void runBulk()}>
                  Confirmar
                </button>
                <button className="btn btn-outline-dark"
                  onClick={() => {
                    setBulkAction(null);
                    setBulkValue('');
                  }}>
                  Cancelar
                </button>
              </div>
            </div>
          )}

          {companies.length === 0 ? (
            <p className="panel-empty">No hay empresas con estos filtros.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th></th>
                  <th>Razón social</th>
                  <th>Rubro</th>
                  <th>Ciudad</th>
                  <th>Contacto principal</th>
                  <th>Correo</th>
                  <th>WhatsApp</th>
                  <th>Ejecutivo</th>
                  <th>Estado</th>
                  <th>Origen</th>
                  <th>Última actividad</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {companies.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <input
                        type="checkbox"
                        checked={selected.has(c.id)}
                        aria-label={`Seleccionar ${c.legal_name}`}
                        onChange={() => toggleSelected(c.id)}
                      />
                    </td>
                    <td>{c.legal_name}</td>
                    <td>{c.rubro_name ?? '—'}</td>
                    <td>{c.city || '—'}</td>
                    <td>{c.contact?.full_name || <em>Sin contacto</em>}</td>
                    <td>{c.contact?.email ?? '—'}</td>
                    <td>{c.contact?.whatsapp_e164 ?? '—'}</td>
                    <td>{executiveName(c.owner_executive_id)}</td>
                    <td>
                      <span className={`panel-badge estado-${c.status}`}>{c.status}</span>
                      {c.do_not_contact && <span className="panel-badge">no contactar</span>}
                    </td>
                    <td>{c.origin}</td>
                    <td>{fmtDate(c.last_activity_at)}</td>
                    <td>
                      <div className="panel-actions">
                        <button className="btn btn-outline-dark btn-sm"
                          onClick={() => void openDetail(c)}>
                          <Eye size={14} aria-hidden="true" /> Ver
                        </button>
                        <button className="btn btn-outline-dark btn-sm"
                          onClick={() => openEdit(c)}>
                          <Pencil size={14} aria-hidden="true" /> Editar
                        </button>
                        {!c.do_not_contact && (
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => void markDoNotContact(c)}>
                            <UserX size={14} aria-hidden="true" /> No contactar
                          </button>
                        )}
                      </div>
                    </td>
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

      {showForm && (
        <section className="panel-panel">
          <h2>{editing ? `Editar · ${editing.legal_name}` : 'Nueva empresa'}</h2>
          <div className="inner panel-form-grid">
            <label>
              Razón social *
              <input value={form.legal_name}
                onChange={(e) => setForm({ ...form, legal_name: e.target.value })} />
              <FieldError fields={formErrors} name="legal_name" />
            </label>
            <label>
              NIT
              <input value={form.tax_id} onChange={(e) => setForm({ ...form, tax_id: e.target.value })} />
              <FieldError fields={formErrors} name="tax_id" />
            </label>
            <label>
              Rubro *
              <select value={form.rubro_id} onChange={(e) => setForm({ ...form, rubro_id: e.target.value })}>
                <option value="">Sin rubro</option>
                {rubros.map((r) => (
                  <option key={r.id} value={r.id}>{r.name}</option>
                ))}
              </select>
              <FieldError fields={formErrors} name="rubro_id" />
            </label>
            <label>
              País *
              <input value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} />
              <FieldError fields={formErrors} name="country" />
            </label>
            <label>
              Departamento *
              <input value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })} />
              <FieldError fields={formErrors} name="department" />
            </label>
            <label>
              Ciudad *
              <input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
              <FieldError fields={formErrors} name="city" />
            </label>
            <label>
              Sitio web
              <input value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} />
              <FieldError fields={formErrors} name="website" />
            </label>
            <label>
              Instagram
              <input value={form.social_instagram}
                onChange={(e) => setForm({ ...form, social_instagram: e.target.value })} />
            </label>
            <label>
              Facebook
              <input value={form.social_facebook}
                onChange={(e) => setForm({ ...form, social_facebook: e.target.value })} />
            </label>
            <label>
              LinkedIn
              <input value={form.social_linkedin}
                onChange={(e) => setForm({ ...form, social_linkedin: e.target.value })} />
            </label>
            <label>
              Estado *
              <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                {COMPANY_STATUS.filter(Boolean).map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
              <FieldError fields={formErrors} name="status" />
            </label>
            <label>
              Origen
              <input value={editing?.origin ?? 'carga_admin'} disabled />
            </label>
            <label>
              Ejecutivo asignado *
              <select value={form.owner} onChange={(e) => setForm({ ...form, owner: e.target.value })}>
                <option value="">Sin asignar</option>
                {!editing && <option value="equitativo">Equitativo</option>}
                {executives.map((e) => (
                  <option key={e.user.id} value={e.user.id}>{e.user.full_name}</option>
                ))}
              </select>
              <FieldError fields={formErrors} name="owner_executive_id" />
            </label>
            {editing && (
              <p className="panel-empty">
                {editing.do_not_contact
                  ? 'Esta empresa está marcada como «No contactar».'
                  : 'Para «No contactar» usa el botón de la fila o de la ficha: pide el motivo.'}
              </p>
            )}
            <div className="panel-actions">
              <button className="btn btn-dark" disabled={busy || form.legal_name.trim().length < 2}
                onClick={() => void saveCompany()}>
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

      {detail && (
        <section className="panel-panel">
          <h2>
            <Eye size={16} aria-hidden="true" /> Ficha · {detail.legal_name}
          </h2>
          <div className="inner">
            <div className="panel-actions">
              <button className="btn btn-outline-dark" onClick={() => openEdit(detail)}>
                <Pencil size={16} aria-hidden="true" /> Editar
              </button>
              {!detail.do_not_contact && (
                <button className="btn btn-outline-dark" onClick={() => void markDoNotContact(detail)}>
                  <UserX size={16} aria-hidden="true" /> Marcar No contactar
                </button>
              )}
              <button className="btn btn-outline-dark" onClick={() => setDetail(null)}>
                Cerrar ficha
              </button>
            </div>

            <h3>Datos</h3>
            <table className="panel-table">
              <tbody>
                <tr><th>Razón social</th><td>{detail.legal_name}</td></tr>
                <tr><th>NIT</th><td>{detail.tax_id || '—'}</td></tr>
                <tr><th>Rubro</th><td>{detail.rubro_name ?? '—'}</td></tr>
                <tr><th>País</th><td>{detail.country}</td></tr>
                <tr><th>Departamento</th><td>{detail.department || '—'}</td></tr>
                <tr><th>Ciudad</th><td>{detail.city || '—'}</td></tr>
                <tr><th>Sitio web</th><td>{detail.website || '—'}</td></tr>
                <tr><th>Redes</th><td>{socialText(detail.social) || '—'}</td></tr>
                <tr>
                  <th>Estado</th>
                  <td>
                    <span className={`panel-badge estado-${detail.status}`}>{detail.status}</span>
                    {detail.do_not_contact && <span className="panel-badge">no contactar</span>}
                  </td>
                </tr>
                <tr><th>Origen</th><td>{detail.origin}</td></tr>
                <tr><th>Ejecutivo</th><td>{executiveName(detail.owner_executive_id)}</td></tr>
                <tr><th>Contacto principal</th><td>{detail.contact?.full_name ?? '—'}</td></tr>
                <tr><th>Última actividad</th><td>{fmtDate(detail.last_activity_at)}</td></tr>
              </tbody>
            </table>

            <h3>Contactos ({detailContacts.length})</h3>
            {detailContacts.length === 0 ? (
              <p className="panel-empty">Sin contactos registrados.</p>
            ) : (
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Nombre</th>
                    <th>Cargo</th>
                    <th>Correo</th>
                    <th>WhatsApp</th>
                    <th>Teléfono</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {detailContacts.map((contact) => (
                    <tr key={contact.id}>
                      <td>
                        {contact.full_name}
                        {contact.is_primary && <span className="panel-badge">principal</span>}
                      </td>
                      <td>{contact.position || '—'}</td>
                      <td>
                        {contact.email ?? '—'}
                        {contact.email && !contact.email_valid && (
                          <span className="panel-badge">correo inválido</span>
                        )}
                      </td>
                      <td>{contact.whatsapp_e164 ?? '—'}</td>
                      <td>{contact.phone ?? '—'}</td>
                      <td></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div className="inner panel-form-grid">
              <label>
                Nombre del contacto *
                <input value={contactForm.full_name}
                  onChange={(e) => setContactForm({ ...contactForm, full_name: e.target.value })} />
              </label>
              <label>
                Cargo
                <input value={contactForm.position}
                  onChange={(e) => setContactForm({ ...contactForm, position: e.target.value })} />
              </label>
              <label>
                Correo
                <input type="email" value={contactForm.email}
                  onChange={(e) => setContactForm({ ...contactForm, email: e.target.value })} />
              </label>
              <label>
                WhatsApp (con prefijo)
                <input value={contactForm.whatsapp}
                  onChange={(e) => setContactForm({ ...contactForm, whatsapp: e.target.value })} />
              </label>
              <label>
                Teléfono
                <input value={contactForm.phone}
                  onChange={(e) => setContactForm({ ...contactForm, phone: e.target.value })} />
              </label>
              <div className="panel-actions">
                <button className="btn btn-dark" disabled={busy || !contactForm.full_name.trim()}
                  onClick={() => void addContact()}>
                  <Plus size={16} aria-hidden="true" /> Agregar contacto
                </button>
              </div>
            </div>

            <h3>Oportunidades ({detailLeads.length})</h3>
            {detailLeads.length === 0 ? (
              <p className="panel-empty">Sin oportunidades para esta empresa.</p>
            ) : (
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Código</th>
                    <th>Etapa</th>
                    <th>Última actividad</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {detailLeads.map((lead) => (
                    <tr key={lead.id}>
                      <td>{lead.code}</td>
                      <td>
                        <span className={`panel-badge estado-${lead.stage}`}>{lead.stage}</span>
                      </td>
                      <td>{fmtDate(lead.last_activity_at)}</td>
                      <td>
                        <a className="btn btn-outline-dark btn-sm"
                          href={`/panel/oportunidad?id=${lead.id}`}>
                          Ver oportunidad
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div className="panel-actions">
              <a className="btn btn-outline-dark" href="/panel/oportunidades">
                Ir a Oportunidades
              </a>
            </div>
          </div>
        </section>
      )}
    </>
  );
}
