/**
 * Mi cartera (docs/03 §4.5): empresas propias con alta, importación Excel,
 * «No contactar» y exportación CSV. «Enviar invitación» es de la Fase 3
 * (campañas) y llega con esa fase.
 */

import { useCallback, useEffect, useState } from 'react';
import { Download, FileUp, Plus, UserX } from 'lucide-react';
import {
  confirmImport,
  downloadFile,
  exec,
  publicRubros,
  uploadImport,
} from '../../lib/panel/api';
import type { CompanyOut, ImportDetail, ImportResult } from '../../lib/panel/types';

interface RubroOption {
  id: string;
  name: string;
}

const EMPTY_FORM = {
  legal_name: '',
  tax_id: '',
  rubro_id: '',
  country: 'Bolivia',
  department: '',
  city: '',
  website: '',
  contact_name: '',
  contact_position: '',
  contact_email: '',
  contact_whatsapp: '',
  contact_phone: '',
};

export default function ExecPortfolio() {
  const [companies, setCompanies] = useState<CompanyOut[]>([]);
  const [rubros, setRubros] = useState<RubroOption[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  // Importación (docs/03 §3.4 como asistente).
  const [preview, setPreview] = useState<ImportDetail | null>(null);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);

  const load = useCallback(async () => {
    try {
      const page = await exec.companies();
      setCompanies(page.items);
    } catch {
      setError('No pudimos cargar tu cartera.');
    }
  }, []);

  useEffect(() => {
    void load();
    void publicRubros()
      .then((rows) => setRubros(rows.map((r) => ({ id: r.id, name: r.name }))))
      .catch(() => setRubros([]));
  }, [load]);

  async function createCompany() {
    setSaving(true);
    setError('');
    try {
      await exec.createCompany({
        legal_name: form.legal_name,
        tax_id: form.tax_id || null,
        rubro_id: form.rubro_id || null,
        country: form.country,
        department: form.department,
        city: form.city,
        website: form.website,
        contact: {
          full_name: form.contact_name,
          position: form.contact_position,
          email: form.contact_email || null,
          whatsapp: form.contact_whatsapp || null,
          phone: form.contact_phone || null,
        },
      });
      setForm(EMPTY_FORM);
      setShowForm(false);
      setNotice('Empresa agregada a tu cartera.');
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos crear la empresa.');
    } finally {
      setSaving(false);
    }
  }

  async function markDoNotContact(company: CompanyOut) {
    const reason = window.prompt(`Motivo para «No contactar» (${company.legal_name}):`, '');
    if (!reason || !reason.trim()) return;
    try {
      await exec.doNotContact(company.id, reason.trim());
      setNotice(`«${company.legal_name}» marcada como No contactar.`);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos marcar la empresa.');
    }
  }

  async function onImportFile(file: File | null) {
    if (!file) return;
    setError('');
    setImportResult(null);
    try {
      setPreview(await uploadImport(file));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos leer el archivo.');
    }
  }

  async function onConfirmImport() {
    if (!preview) return;
    try {
      setImportResult(await confirmImport(preview.summary.id));
      setPreview(null);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos confirmar la importación.');
    }
  }

  function exportCsv() {
    const header = ['Razón social', 'Rubro', 'Ciudad', 'Contacto', 'Correo', 'WhatsApp', 'Estado'];
    const rows = companies.map((c) => [
      c.legal_name,
      c.rubro_name ?? '',
      c.city,
      c.contact?.full_name ?? '',
      c.contact?.email ?? '',
      c.contact?.whatsapp_e164 ?? '',
      c.status,
    ]);
    const csv = [header, ...rows]
      .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
      .join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'mi-cartera.csv';
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Mi cartera</h1>
          <p>Empresas asignadas a ti. Solo tú y el administrador las ven.</p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-dark" onClick={() => setShowForm((v) => !v)}>
            <Plus size={16} aria-hidden="true" /> Nueva empresa
          </button>
          <a className="btn btn-outline-dark" href="#importar">
            <FileUp size={16} aria-hidden="true" /> Importar Excel
          </a>
          <button className="btn btn-outline-dark" onClick={exportCsv}>
            <Download size={16} aria-hidden="true" /> Exportar CSV
          </button>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-notice" role="status">{notice}</p>}

      {showForm && (
        <section className="panel-panel">
          <h2>Nueva empresa</h2>
          <div className="inner panel-form-grid">
            <label>
              Razón social *
              <input value={form.legal_name}
                onChange={(e) => setForm({ ...form, legal_name: e.target.value })} />
            </label>
            <label>
              NIT
              <input value={form.tax_id} onChange={(e) => setForm({ ...form, tax_id: e.target.value })} />
            </label>
            <label>
              Rubro
              <select value={form.rubro_id} onChange={(e) => setForm({ ...form, rubro_id: e.target.value })}>
                <option value="">Sin rubro</option>
                {rubros.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </select>
            </label>
            <label>
              País
              <input value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} />
            </label>
            <label>
              Departamento
              <input value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })} />
            </label>
            <label>
              Ciudad
              <input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
            </label>
            <label>
              Sitio web
              <input value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} />
            </label>
            <label>
              Nombre del contacto
              <input value={form.contact_name}
                onChange={(e) => setForm({ ...form, contact_name: e.target.value })} />
            </label>
            <label>
              Cargo
              <input value={form.contact_position}
                onChange={(e) => setForm({ ...form, contact_position: e.target.value })} />
            </label>
            <label>
              Correo
              <input type="email" value={form.contact_email}
                onChange={(e) => setForm({ ...form, contact_email: e.target.value })} />
            </label>
            <label>
              WhatsApp (con prefijo)
              <input value={form.contact_whatsapp}
                onChange={(e) => setForm({ ...form, contact_whatsapp: e.target.value })} />
            </label>
            <label>
              Teléfono
              <input value={form.contact_phone}
                onChange={(e) => setForm({ ...form, contact_phone: e.target.value })} />
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark" disabled={saving || !form.legal_name.trim()}
                onClick={() => void createCompany()}>
                {saving ? 'Guardando…' : 'Guardar'}
              </button>
              <button className="btn btn-outline-dark" onClick={() => setShowForm(false)}>
                Cancelar
              </button>
            </div>
          </div>
        </section>
      )}

      <section className="panel-panel" id="importar">
        <h2>
          <FileUp size={16} aria-hidden="true" /> Importar Excel
        </h2>
        <div className="inner">
          <p>
            Descarga la plantilla, complétala y cárgala. Las filas posibles duplicadas
            van a revisión del administrador.
          </p>
          <div className="panel-actions">
            <button className="btn btn-outline-dark"
              onClick={() => void downloadFile('/v1/exec/imports/template/xlsx', 'plantilla-cartera.xlsx')}>
              <Download size={16} aria-hidden="true" /> Descargar plantilla
            </button>
            <input type="file" accept=".xlsx,.csv"
              onChange={(e) => void onImportFile(e.target.files?.[0] ?? null)} />
          </div>

          {preview && (
            <>
              <p>
                <strong>{preview.summary.filename}:</strong> {preview.summary.ok} válidas ·{' '}
                {preview.summary.duplicates} posibles duplicados · {preview.summary.errors} con error
              </p>
              <div className="panel-actions">
                <button className="btn btn-dark" onClick={() => void onConfirmImport()}>
                  Confirmar importación
                </button>
                <button className="btn btn-outline-dark" onClick={() => setPreview(null)}>
                  Cancelar
                </button>
                {preview.summary.errors > 0 && (
                  <button className="btn btn-outline-dark"
                    onClick={() =>
                      void downloadFile(
                        `/v1/exec/imports/${preview.summary.id}/errors`,
                        `errores-${preview.summary.filename}.xlsx`,
                      )
                    }>
                    Descargar errores
                  </button>
                )}
              </div>
              <ul className="panel-import-rows">
                {preview.rows.slice(0, 20).map((row) => (
                  <li key={row.row_number} className={`fila-${row.result}`}>
                    Fila {row.row_number}: {String(row.data.legal_name ?? '')} —{' '}
                    {row.result === 'ok' ? 'válida' : row.result === 'duplicado' ? 'posible duplicado' : 'con error'}
                    {row.error ? ` (${row.error})` : ''}
                  </li>
                ))}
                {preview.rows.length > 20 && <li>… y {preview.rows.length - 20} filas más.</li>}
              </ul>
            </>
          )}

          {importResult && (
            <p className="panel-notice" role="status">
              Importación confirmada: {importResult.nuevas} nuevas · {importResult.duplicadas} a
              revisión · {importResult.errores} con error · {importResult.sin_contacto} sin datos de
              contacto.
            </p>
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>Empresas ({companies.length})</h2>
        <div className="inner">
          {companies.length === 0 ? (
            <p className="panel-empty">Aún no tienes empresas en tu cartera.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Razón social</th>
                  <th>Rubro</th>
                  <th>Ciudad</th>
                  <th>Contacto</th>
                  <th>Estado</th>
                  <th>Última actividad</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {companies.map((c) => (
                  <tr key={c.id}>
                    <td>{c.legal_name}</td>
                    <td>{c.rubro_name ?? '—'}</td>
                    <td>{c.city || '—'}</td>
                    <td>
                      {c.contact ? (
                        <>
                          {c.contact.full_name}
                          {c.contact.email ? ` · ${c.contact.email}` : ''}
                          {c.contact.whatsapp_e164 ? ` · ${c.contact.whatsapp_e164}` : ''}
                        </>
                      ) : (
                        <em>Sin contacto</em>
                      )}
                    </td>
                    <td>
                      <span className={`panel-badge estado-${c.status}`}>{c.status}</span>
                      {c.do_not_contact && <span className="panel-badge">no contactar</span>}
                    </td>
                    <td>
                      {c.last_activity_at
                        ? new Date(c.last_activity_at).toLocaleDateString('es-BO')
                        : '—'}
                    </td>
                    <td>
                      {!c.do_not_contact && (
                        <button className="btn btn-outline-dark btn-sm"
                          onClick={() => void markDoNotContact(c)}>
                          <UserX size={14} aria-hidden="true" /> No contactar
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </>
  );
}
