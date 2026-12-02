/**
 * Plantillas (docs/03 §3.13 administrador; §4.8 ejecutivo, solo lectura).
 *
 * - Lista: nombre, tipo, canal, versión, predeterminada y estado.
 * - Administrador: «Nueva plantilla», «Editar contenido» (editor por bloques con
 *   «Insertar variable» y cláusulas bloqueadas), «Vista previa», «Publicar
 *   versión», «Restaurar versión», «Marcar como predeterminada», «Duplicar» y
 *   «Archivar»; más la sección «Tema y marca».
 * - Ejecutivo: misma lista, sin edición, con «Vista previa».
 *
 * Contratos usados: `/v1/admin/templates` (GET/POST, `/{id}`, `/{id}/versions`,
 * `/{id}/versions/{vid}/restore`, `/{id}/default`, `/{id}/duplicate`,
 * `/{id}/archive`, `/{id}/preview`), `/v1/exec/templates` (GET y preview) y
 * `/v1/admin/layouts/theme` (GET/PUT).
 */

import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Copy,
  Eye,
  FilePlus2,
  History,
  Palette,
  Save,
  Star,
  UploadCloud,
} from 'lucide-react';
import { api, getUser } from '../../lib/panel/api';
import {
  TEMPLATE_KINDS,
  TEMPLATE_STATUS_LABELS,
  fieldsOf,
  messageOf,
  previewTemplate,
  openPdfBlob,
  validateBlocks,
  type TemplateBlock,
  type TemplateDetail,
  type TemplateKind,
  type TemplatePreview,
  type TemplateRow,
  type TemplateVersionOut,
  type ThemeOut,
} from '../../lib/panel/documentos';
import BloquesEditor from './BloquesEditor';

const KIND_OPTIONS = Object.entries(TEMPLATE_KINDS) as Array<[TemplateKind, (typeof TEMPLATE_KINDS)[TemplateKind]]>;

export default function PlantillasPanel() {
  const role = typeof window === 'undefined' ? null : getUser()?.role;
  if (role === 'admin') return <AdminPlantillas />;
  return <LecturaPlantillas />;
}

// --- Vista común: lista de plantillas ----------------------------------------

interface ListaProps {
  rows: TemplateRow[];
  onPreview: (row: TemplateRow) => void;
  extraActions?: (row: TemplateRow) => React.ReactNode;
}

function ListaPlantillas({ rows, onPreview, extraActions }: ListaProps) {
  return (
    <section className="panel-panel">
      <h2>Plantillas ({rows.length})</h2>
      <div className="inner">
        {rows.length === 0 ? (
          <p className="panel-empty">No hay plantillas cargadas.</p>
        ) : (
          <table className="panel-table">
            <thead>
              <tr>
                <th>Nombre</th>
                <th>Tipo</th>
                <th>Canal</th>
                <th>Versión</th>
                <th>Predeterminada</th>
                <th>Estado</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>{row.name}</td>
                  <td>{TEMPLATE_KINDS[row.kind]?.label ?? row.kind}</td>
                  <td>{row.channel === 'pdf' ? `PDF (${row.layout_ref ?? '—'})` : 'Correo (texto)'}</td>
                  <td>{row.version != null ? `v${row.version}` : '—'}</td>
                  <td>
                    <span className={`panel-badge ${row.is_default ? 'estado-disponible' : ''}`}>
                      {row.is_default ? 'sí' : 'no'}
                    </span>
                  </td>
                  <td>
                    <span
                      className={`panel-badge ${
                        row.status === 'activa'
                          ? 'estado-disponible'
                          : row.status === 'archivada'
                            ? 'estado-cancelado'
                            : 'estado-bloqueado_temporal'
                      }`}
                    >
                      {TEMPLATE_STATUS_LABELS[row.status] ?? row.status}
                    </span>
                  </td>
                  <td>
                    <div className="panel-actions">
                      <button className="btn btn-outline-dark btn-sm" onClick={() => onPreview(row)}>
                        <Eye size={14} aria-hidden="true" /> Vista previa
                      </button>
                      {extraActions?.(row)}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}

// --- Ejecutivo: solo lectura (docs/03 §4.8) ----------------------------------

function LecturaPlantillas() {
  const [rows, setRows] = useState<TemplateRow[]>([]);
  const [error, setError] = useState('');
  const [preview, setPreview] = useState<TemplatePreview | null>(null);
  const [previewName, setPreviewName] = useState('');

  const load = useCallback(async () => {
    try {
      setRows(await api.get<TemplateRow[]>('/v1/exec/templates'));
    } catch (e) {
      setError(messageOf(e, 'No pudimos cargar las plantillas.'));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function ver(row: TemplateRow) {
    setError('');
    setPreview(null);
    try {
      const out = await previewTemplate('ejecutivo', row.id, row.current_version_id);
      setPreview(out);
      setPreviewName(row.name);
      if (out.kind === 'pdf') openPdfBlob(out.blob);
    } catch (e) {
      setError(messageOf(e, 'No pudimos generar la vista previa.'));
    }
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Plantillas</h1>
          <p>
            Plantillas del administrador (solo lectura). Los ejecutivos no crean ni editan
            plantillas.
          </p>
        </div>
      </div>

      {error && (
        <p className="panel-error" role="alert">
          {error}
        </p>
      )}

      {preview?.kind === 'texto' && (
        <section className="panel-panel">
          <h2>
            <Eye size={16} aria-hidden="true" /> Vista previa: {previewName}
          </h2>
          <div className="inner">
            <p>
              <strong>Asunto:</strong> {preview.subject}
            </p>
            <p className="field-hint">{preview.body}</p>
            <div className="panel-actions">
              <button className="btn btn-outline-dark" onClick={() => setPreview(null)}>
                Cerrar
              </button>
            </div>
          </div>
        </section>
      )}
      {preview?.kind === 'pdf' && (
        <p className="panel-notice" role="status">
          La vista previa del PDF de «{previewName}» se abrió en una pestaña nueva.
        </p>
      )}

      <ListaPlantillas rows={rows} onPreview={(row) => void ver(row)} />
    </>
  );
}

// --- Administrador (docs/03 §3.13) -------------------------------------------

interface NuevaForm {
  kind: TemplateKind;
  name: string;
  layout_ref: 'membrete' | 'invitacion' | '';
  subject: string;
  is_default: boolean;
}

const EMPTY_NUEVA: NuevaForm = {
  kind: 'constancia',
  name: '',
  layout_ref: 'membrete',
  subject: '',
  is_default: false,
};

interface ThemeForm {
  marca_nombre: string;
  marca_subtitulo: string;
  marca_firma_pie: string;
  pagina: string;
  logo_key: string;
  color_dorado: string;
  color_ondas: string;
}

function themeToForm(theme: ThemeOut['theme']): ThemeForm {
  return {
    marca_nombre: theme.marca_nombre ?? '',
    marca_subtitulo: theme.marca_subtitulo ?? '',
    marca_firma_pie: theme.marca_firma_pie ?? '',
    pagina: theme.pagina ?? 'letter',
    logo_key: theme.logo_key ?? '',
    color_dorado: theme.color_dorado ?? '#F5B301',
    color_ondas: theme.color_ondas ?? '#3A3A3A',
  };
}

function AdminPlantillas() {
  const [rows, setRows] = useState<TemplateRow[]>([]);
  const [includeArchived, setIncludeArchived] = useState(false);
  const [kindFilter, setKindFilter] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  // Nueva plantilla.
  const [showNueva, setShowNueva] = useState(false);
  const [nueva, setNueva] = useState<NuevaForm>(EMPTY_NUEVA);
  const [saving, setSaving] = useState(false);

  // Editor.
  const [detail, setDetail] = useState<TemplateDetail | null>(null);
  const [blocks, setBlocks] = useState<TemplateBlock[]>([]);
  const [subject, setSubject] = useState('');
  const [versions, setVersions] = useState<TemplateVersionOut[]>([]);
  const [showVersions, setShowVersions] = useState(false);

  // Vista previa y tema.
  const [preview, setPreview] = useState<TemplatePreview | null>(null);
  const [previewName, setPreviewName] = useState('');
  const [theme, setTheme] = useState<ThemeOut | null>(null);
  const [themeForm, setThemeForm] = useState<ThemeForm | null>(null);

  const load = useCallback(async () => {
    try {
      const query = new URLSearchParams();
      if (kindFilter) query.set('kind', kindFilter);
      if (includeArchived) query.set('include_archived', 'true');
      const suffix = query.toString() ? `?${query}` : '';
      setRows(await api.get<TemplateRow[]>(`/v1/admin/templates${suffix}`));
    } catch (e) {
      setError(messageOf(e, 'No pudimos cargar las plantillas.'));
    }
  }, [kindFilter, includeArchived]);

  const loadTheme = useCallback(async () => {
    try {
      const out = await api.get<ThemeOut>('/v1/admin/layouts/theme');
      setTheme(out);
      setThemeForm(themeToForm(out.theme));
    } catch (e) {
      setError(messageOf(e, 'No pudimos cargar el tema y la marca.'));
    }
  }, []);

  useEffect(() => {
    void load();
    void loadTheme();
  }, [load, loadTheme]);

  function handleError(e: unknown, fallback: string) {
    setFieldErrors(fieldsOf(e));
    setError(messageOf(e, fallback));
  }

  async function crearPlantilla() {
    setSaving(true);
    setError('');
    setFieldErrors({});
    const info = TEMPLATE_KINDS[nueva.kind];
    try {
      const created = await api.post<TemplateRow>('/v1/admin/templates', {
        kind: nueva.kind,
        name: nueva.name.trim(),
        layout_ref: info.channel === 'pdf' ? nueva.layout_ref || info.layout : null,
        subject: info.channel === 'correo_texto' ? nueva.subject.trim() : nueva.subject.trim() || null,
        is_default: nueva.is_default,
      });
      setNotice(`Plantilla «${created.name}» creada. Publica una versión para activarla.`);
      setShowNueva(false);
      setNueva(EMPTY_NUEVA);
      await load();
      await abrirEditor(created.id);
    } catch (e) {
      handleError(e, 'No pudimos crear la plantilla.');
    } finally {
      setSaving(false);
    }
  }

  async function abrirEditor(templateId: string) {
    setError('');
    setFieldErrors({});
    try {
      const out = await api.get<TemplateDetail>(`/v1/admin/templates/${templateId}`);
      setDetail(out);
      setBlocks(out.body ?? []);
      setSubject(out.subject ?? '');
      setVersions([]);
      setShowVersions(false);
    } catch (e) {
      handleError(e, 'No pudimos abrir el editor de la plantilla.');
    }
  }

  async function publicarVersion() {
    if (!detail) return;
    setSaving(true);
    setError('');
    setFieldErrors({});
    try {
      await api.post<TemplateVersionOut>(`/v1/admin/templates/${detail.id}/versions`, {
        subject,
        body: blocks,
      });
      setNotice(`Versión publicada de «${detail.name}».`);
      await load();
      await abrirEditor(detail.id);
    } catch (e) {
      handleError(e, 'No pudimos publicar la versión.');
    } finally {
      setSaving(false);
    }
  }

  async function cargarVersiones(row: TemplateRow) {
    setError('');
    try {
      setVersions(await api.get<TemplateVersionOut[]>(`/v1/admin/templates/${row.id}/versions`));
      setShowVersions(true);
    } catch (e) {
      handleError(e, 'No pudimos cargar las versiones.');
    }
  }

  async function restaurarVersion(templateId: string, versionId: string) {
    setError('');
    try {
      await api.post(`/v1/admin/templates/${templateId}/versions/${versionId}/restore`);
      setNotice('Versión restaurada: volvió a ser la versión vigente.');
      setShowVersions(false);
      await load();
    } catch (e) {
      handleError(e, 'No pudimos restaurar la versión.');
    }
  }

  async function ver(row: TemplateRow) {
    setError('');
    setPreview(null);
    try {
      const out = await previewTemplate('admin', row.id, row.current_version_id);
      setPreview(out);
      setPreviewName(row.name);
      if (out.kind === 'pdf') openPdfBlob(out.blob);
    } catch (e) {
      handleError(e, 'No pudimos generar la vista previa.');
    }
  }

  async function accionSimple(path: string, confirmText?: string, okText?: string) {
    if (confirmText && !window.confirm(confirmText)) return;
    setError('');
    try {
      await api.post(path);
      setNotice(okText ?? 'Operación realizada.');
      await load();
    } catch (e) {
      handleError(e, 'No pudimos completar la operación.');
    }
  }

  async function guardarTema() {
    if (!themeForm) return;
    setSaving(true);
    setError('');
    setFieldErrors({});
    try {
      const out = await api.put<ThemeOut>('/v1/admin/layouts/theme', themeForm);
      setTheme(out);
      setThemeForm(themeToForm(out.theme));
      setNotice(`Tema publicado (versión ${out.version}).`);
    } catch (e) {
      handleError(e, 'No pudimos publicar el tema.');
    } finally {
      setSaving(false);
    }
  }

  async function previsualizarTema() {
    setError('');
    // La vista previa usa el tema publicado: se renderiza una plantilla PDF activa.
    const candidata =
      rows.find((r) => r.channel === 'pdf' && r.status === 'activa') ??
      rows.find((r) => r.channel === 'pdf');
    if (!candidata) {
      setNotice('No hay plantillas PDF para previsualizar el tema.');
      return;
    }
    try {
      const out = await previewTemplate('admin', candidata.id, candidata.current_version_id);
      setPreview(out);
      setPreviewName(`Tema · ${candidata.name}`);
      if (out.kind === 'pdf') openPdfBlob(out.blob);
    } catch (e) {
      handleError(e, 'No pudimos previsualizar el tema.');
    }
  }

  const nuevaInfo = TEMPLATE_KINDS[nueva.kind];
  const editorIssues = useMemo(
    () => (detail ? validateBlocks(blocks, detail.kind) : []),
    [detail, blocks],
  );

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Plantillas</h1>
          <p>
            Cuerpos de constancias, propuestas, contratos, invitaciones y correos; versiones
            inmutables y tema de marca de los PDF.
          </p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-dark" onClick={() => setShowNueva((v) => !v)}>
            <FilePlus2 size={16} aria-hidden="true" /> Nueva plantilla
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
      {Object.keys(fieldErrors).length > 0 && (
        <ul className="panel-error" role="alert">
          {Object.entries(fieldErrors).map(([field, message]) => (
            <li key={field}>
              {field}: {message}
            </li>
          ))}
        </ul>
      )}

      {showNueva && (
        <section className="panel-panel">
          <h2>Nueva plantilla</h2>
          <div className="inner panel-form-grid">
            <label>
              Tipo *
              <select
                value={nueva.kind}
                onChange={(e) => {
                  const kind = e.target.value as TemplateKind;
                  setNueva({
                    ...nueva,
                    kind,
                    layout_ref: (TEMPLATE_KINDS[kind].layout ?? 'membrete') as 'membrete' | 'invitacion',
                  });
                }}
              >
                {KIND_OPTIONS.map(([value, info]) => (
                  <option key={value} value={value}>
                    {info.label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Nombre *
              <input
                value={nueva.name}
                maxLength={120}
                onChange={(e) => setNueva({ ...nueva, name: e.target.value })}
              />
              {fieldErrors.name && <span className="field-hint">{fieldErrors.name}</span>}
            </label>
            {nuevaInfo.channel === 'pdf' && (
              <label>
                Layout *
                <select
                  value={nueva.layout_ref}
                  onChange={(e) =>
                    setNueva({ ...nueva, layout_ref: e.target.value as 'membrete' | 'invitacion' })
                  }
                >
                  <option value="membrete">Membrete (constancia, propuesta, contrato)</option>
                  <option value="invitacion">Invitación (una hoja)</option>
                </select>
              </label>
            )}
            {nuevaInfo.channel === 'correo_texto' && (
              <label>
                Asunto
                <input
                  value={nueva.subject}
                  maxLength={255}
                  onChange={(e) => setNueva({ ...nueva, subject: e.target.value })}
                />
              </label>
            )}
            <label className="panel-filter-check">
              <input
                type="checkbox"
                checked={nueva.is_default}
                onChange={(e) => setNueva({ ...nueva, is_default: e.target.checked })}
              />{' '}
              Predeterminada para este tipo
            </label>
            <div className="panel-actions">
              <button
                className="btn btn-dark"
                disabled={saving || nueva.name.trim().length < 3}
                onClick={() => void crearPlantilla()}
              >
                <Save size={16} aria-hidden="true" /> {saving ? 'Guardando…' : 'Crear plantilla'}
              </button>
              <button className="btn btn-outline-dark" onClick={() => setShowNueva(false)}>
                Cancelar
              </button>
            </div>
          </div>
        </section>
      )}

      <div className="panel-filters">
        <label>
          Tipo
          <select value={kindFilter} onChange={(e) => setKindFilter(e.target.value)}>
            <option value="">Todos</option>
            {KIND_OPTIONS.map(([value, info]) => (
              <option key={value} value={value}>
                {info.label}
              </option>
            ))}
          </select>
        </label>
        <label className="panel-filter-check">
          <input
            type="checkbox"
            checked={includeArchived}
            onChange={(e) => setIncludeArchived(e.target.checked)}
          />{' '}
          Incluir archivadas
        </label>
      </div>

      {preview?.kind === 'texto' && (
        <section className="panel-panel">
          <h2>
            <Eye size={16} aria-hidden="true" /> Vista previa: {previewName}
          </h2>
          <div className="inner">
            <p>
              <strong>Asunto:</strong> {preview.subject}
            </p>
            <p className="field-hint">{preview.body}</p>
            <div className="panel-actions">
              <button className="btn btn-outline-dark" onClick={() => setPreview(null)}>
                Cerrar
              </button>
            </div>
          </div>
        </section>
      )}
      {preview?.kind === 'pdf' && (
        <p className="panel-notice" role="status">
          La vista previa del PDF de «{previewName}» se abrió en una pestaña nueva.
        </p>
      )}

      <ListaPlantillas
        rows={rows}
        onPreview={(row) => void ver(row)}
        extraActions={(row) => (
          <>
            <button className="btn btn-outline-dark btn-sm" onClick={() => void abrirEditor(row.id)}>
              Editar contenido
            </button>
            <button
              className="btn btn-outline-dark btn-sm"
              onClick={() => void cargarVersiones(row)}
            >
              <History size={14} aria-hidden="true" /> Restaurar versión
            </button>
            <button
              className="btn btn-outline-dark btn-sm"
              onClick={() =>
                void accionSimple(
                  `/v1/admin/templates/${row.id}/default`,
                  `¿Marcar «${row.name}» como predeterminada de su tipo?`,
                  'Plantilla marcada como predeterminada.',
                )
              }
            >
              <Star size={14} aria-hidden="true" /> Marcar como predeterminada
            </button>
            <button
              className="btn btn-outline-dark btn-sm"
              onClick={() =>
                void accionSimple(
                  `/v1/admin/templates/${row.id}/duplicate`,
                  undefined,
                  'Plantilla duplicada.',
                )
              }
            >
              <Copy size={14} aria-hidden="true" /> Duplicar
            </button>
            <button
              className="btn btn-outline-dark btn-sm"
              onClick={() =>
                void accionSimple(
                  `/v1/admin/templates/${row.id}/archive`,
                  `¿Archivar «${row.name}»? Dejará de usarse en documentos nuevos.`,
                  'Plantilla archivada.',
                )
              }
            >
              Archivar
            </button>
          </>
        )}
      />

      {showVersions && (
        <section className="panel-panel">
          <h2>
            <History size={16} aria-hidden="true" /> Versiones publicadas
          </h2>
          <div className="inner">
            {versions.length === 0 ? (
              <p className="panel-empty">Esta plantilla todavía no tiene versiones.</p>
            ) : (
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Versión</th>
                    <th>Asunto</th>
                    <th>Variables usadas</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {versions.map((v) => (
                    <tr key={v.id}>
                      <td>v{v.version}</td>
                      <td>{v.subject || '—'}</td>
                      <td>{v.variables_used.join(', ') || '—'}</td>
                      <td>
                        <button
                          className="btn btn-outline-dark btn-sm"
                          onClick={() => void restaurarVersion(v.template_id, v.id)}
                        >
                          Restaurar versión
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div className="panel-actions">
              <button className="btn btn-outline-dark" onClick={() => setShowVersions(false)}>
                Cerrar
              </button>
            </div>
          </div>
        </section>
      )}

      {detail && (
        <section className="panel-panel">
          <h2>
            Editar contenido · {detail.name} ({TEMPLATE_KINDS[detail.kind]?.label ?? detail.kind})
          </h2>
          <div className="inner">
            {detail.status === 'archivada' && (
              <p className="panel-error" role="alert">
                La plantilla está archivada: restáurala con «Restaurar versión» antes de publicar.
              </p>
            )}
            <BloquesEditor
              kind={detail.kind}
              blocks={blocks}
              onChange={setBlocks}
              originalBlocks={detail.body ?? []}
              subject={subject}
              onSubjectChange={setSubject}
              showSubject={detail.channel === 'correo_texto'}
            />
            {editorIssues.length > 0 && (
              <p className="panel-error" role="alert">
                Hay {editorIssues.length} problema(s) en los bloques: «Publicar versión» se
                rechazará hasta corregirlos.
              </p>
            )}
            <div className="panel-actions">
              <button
                className="btn btn-dark"
                disabled={saving || blocks.length === 0 || editorIssues.length > 0}
                onClick={() => void publicarVersion()}
              >
                <UploadCloud size={16} aria-hidden="true" />{' '}
                {saving ? 'Publicando…' : 'Publicar versión'}
              </button>
              <button
                className="btn btn-outline-dark"
                onClick={() => void ver(detail)}
                disabled={!detail.current_version_id}
              >
                <Eye size={16} aria-hidden="true" /> Vista previa
              </button>
              <button className="btn btn-outline-dark" onClick={() => setDetail(null)}>
                Cerrar editor
              </button>
            </div>
          </div>
        </section>
      )}

      <section className="panel-panel">
        <h2>
          <Palette size={16} aria-hidden="true" /> Tema y marca (solo administrador)
        </h2>
        <div className="inner panel-form-grid">
          <p className="field-hint">
            Encabezado y pie de los PDF EXPOINCO. Las tipografías (Montserrat y Fira Sans) no se
            cambian. Los colores por defecto son el dorado #F5B301 y el oscuro de ondas #3A3A3A.
            Versión publicada: {theme ? `v${theme.version}` : '—'}.
          </p>
          {themeForm && (
            <>
              <label>
                Marca · nombre (`marca.nombre`)
                <input
                  value={themeForm.marca_nombre}
                  maxLength={120}
                  onChange={(e) => setThemeForm({ ...themeForm, marca_nombre: e.target.value })}
                />
              </label>
              <label>
                Marca · subtítulo (`marca.subtitulo`)
                <input
                  value={themeForm.marca_subtitulo}
                  maxLength={120}
                  onChange={(e) => setThemeForm({ ...themeForm, marca_subtitulo: e.target.value })}
                />
              </label>
              <label>
                Marca · firma del pie (`marca.firma_pie`)
                <input
                  value={themeForm.marca_firma_pie}
                  maxLength={160}
                  onChange={(e) => setThemeForm({ ...themeForm, marca_firma_pie: e.target.value })}
                />
              </label>
              <label>
                Página
                <select
                  value={themeForm.pagina}
                  onChange={(e) => setThemeForm({ ...themeForm, pagina: e.target.value })}
                >
                  <option value="letter">Carta (215,9 × 279,4 mm)</option>
                  <option value="A4">A4 (210 × 297 mm)</option>
                </select>
              </label>
              <label>
                Logo (clave en el almacenamiento de archivos)
                <input
                  value={themeForm.logo_key}
                  maxLength={120}
                  onChange={(e) => setThemeForm({ ...themeForm, logo_key: e.target.value })}
                />
              </label>
              <label>
                Color dorado
                <input
                  type="color"
                  value={themeForm.color_dorado}
                  onChange={(e) => setThemeForm({ ...themeForm, color_dorado: e.target.value })}
                />
              </label>
              <label>
                Color oscuro de ondas
                <input
                  type="color"
                  value={themeForm.color_ondas}
                  onChange={(e) => setThemeForm({ ...themeForm, color_ondas: e.target.value })}
                />
              </label>
            </>
          )}
          <div className="panel-actions">
            <button className="btn btn-dark" disabled={saving} onClick={() => void guardarTema()}>
              <Save size={16} aria-hidden="true" /> {saving ? 'Publicando…' : 'Publicar tema'}
            </button>
            <button className="btn btn-outline-dark" onClick={() => void previsualizarTema()}>
              <Eye size={16} aria-hidden="true" /> Vista previa
            </button>
          </div>
          <p className="field-hint">
            La vista previa renderiza una plantilla PDF con el tema publicado; «Publicar tema»
            aplica los cambios a los documentos siguientes.
          </p>
        </div>
      </section>
    </>
  );
}
