/**
 * Importar (docs/03 §3.4): asistente de carga de cartera para el administrador.
 *
 * Pasos: (1) plantilla Excel y zona de carga (.xlsx/.csv, máx. 5 MB) —
 * (2) columnas reconocidas y destino de «Asignar a» — (3) vista previa con
 * filas válidas, con error y posibles duplicados (motivo por fila) —
 * (4) confirmación y resumen con «Ver empresas importadas».
 *
 * El backend asocia las columnas por alias (`imports.service.map_headers`), así
 * que el paso 2 muestra el reconocimiento detectado en lugar de un mapeo
 * manual: la API de carga no expone `column_map`.
 */

import { useEffect, useMemo, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Building2,
  CheckCircle2,
  Download,
  FileUp,
  UploadCloud,
} from 'lucide-react';
import { api, apiUrl, ApiError, downloadFile, getToken } from '../../lib/panel/api';

// --- Contratos (backend/app/modules/imports/schemas.py) ----------------------

type RowResult = 'ok' | 'duplicado' | 'error';

interface ImportRowOut {
  row_number: number;
  result: RowResult;
  error: string;
  data: Record<string, unknown>;
}

interface ImportOut {
  id: string;
  filename: string;
  status: string;
  total: number;
  ok: number;
  duplicates: number;
  errors: number;
  created_at: string;
}

interface ImportDetail {
  summary: ImportOut;
  rows: ImportRowOut[];
}

interface ImportSummaryOut {
  nuevas: number;
  duplicadas: number;
  errores: number;
  sin_contacto: number;
}

/** `assign_to`: «equitativo», «sin_asignar» o el id del ejecutivo. */
interface ConfirmRequest {
  assign_to: string;
}

interface ExecutiveUserOut {
  user: { id: string; full_name: string; status: string };
}

// --- Constantes -------------------------------------------------------------

const MAX_FILE_BYTES = 5 * 1024 * 1024;

/** Campos que el backend reconoce en la plantilla (docs/03 §3.4). */
const FIELD_LABELS: Record<string, string> = {
  legal_name: 'Razón social',
  rubro: 'Rubro',
  contact_name: 'Nombre del contacto',
  position: 'Cargo',
  email: 'Correo',
  whatsapp: 'WhatsApp',
  phone: 'Teléfono',
  city: 'Ciudad',
  country: 'País',
  department: 'Departamento',
};

const RESULT_LABELS: Record<RowResult, string> = {
  ok: 'Válida',
  duplicado: 'Posible duplicado',
  error: 'Con error',
};

const RESULT_PILL: Record<RowResult, string> = {
  ok: 'pill disponible',
  duplicado: 'pill bloqueado_temporal',
  error: 'pill vendido',
};

const STEP_TITLES: Record<number, string> = {
  1: 'Carga del archivo',
  2: 'Columnas y asignación',
  3: 'Vista previa',
  4: 'Resumen',
};

// --- Helpers ----------------------------------------------------------------

function textOf(data: Record<string, unknown>, key: string): string {
  const value = data[key];
  return typeof value === 'string' ? value : value == null ? '' : String(value);
}

function messageOf(e: unknown, fallback: string): string {
  return e instanceof Error ? e.message : fallback;
}

function fieldsOf(e: unknown): Record<string, string> {
  return e instanceof ApiError ? e.fields : {};
}

/** Sube el archivo a `/v1/admin/imports` (patrón de `uploadImport`, FormData autenticado). */
async function uploadAdminImport(file: File): Promise<ImportDetail> {
  const form = new FormData();
  form.append('file', file);
  const headers: Record<string, string> = { Accept: 'application/json' };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const response = await fetch(apiUrl('/v1/admin/imports'), {
    method: 'POST',
    headers,
    body: form,
    credentials: 'include',
  });
  if (!response.ok) {
    let detail = 'No pudimos leer el archivo.';
    let code = 'error';
    let errors: Record<string, string> | undefined;
    if ((response.headers.get('content-type') ?? '').includes('json')) {
      try {
        const parsed = (await response.json()) as {
          detail?: string;
          code?: string;
          errors?: Record<string, string>;
        };
        detail = String(parsed.detail ?? detail);
        code = String(parsed.code ?? code);
        errors = parsed.errors;
      } catch {
        // Respuesta ilegible: se conserva el problema genérico.
      }
    }
    throw new ApiError({ status: response.status, code, title: 'Error', detail, errors });
  }
  return (await response.json()) as ImportDetail;
}

// --- Pantalla ---------------------------------------------------------------

export default function AdminImportar() {
  const [step, setStep] = useState(1);
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<ImportDetail | null>(null);
  const [assignTo, setAssignTo] = useState('equitativo');
  const [executives, setExecutives] = useState<ExecutiveUserOut[]>([]);
  const [resultFilter, setResultFilter] = useState<RowResult | 'todas'>('todas');
  const [visibleRows, setVisibleRows] = useState(100);
  const [summary, setSummary] = useState<ImportSummaryOut | null>(null);

  useEffect(() => {
    void api
      .get<ExecutiveUserOut[]>('/v1/admin/executives')
      .then((rows) => setExecutives(rows.filter((e) => e.user.status === 'activo')))
      .catch(() => setExecutives([]));
  }, []);

  /** Columnas del archivo que el backend reconoció (por alias de encabezado). */
  const detectedFields = useMemo(() => {
    if (!preview) return [];
    const keys = new Set<string>();
    for (const row of preview.rows) {
      for (const key of Object.keys(row.data)) keys.add(key);
    }
    return Object.keys(FIELD_LABELS).filter((key) => keys.has(key));
  }, [preview]);

  const filteredRows = useMemo(() => {
    if (!preview) return [];
    return resultFilter === 'todas'
      ? preview.rows
      : preview.rows.filter((row) => row.result === resultFilter);
  }, [preview, resultFilter]);

  async function onFile(file: File | null) {
    if (!file) return;
    setError('');
    setFieldErrors({});
    setSummary(null);
    const name = file.name.toLowerCase();
    if (!name.endsWith('.xlsx') && !name.endsWith('.csv')) {
      setError('Formato no admitido: usa un archivo .xlsx o .csv.');
      return;
    }
    if (file.size > MAX_FILE_BYTES) {
      setError('El archivo supera el máximo de 5 MB.');
      return;
    }
    setBusy(true);
    try {
      const detail = await uploadAdminImport(file);
      setPreview(detail);
      setResultFilter('todas');
      setVisibleRows(100);
      setStep(2);
    } catch (e) {
      setError(messageOf(e, 'No pudimos leer el archivo.'));
      setFieldErrors(fieldsOf(e));
    } finally {
      setBusy(false);
    }
  }

  async function onConfirm() {
    if (!preview) return;
    const ok = window.confirm(
      '¿Confirmar la importación? Se crearán las empresas y contactos de las filas válidas; ' +
        'los posibles duplicados irán a la cola de revisión.',
    );
    if (!ok) return;
    setBusy(true);
    setError('');
    setFieldErrors({});
    try {
      const payload: ConfirmRequest = { assign_to: assignTo };
      const result = await api.post<ImportSummaryOut>(
        `/v1/admin/imports/${preview.summary.id}/confirm`,
        payload,
      );
      setSummary(result);
      setStep(4);
    } catch (e) {
      setError(messageOf(e, 'No pudimos confirmar la importación.'));
      setFieldErrors(fieldsOf(e));
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setPreview(null);
    setSummary(null);
    setStep(1);
    setError('');
    setFieldErrors({});
    setAssignTo('equitativo');
    setResultFilter('todas');
    setVisibleRows(100);
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Importar</h1>
          <p>Carga masiva de empresas y contactos desde Excel o CSV.</p>
        </div>
        <div className="panel-actions">
          <button
            className="btn btn-outline-dark"
            onClick={() => void downloadFile('/v1/admin/imports/template/xlsx', 'plantilla-cartera.xlsx')}
          >
            <Download size={16} aria-hidden="true" /> Descargar plantilla Excel
          </button>
        </div>
      </div>

      <p className="field-hint">
        Paso {step} de 4 · {STEP_TITLES[step]}
      </p>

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

      {step === 1 && (
        <section className="panel-panel">
          <h2>
            <FileUp size={16} aria-hidden="true" /> 1. Carga del archivo
          </h2>
          <div className="inner">
            <p>
              Descarga la plantilla, complétala y cárgala. Columnas: razón social, rubro,
              nombre del contacto, cargo, correo, WhatsApp, teléfono, ciudad (país y
              departamento opcionales). Formatos <strong>.xlsx</strong> o <strong>.csv</strong>,
              máximo 5 MB.
            </p>
            <div className="panel-actions">
              <button
                className="btn btn-outline-dark"
                onClick={() => void downloadFile('/v1/admin/imports/template/xlsx', 'plantilla-cartera.xlsx')}
              >
                <Download size={16} aria-hidden="true" /> Descargar plantilla Excel
              </button>
              <input
                type="file"
                accept=".xlsx,.csv"
                disabled={busy}
                onChange={(e) => void onFile(e.target.files?.[0] ?? null)}
              />
            </div>
            {busy && <p className="panel-empty">Leyendo el archivo…</p>}
          </div>
        </section>
      )}

      {step === 2 && preview && (
        <section className="panel-panel">
          <h2>
            <UploadCloud size={16} aria-hidden="true" /> 2. Columnas y asignación
          </h2>
          <div className="inner">
            <p>
              <strong>{preview.summary.filename}:</strong> {preview.summary.total} filas leídas.
              Las columnas se asocian automáticamente por su encabezado (usa la plantilla); las
              columnas no reconocidas se ignoran y la razón social es obligatoria.
            </p>
            <p>
              <strong>Columnas reconocidas:</strong>{' '}
              {detectedFields.length > 0
                ? detectedFields.map((key) => FIELD_LABELS[key]).join(' · ')
                : 'ninguna'}
            </p>
            <div className="panel-form">
              <div className="panel-field">
                <label htmlFor="import-assign">Asignar a</label>
                <select
                  id="import-assign"
                  value={assignTo}
                  onChange={(e) => setAssignTo(e.target.value)}
                >
                  <option value="equitativo">Equitativo entre ejecutivos activos</option>
                  <option value="sin_asignar">Sin asignar</option>
                  {executives.map((e) => (
                    <option key={e.user.id} value={e.user.id}>
                      {e.user.full_name}
                    </option>
                  ))}
                </select>
                <span className="field-hint">
                  El destino se aplica al confirmar la importación. Los posibles duplicados van a
                  la cola de revisión del administrador.
                </span>
              </div>
            </div>
            <div className="panel-actions">
              <button className="btn btn-primary" onClick={() => setStep(3)}>
                Ver vista previa <ArrowRight size={16} aria-hidden="true" />
              </button>
              <button className="btn btn-ghost" onClick={reset}>
                Cancelar
              </button>
            </div>
          </div>
        </section>
      )}

      {step === 3 && preview && (
        <section className="panel-panel">
          <h2>
            <CheckCircle2 size={16} aria-hidden="true" /> 3. Vista previa
          </h2>
          <div className="inner">
            <p>
              {preview.summary.ok} válidas · {preview.summary.duplicates} posibles duplicados ·{' '}
              {preview.summary.errors} con error
            </p>
            <div className="panel-actions">
              <button
                className={resultFilter === 'todas' ? 'btn btn-primary' : 'btn btn-outline-dark'}
                onClick={() => setResultFilter('todas')}
              >
                Todas ({preview.rows.length})
              </button>
              <button
                className={resultFilter === 'ok' ? 'btn btn-primary' : 'btn btn-outline-dark'}
                onClick={() => setResultFilter('ok')}
              >
                Válidas ({preview.summary.ok})
              </button>
              <button
                className={resultFilter === 'duplicado' ? 'btn btn-primary' : 'btn btn-outline-dark'}
                onClick={() => setResultFilter('duplicado')}
              >
                Posibles duplicados ({preview.summary.duplicates})
              </button>
              <button
                className={resultFilter === 'error' ? 'btn btn-primary' : 'btn btn-outline-dark'}
                onClick={() => setResultFilter('error')}
              >
                Con error ({preview.summary.errors})
              </button>
              {preview.summary.errors > 0 && (
                <button
                  className="btn btn-outline-dark"
                  onClick={() =>
                    void downloadFile(
                      `/v1/admin/imports/${preview.summary.id}/errors`,
                      `errores-${preview.summary.filename}.xlsx`,
                    )
                  }
                >
                  <Download size={16} aria-hidden="true" /> Descargar errores
                </button>
              )}
            </div>

            {filteredRows.length === 0 ? (
              <p className="panel-empty">No hay filas en esta categoría.</p>
            ) : (
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Fila</th>
                    <th>Razón social</th>
                    <th>Contacto</th>
                    <th>Correo</th>
                    <th>WhatsApp / Teléfono</th>
                    <th>Ciudad</th>
                    <th>Resultado</th>
                    <th>Motivo</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredRows.slice(0, visibleRows).map((row) => (
                    <tr key={row.row_number}>
                      <td>{row.row_number}</td>
                      <td>{textOf(row.data, 'legal_name') || '—'}</td>
                      <td>
                        {[textOf(row.data, 'contact_name'), textOf(row.data, 'position')]
                          .filter(Boolean)
                          .join(' · ') || '—'}
                      </td>
                      <td>{textOf(row.data, 'email') || '—'}</td>
                      <td>
                        {[textOf(row.data, 'whatsapp'), textOf(row.data, 'phone')]
                          .filter(Boolean)
                          .join(' · ') || '—'}
                      </td>
                      <td>{textOf(row.data, 'city') || '—'}</td>
                      <td>
                        <span className={RESULT_PILL[row.result]}>{RESULT_LABELS[row.result]}</span>
                      </td>
                      <td>{row.error || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {filteredRows.length > visibleRows && (
              <div className="panel-actions">
                <button className="btn btn-outline-dark" onClick={() => setVisibleRows((n) => n + 100)}>
                  Mostrar más filas ({filteredRows.length - visibleRows} restantes)
                </button>
              </div>
            )}

            <div className="panel-actions">
              <button className="btn btn-primary" disabled={busy} onClick={() => void onConfirm()}>
                <CheckCircle2 size={16} aria-hidden="true" /> Confirmar importación
              </button>
              <button className="btn btn-outline-dark" onClick={() => setStep(2)}>
                <ArrowLeft size={16} aria-hidden="true" /> Volver
              </button>
              <button className="btn btn-ghost" onClick={reset}>
                Cancelar
              </button>
            </div>
            <p className="field-hint">
              Se crearán las empresas y contactos de las filas válidas; los posibles duplicados
              pasarán a la cola de revisión y las filas sin correo, WhatsApp ni teléfono quedarán
              como «sin contacto».
            </p>
          </div>
        </section>
      )}

      {step === 4 && summary && (
        <section className="panel-panel">
          <h2>
            <Building2 size={16} aria-hidden="true" /> 4. Resumen de la importación
          </h2>
          <div className="inner">
            <div className="panel-cards">
              <div className="panel-card">
                <div className="lbl">Nuevas</div>
                <div className="val">{summary.nuevas}</div>
              </div>
              <div className="panel-card">
                <div className="lbl">Duplicadas</div>
                <div className="val">{summary.duplicadas}</div>
              </div>
              <div className="panel-card">
                <div className="lbl">Con error</div>
                <div className="val">{summary.errores}</div>
              </div>
              <div className="panel-card">
                <div className="lbl">Sin contacto</div>
                <div className="val">{summary.sin_contacto}</div>
              </div>
            </div>
            <div className="panel-actions">
              <a className="btn btn-primary" href="/panel/empresas">
                <Building2 size={16} aria-hidden="true" /> Ver empresas importadas
              </a>
              <button className="btn btn-outline-dark" onClick={reset}>
                <FileUp size={16} aria-hidden="true" /> Importar otro archivo
              </button>
            </div>
          </div>
        </section>
      )}
    </>
  );
}
