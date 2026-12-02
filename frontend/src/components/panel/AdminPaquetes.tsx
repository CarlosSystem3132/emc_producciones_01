/**
 * Paquetes del administrador (docs/03 §3.11): lista, alta y edición con
 * beneficios como lista ordenable, activar/desactivar y reordenar.
 *
 * Un paquete con ventas no se elimina: la API solo ofrece la baja lógica
 * (`DELETE /v1/admin/packages/{id}` lo desactiva) y su historia de precios
 * queda congelada en cada `price_snapshot`.
 */

import { useCallback, useEffect, useState } from 'react';
import { ArrowDown, ArrowUp, CheckCircle2, MinusCircle, Pencil, Plus, XCircle } from 'lucide-react';
import { ApiError, api } from '../../lib/panel/api';

// --- Contratos de la API (backend/app/modules/packages/schemas.py) ---------

interface PackageRow {
  id: string;
  name: string;
  price: string;
  currency: string;
  benefits: string[];
  applies_to: string;
  active: boolean;
  sort_order: number;
  stands_count: number;
}

// --- Constantes -------------------------------------------------------------

const APPLIES_LABEL: Record<string, string> = {
  interior: 'Interior',
  exterior: 'Exterior',
  ambos: 'Interior y exterior',
};

const PROBLEM_TEXT: Record<string, string> = {
  package_exists: 'Ya existe un paquete con ese nombre.',
  package_inactive: 'El paquete ya está inactivo.',
  not_found: 'El paquete ya no existe.',
};

function errorMessage(e: unknown, fallback: string): string {
  if (e instanceof ApiError) return PROBLEM_TEXT[e.code] ?? e.message ?? fallback;
  return e instanceof Error && e.message ? e.message : fallback;
}

function FieldError({ message }: { message?: string }) {
  return message ? <span className="panel-error">{message}</span> : null;
}

// --- Formulario -------------------------------------------------------------

interface PackageForm {
  name: string;
  price: string;
  stands_count: string;
  benefits: string[];
  applies_to: string;
  active: boolean;
  sort_order: string;
}

const EMPTY_FORM: PackageForm = {
  name: '',
  price: '',
  stands_count: '1',
  benefits: [''],
  applies_to: 'ambos',
  active: true,
  sort_order: '0',
};

// --- Pantalla ---------------------------------------------------------------

export default function AdminPaquetes() {
  const [packages, setPackages] = useState<PackageRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const [form, setForm] = useState<PackageForm | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [reordering, setReordering] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const rows = await api.get<PackageRow[]>('/v1/admin/packages');
      setPackages(
        [...rows].sort((a, b) => a.sort_order - b.sort_order || a.name.localeCompare(b.name)),
      );
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cargar los paquetes.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // --- Alta y edición ------------------------------------------------------

  function openCreate() {
    setEditingId(null);
    setFieldErrors({});
    setForm({ ...EMPTY_FORM, benefits: [''], sort_order: String(packages.length) });
  }

  function openEdit(pkg: PackageRow) {
    setEditingId(pkg.id);
    setFieldErrors({});
    setForm({
      name: pkg.name,
      price: String(pkg.price),
      stands_count: String(pkg.stands_count),
      benefits: pkg.benefits.length > 0 ? pkg.benefits.map(String) : [''],
      applies_to: pkg.applies_to,
      active: pkg.active,
      sort_order: String(pkg.sort_order),
    });
  }

  function setBenefit(index: number, value: string) {
    if (!form) return;
    const benefits = [...form.benefits];
    benefits[index] = value;
    setForm({ ...form, benefits });
  }

  function moveBenefit(index: number, delta: number) {
    if (!form) return;
    const target = index + delta;
    if (target < 0 || target >= form.benefits.length) return;
    const benefits = [...form.benefits];
    [benefits[index], benefits[target]] = [benefits[target], benefits[index]];
    setForm({ ...form, benefits });
  }

  async function savePackage() {
    if (!form) return;
    setFieldErrors({});
    const benefits = form.benefits.map((b) => b.trim()).filter((b) => b.length > 0);
    const payload = {
      name: form.name.trim(),
      price: Number(form.price),
      currency: 'USD',
      benefits,
      applies_to: form.applies_to,
      active: form.active,
      sort_order: Number(form.sort_order) || 0,
      stands_count: Number(form.stands_count),
    };
    const errs: Record<string, string> = {};
    if (payload.name.length < 2) errs.name = 'El nombre es obligatorio (mínimo 2 caracteres).';
    if (!(payload.price > 0)) errs.price = 'El precio debe ser mayor que cero.';
    if (!(payload.stands_count >= 1)) errs.stands_count = 'El paquete incluye al menos un stand.';
    if (benefits.length === 0) errs.benefits = 'Agrega al menos un beneficio.';
    if (!['interior', 'exterior', 'ambos'].includes(payload.applies_to)) {
      errs.applies_to = 'Debe ser interior, exterior o ambos.';
    }
    if (Object.keys(errs).length > 0) {
      setFieldErrors(errs);
      return;
    }
    setSaving(true);
    try {
      if (editingId) {
        await api.patch<PackageRow>(`/v1/admin/packages/${editingId}`, payload);
        setNotice(`Paquete «${payload.name}» actualizado.`);
      } else {
        await api.post<PackageRow>('/v1/admin/packages', payload);
        setNotice(`Paquete «${payload.name}» creado.`);
      }
      setForm(null);
      setEditingId(null);
      await load();
    } catch (e) {
      if (e instanceof ApiError) setFieldErrors(e.fields ?? {});
      setError(errorMessage(e, 'No pudimos guardar el paquete.'));
    } finally {
      setSaving(false);
    }
  }

  // --- Activar / desactivar ------------------------------------------------

  async function toggleActive(pkg: PackageRow) {
    const question = pkg.active
      ? `¿Desactivar el paquete «${pkg.name}»? Dejará de ofrecerse en el sitio; las ventas ya registradas no cambian.`
      : `¿Activar el paquete «${pkg.name}»? Volverá a ofrecerse en el sitio.`;
    if (!window.confirm(question)) return;
    setError('');
    try {
      if (pkg.active) {
        // La API no tiene borrado físico: `DELETE` es la baja lógica (active=false).
        await api.delete<PackageRow>(`/v1/admin/packages/${pkg.id}`);
        setNotice(`Paquete «${pkg.name}» desactivado.`);
      } else {
        await api.patch<PackageRow>(`/v1/admin/packages/${pkg.id}`, { active: true });
        setNotice(`Paquete «${pkg.name}» activado.`);
      }
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos cambiar el estado del paquete.'));
    }
  }

  // --- Reordenar -----------------------------------------------------------

  async function movePackage(index: number, delta: number) {
    const target = index + delta;
    if (target < 0 || target >= packages.length) return;
    const current = packages[index];
    const neighbor = packages[target];
    setError('');
    try {
      await api.patch<PackageRow>(`/v1/admin/packages/${current.id}`, {
        sort_order: neighbor.sort_order,
      });
      await api.patch<PackageRow>(`/v1/admin/packages/${neighbor.id}`, {
        sort_order: current.sort_order,
      });
      await load();
    } catch (e) {
      setError(errorMessage(e, 'No pudimos reordenar los paquetes.'));
    }
  }

  // --- Render --------------------------------------------------------------

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Paquetes</h1>
          <p>
            Oro, Platino, Diamante u otros. El precio del paquete incluye sus stands y reemplaza
            su precio: nunca se suman.
          </p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-dark" onClick={openCreate}>
            <Plus size={16} aria-hidden="true" /> Crear paquete
          </button>
          <button className="btn btn-outline-dark"
            onClick={() => setReordering((v) => !v)}>
            {reordering ? 'Terminar reorden' : 'Reordenar'}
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
          <h2>{editingId ? 'Editar paquete' : 'Crear paquete'}</h2>
          <div className="inner panel-form-grid">
            <label>
              Nombre *
              <input value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })} />
              <FieldError message={fieldErrors.name} />
            </label>
            <label>
              Precio total ($us) *
              <input type="number" min="0" step="0.01" value={form.price}
                onChange={(e) => setForm({ ...form, price: e.target.value })} />
              <FieldError message={fieldErrors.price} />
            </label>
            <label>
              Cantidad de stands *
              <input type="number" min="1" step="1" value={form.stands_count}
                onChange={(e) => setForm({ ...form, stands_count: e.target.value })} />
              <FieldError message={fieldErrors.stands_count} />
            </label>
            <label>
              Aplica a *
              <select value={form.applies_to}
                onChange={(e) => setForm({ ...form, applies_to: e.target.value })}>
                <option value="interior">Interior</option>
                <option value="exterior">Exterior</option>
                <option value="ambos">Interior y exterior</option>
              </select>
              <FieldError message={fieldErrors.applies_to} />
            </label>
            <label>
              Orden en el sitio
              <input type="number" step="1" value={form.sort_order}
                onChange={(e) => setForm({ ...form, sort_order: e.target.value })} />
            </label>
            <label>
              Activo *
              <select value={form.active ? '1' : '0'}
                onChange={(e) => setForm({ ...form, active: e.target.value === '1' })}>
                <option value="1">Sí, se ofrece en el sitio</option>
                <option value="0">No, desactivado</option>
              </select>
            </label>

            <div>
              <span className="panel-section-title">Beneficios *</span>
              {form.benefits.map((benefit, index) => (
                <div className="panel-actions" key={index}>
                  <input value={benefit}
                    placeholder={`Beneficio ${index + 1}`}
                    aria-label={`Beneficio ${index + 1}`}
                    onChange={(e) => setBenefit(index, e.target.value)} />
                  <button className="btn btn-outline-dark btn-sm" type="button"
                    disabled={index === 0}
                    onClick={() => moveBenefit(index, -1)}
                    aria-label="Subir beneficio">
                    <ArrowUp size={14} aria-hidden="true" />
                  </button>
                  <button className="btn btn-outline-dark btn-sm" type="button"
                    disabled={index === form.benefits.length - 1}
                    onClick={() => moveBenefit(index, 1)}
                    aria-label="Bajar beneficio">
                    <ArrowDown size={14} aria-hidden="true" />
                  </button>
                  <button className="btn btn-outline-dark btn-sm" type="button"
                    onClick={() =>
                      setForm({
                        ...form,
                        benefits: form.benefits.filter((_, i) => i !== index),
                      })
                    }
                    aria-label="Quitar beneficio">
                    <MinusCircle size={14} aria-hidden="true" />
                  </button>
                </div>
              ))}
              <div className="panel-actions">
                <button className="btn btn-outline-dark btn-sm" type="button"
                  onClick={() => setForm({ ...form, benefits: [...form.benefits, ''] })}>
                  <Plus size={14} aria-hidden="true" /> Agregar beneficio
                </button>
              </div>
              <FieldError message={fieldErrors.benefits} />
            </div>

            <div className="panel-actions">
              <button className="btn btn-dark" disabled={saving} onClick={() => void savePackage()}>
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
              Un paquete con ventas no se elimina: se desactiva y su historia de precios se
              conserva.
            </p>
          </div>
        </section>
      )}

      <section className="panel-panel">
        <h2>Paquetes ({packages.length})</h2>
        <div className="inner">
          {loading ? (
            <p className="panel-empty">Cargando paquetes…</p>
          ) : packages.length === 0 ? (
            <p className="panel-empty">Aún no hay paquetes. Crea el primero (Oro, Platino, Diamante…).</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Orden</th>
                  <th>Nombre</th>
                  <th>Precio</th>
                  <th>Stands</th>
                  <th>Aplica a</th>
                  <th>Beneficios</th>
                  <th>Estado</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {packages.map((pkg, index) => (
                  <tr key={pkg.id}>
                    <td>{pkg.sort_order}</td>
                    <td>{pkg.name}</td>
                    <td>$us {pkg.price}</td>
                    <td>{pkg.stands_count}</td>
                    <td>{APPLIES_LABEL[pkg.applies_to] ?? pkg.applies_to}</td>
                    <td>
                      {pkg.benefits.length === 0 ? (
                        '—'
                      ) : (
                        <ol>
                          {pkg.benefits.map((b, i) => (
                            <li key={i}>{String(b)}</li>
                          ))}
                        </ol>
                      )}
                    </td>
                    <td>
                      <span className={`panel-badge ${pkg.active ? 'estado-disponible' : ''}`}>
                        {pkg.active ? 'activo' : 'desactivado'}
                      </span>
                    </td>
                    <td>
                      <div className="panel-actions">
                        {reordering && (
                          <>
                            <button className="btn btn-outline-dark btn-sm" type="button"
                              disabled={index === 0}
                              onClick={() => void movePackage(index, -1)}
                              aria-label="Subir paquete">
                              <ArrowUp size={14} aria-hidden="true" />
                            </button>
                            <button className="btn btn-outline-dark btn-sm" type="button"
                              disabled={index === packages.length - 1}
                              onClick={() => void movePackage(index, 1)}
                              aria-label="Bajar paquete">
                              <ArrowDown size={14} aria-hidden="true" />
                            </button>
                          </>
                        )}
                        <button className="btn btn-outline-dark btn-sm"
                          onClick={() => openEdit(pkg)}>
                          <Pencil size={14} aria-hidden="true" /> Editar
                        </button>
                        {pkg.active ? (
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => void toggleActive(pkg)}>
                            <XCircle size={14} aria-hidden="true" /> Desactivar
                          </button>
                        ) : (
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => void toggleActive(pkg)}>
                            <CheckCircle2 size={14} aria-hidden="true" /> Activar
                          </button>
                        )}
                      </div>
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
