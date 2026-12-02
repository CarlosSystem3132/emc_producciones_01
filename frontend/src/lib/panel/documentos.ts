/**
 * Tipos, constantes y utilidades compartidas de la Fase 3 (documentos y
 * difusión): plantillas (`docs/03` §3.13 y §4.8), documentos (§3.14 y §4.7) y
 * campañas (§3.15).
 *
 * Los tipos espejan los esquemas de `backend/app/modules/{templates,documents,
 * campaigns}`. La lista blanca de variables es literalmente la de `docs/07` §5
 * (la del backend en `app/modules/documents/blocks.py`).
 */

import { ApiError, getToken } from './api';

// --- Constantes de negocio ---------------------------------------------------

/** Tipos de plantilla (backend `templates.service.KIND_CHANNELS`). */
export type TemplateKind =
  | 'constancia'
  | 'invitacion'
  | 'invitacion_comercial'
  | 'propuesta'
  | 'contrato'
  | 'nutricion';

export interface KindInfo {
  label: string;
  channel: 'pdf' | 'correo_texto';
  layout: 'membrete' | 'invitacion' | null;
}

export const TEMPLATE_KINDS: Record<TemplateKind, KindInfo> = {
  constancia: { label: 'Constancia', channel: 'pdf', layout: 'membrete' },
  invitacion: { label: 'Invitación por correo', channel: 'correo_texto', layout: null },
  invitacion_comercial: { label: 'Invitación comercial', channel: 'pdf', layout: 'invitacion' },
  propuesta: { label: 'Propuesta', channel: 'pdf', layout: 'membrete' },
  contrato: { label: 'Contrato', channel: 'pdf', layout: 'membrete' },
  nutricion: { label: 'Nutrición', channel: 'correo_texto', layout: null },
};

/** Tipos que admite el asistente «Nuevo documento» (§3.14.1 paso 2). */
export const WIZARD_KINDS: TemplateKind[] = [
  'constancia',
  'propuesta',
  'contrato',
  'invitacion_comercial',
];

/** Tipos de bloque del cuerpo (docs/07 §6). */
export type BlockType = 'texto' | 'texto_formato' | 'clausula';

export const BLOCK_TYPE_LABELS: Record<BlockType, string> = {
  texto: 'Texto',
  texto_formato: 'Texto con formato',
  clausula: 'Cláusula',
};

export const DOCUMENT_STATUS_LABELS: Record<string, string> = {
  borrador: 'Borrador',
  en_revision: 'En revisión',
  aprobado: 'Aprobado',
  enviado: 'Enviado',
  anulado: 'Anulado',
};

export const TEMPLATE_STATUS_LABELS: Record<string, string> = {
  borrador: 'Borrador',
  activa: 'Activa',
  archivada: 'Archivada',
};

export const CAMPAIGN_STATUS_LABELS: Record<string, string> = {
  borrador: 'Borrador',
  programada: 'Programada',
  en_curso: 'En curso',
  pausada: 'Pausada',
  finalizada: 'Finalizada',
  cancelada: 'Cancelada',
};

export const OUTBOUND_STATUS_LABELS: Record<string, string> = {
  en_cola: 'En cola',
  enviando: 'Enviando',
  enviado: 'Enviado',
  fallido: 'Fallido',
  cancelado: 'Cancelado',
  omitido: 'Omitido',
};

/** Motivos de exclusión de destinatarios (campaigns.service.eligible_companies). */
export const EXCLUSION_REASONS: Record<string, string> = {
  no_contactar: 'La empresa está marcada «No contactar»',
  sin_correo_valido: 'Sin correo válido',
  lista_de_exclusion: 'Está en la lista de exclusión',
  invitacion_previa: 'Ya recibió una invitación en esta campaña',
};

// --- Lista blanca de variables (docs/07 §5) ----------------------------------

export interface VariableGroup {
  grupo: string;
  etiqueta: string;
  variables: string[];
}

export const VARIABLE_GROUPS: VariableGroup[] = [
  {
    grupo: 'empresa',
    etiqueta: 'Empresa',
    variables: [
      'empresa.razon_social',
      'empresa.nit',
      'empresa.rubro',
      'empresa.ciudad',
      'empresa.pais',
    ],
  },
  {
    grupo: 'contacto',
    etiqueta: 'Contacto',
    variables: ['contacto.nombre', 'contacto.cargo', 'contacto.correo', 'contacto.whatsapp'],
  },
  {
    grupo: 'stand',
    etiqueta: 'Stand',
    variables: [
      'stand.codigo',
      'stand.zona',
      'stand.tipo',
      'stand.area_m2',
      'stand.precio_base',
      'stand.precio_m2',
      'stand.beneficios_estandar',
    ],
  },
  {
    grupo: 'paquete',
    etiqueta: 'Paquete',
    variables: ['paquete.nombre', 'paquete.precio', 'paquete.beneficios'],
  },
  {
    grupo: 'total',
    etiqueta: 'Económico',
    variables: [
      'total.precio_stand',
      'total.precio_paquete',
      'total.precio_aplicado',
      'total.descuento',
      'total.final',
      'moneda',
    ],
  },
  {
    grupo: 'ejecutivo',
    etiqueta: 'Ejecutivo',
    variables: ['ejecutivo.nombre', 'ejecutivo.cargo', 'ejecutivo.whatsapp', 'ejecutivo.correo'],
  },
  {
    grupo: 'evento',
    etiqueta: 'Evento',
    variables: [
      'evento.nombre',
      'evento.fecha',
      'evento.fecha_larga',
      'evento.anio',
      'evento.lugar',
    ],
  },
  {
    grupo: 'documento',
    etiqueta: 'Documento',
    variables: [
      'documento.codigo',
      'documento.fecha_emision',
      'documento.fecha_emision_larga',
      'documento.validez_hasta',
    ],
  },
  { grupo: 'bloqueo', etiqueta: 'Bloqueo', variables: ['bloqueo.minutos'] },
  {
    grupo: 'remitente',
    etiqueta: 'Remitente',
    variables: [
      'remitente.razon_social',
      'remitente.nit',
      'remitente.datos_legales',
      'remitente.correo',
      'remitente.direccion',
      'remitente.contacto',
      'remitente.area',
      'remitente.ciudad',
      'remitente.whatsapp',
      'remitente.telefono_fijo',
    ],
  },
  { grupo: 'sitio', etiqueta: 'Sitio', variables: ['sitio.url'] },
  {
    grupo: 'condiciones',
    etiqueta: 'Condiciones',
    variables: ['condiciones.vigencia', 'condiciones.pago'],
  },
];

export const ALLOWED_VARIABLES: Set<string> = new Set(
  VARIABLE_GROUPS.flatMap((g) => g.variables),
);

// --- Tipos (espejo de backend) ----------------------------------------------

export interface TemplateBlock {
  id: string;
  tipo: BlockType;
  contenido: string;
  locked: boolean;
}

export interface TemplateRow {
  id: string;
  kind: TemplateKind;
  name: string;
  channel: 'pdf' | 'correo_texto';
  layout_ref: 'membrete' | 'invitacion' | null;
  is_default: boolean;
  status: 'borrador' | 'activa' | 'archivada';
  current_version_id: string | null;
  version: number | null;
  subject: string | null;
}

export interface TemplateDetail extends TemplateRow {
  body: TemplateBlock[];
}

export interface TemplateVersionOut {
  id: string;
  template_id: string;
  version: number;
  subject: string;
  body: TemplateBlock[];
  variables_used: string[];
}

export interface ThemeOut {
  id: string | null;
  name: string;
  theme: {
    pagina?: string;
    logo_key?: string;
    color_dorado?: string;
    color_ondas?: string;
    marca_nombre?: string;
    marca_subtitulo?: string;
    marca_firma_pie?: string;
  };
  version: number;
}

export interface DocumentRow {
  id: string;
  code: string;
  kind: TemplateKind;
  status: 'borrador' | 'en_revision' | 'aprobado' | 'enviado' | 'anulado';
  company_id: string;
  company_name: string;
  lead_id: string | null;
  created_by: string;
  created_by_kind: 'agente' | 'usuario' | 'sistema';
  created_at: string;
  approved_at: string | null;
  sent_at: string | null;
  valid_until: string | null;
}

export interface DocumentItemIn {
  stand_id: string;
  package_id?: string | null;
  discount_pct?: number;
  discount_reason?: string;
}

export interface DocumentIn {
  template_id: string;
  company_id: string;
  contact_id?: string | null;
  lead_id?: string | null;
  items: DocumentItemIn[];
  edits: Record<string, string>;
  valid_until?: string | null;
}

export interface CampaignSegment {
  rubros?: string[];
  pais?: string;
  departamento?: string;
  estado?: string;
  ejecutivo_id?: string;
  con_correo?: boolean;
}

export interface CampaignRow {
  id: string;
  name: string;
  segment: CampaignSegment;
  template_version_id: string;
  sender_account_id: string | null;
  status: 'borrador' | 'programada' | 'en_curso' | 'pausada' | 'finalizada' | 'cancelada';
  daily_cap: number;
  batch_size: number;
  interval_min: number;
  interval_max: number;
  window: { start?: string; end?: string; days?: number[] };
  followup_days: number | null;
  starts_at: string | null;
  /** Conteo de `outbound_messages` por estado (solo el listado). */
  counts?: Record<string, number>;
}

export interface OutboundRow {
  id: string;
  kind: string;
  to: string;
  subject: string;
  status: keyof typeof OUTBOUND_STATUS_LABELS;
  scheduled_at: string | null;
  sent_at: string | null;
  campaign_id: string | null;
  attempts: number;
  error: string | null;
}

export interface SuppressionRow {
  id: string;
  kind: 'email' | 'dominio' | 'telefono';
  value: string;
  reason: string;
  source: string;
  created_at: string;
}

export interface SenderAccountRow {
  id: string;
  email: string;
  status: 'activa' | 'pausada' | 'error';
  daily_cap: number;
  n8n_credential: string;
}

export interface RecipientRow {
  company_id: string;
  company: string;
  email: string | null;
  contact_id: string | null;
  eligible: boolean;
  reason: string;
}

export interface PreviewRecipients {
  eligible: RecipientRow[];
  excluded: RecipientRow[];
}

export interface ShareLinkOut {
  url: string;
  text: string;
  expires_in_days: string | number;
}

/** Paquete activo (`GET /v1/public/packages`, común a admin y ejecutivo). */
export interface PublicPackage {
  id: string;
  name: string;
  price: number;
  moneda: string;
  stands_count: number;
  aplica_a: string;
  beneficios: string[];
}

/** Oportunidad resumida para el paso 3 del asistente (`/v1/{rol}/leads`). */
export interface LeadRow {
  id: string;
  code: string;
  company_id: string;
  stage: string;
  items: Array<{
    id: string;
    stand_id: string;
    package_id: string | null;
    discount_pct: string;
    discount_reason: string;
  }>;
}

export interface PageOut<T> {
  items: T[];
  next_cursor: string | null;
}

// --- Errores de negocio (application/problem+json) ---------------------------

/** Mensajes y acciones sugeridas; nunca texto técnico (docs/03 §0.2). */
export const BUSINESS_ERRORS: Record<string, string> = {
  block_locked: 'Una cláusula bloqueada no se puede editar. Restaura el bloque original.',
  block_unknown: 'El bloque indicado ya no existe. Recarga la plantilla y vuelve a intentar.',
  document_overflow: 'El contenido no cabe en una hoja. Acorta los bloques y vuelve a previsualizar.',
  document_not_approved: 'Solo se envían documentos aprobados. Pide la aprobación antes de enviar.',
  document_state: 'El documento cambió de estado. Recarga la bandeja y revisa el estado actual.',
  template_state: 'La plantilla no admite esa operación en su estado actual.',
  campaign_state: 'La campaña no admite esa operación en su estado actual.',
  message_state: 'Solo se cancelan mensajes en cola.',
  recipient_excluded:
    'El destinatario está en la lista de exclusión o la empresa no acepta correos. Usa otro destinatario.',
  already_suppressed: 'Esa entrada ya está en la lista de exclusión.',
  contract_send_forbidden: 'Los contratos solo los envía el administrador, tras su aprobación expresa.',
  validation_error: 'Revisa los datos marcados e inténtalo de nuevo.',
  forbidden: 'Tu rol no permite esta acción.',
  not_found: 'El registro ya no existe. Recarga la página.',
  stand_conflict: 'El stand ya no está disponible. Elige otro stand.',
};

/** Mensaje amable de un error de la API (ApiError u otro). */
export function messageOf(e: unknown, fallback: string): string {
  if (e instanceof ApiError) {
    return BUSINESS_ERRORS[e.code] ?? e.message ?? fallback;
  }
  return e instanceof Error && e.message ? e.message : fallback;
}

/** Errores por campo de un `ApiError`, para mostrarlos junto al campo. */
export function fieldsOf(e: unknown): Record<string, string> {
  return e instanceof ApiError ? e.fields : {};
}

// --- Validación de bloques (docs/07 §6) --------------------------------------

const TEMPLATE_SYNTAX = /\{%|\{#/;
const VARIABLE = /\{\{\s*([a-zA-Z_][\w.]*)\s*[^}]*\}\}/g;

export function extractVariables(content: string): string[] {
  const found = new Set<string>();
  for (const match of content.matchAll(VARIABLE)) found.add(match[1]);
  return [...found];
}

export interface BlockIssue {
  blockId: string;
  message: string;
}

/**
 * Reglas duras de `docs/07` §6 aplicadas en cliente: sintaxis de plantilla,
 * variables fuera de la lista blanca y cláusulas vacías en contratos.
 */
export function validateBlocks(blocks: TemplateBlock[], kind: TemplateKind): BlockIssue[] {
  const issues: BlockIssue[] = [];
  for (const block of blocks) {
    if (TEMPLATE_SYNTAX.test(block.contenido)) {
      issues.push({
        blockId: block.id,
        message: 'La sintaxis de plantilla ({% %}, {# #}) no está permitida.',
      });
    }
    const unknown = extractVariables(block.contenido).filter((v) => !ALLOWED_VARIABLES.has(v));
    if (unknown.length > 0) {
      issues.push({
        blockId: block.id,
        message: `Variable desconocida: ${unknown.join(', ')}. Usa «Insertar variable».`,
      });
    }
    if (kind === 'contrato' && block.tipo === 'clausula' && !block.contenido.trim()) {
      issues.push({
        blockId: block.id,
        message: 'Una cláusula vacía impide publicar, generar y enviar el contrato.',
      });
    }
    if (kind === 'contrato' && block.tipo === 'clausula' && !block.locked) {
      issues.push({
        blockId: block.id,
        message: 'Las cláusulas del contrato deben quedar bloqueadas (interruptor «Bloqueado»).',
      });
    }
  }
  return issues;
}

/** Aviso de desborde: mide líneas de texto (docs/07 §7.5). */
export function estimateOverflow(blocks: TemplateBlock[]): boolean {
  let lines = 0;
  for (const block of blocks) {
    const plain = block.contenido
      .replace(/<[^>]*>/g, ' ')
      .replace(/\{\{[^}]*\}\}/g, '······')
      .trim();
    if (!plain) continue;
    for (const paragraph of plain.split(/\n+/)) {
      lines += Math.max(1, Math.ceil(paragraph.length / 85));
    }
    lines += 1;
  }
  // Hoja única con encabezado y pie EXPOINCO: ~46 líneas útiles (estimación).
  return lines > 46;
}

// --- HTTP autenticado con respuestas binarias --------------------------------

const BASE_URL = (import.meta.env.PUBLIC_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '');

async function parseProblem(response: Response): Promise<ApiError> {
  let problem = {
    status: response.status,
    code: 'error',
    title: 'Error',
    detail: 'No pudimos completar la operación.',
    errors: undefined as Record<string, string> | undefined,
  };
  if ((response.headers.get('content-type') ?? '').includes('json')) {
    try {
      const parsed = (await response.json()) as Record<string, unknown>;
      problem = {
        status: response.status,
        code: String(parsed.code ?? problem.code),
        title: String(parsed.title ?? problem.title),
        detail: String(parsed.detail ?? parsed.title ?? problem.detail),
        errors: parsed.errors as Record<string, string> | undefined,
      };
    } catch {
      // Respuesta ilegible: se conserva el problema genérico.
    }
  }
  return new ApiError(problem);
}

/** Petición autenticada que devuelve la `Response` cruda (PDF o JSON). */
export async function authedFetch(path: string, method: 'GET' | 'POST', body?: unknown): Promise<Response> {
  const headers: Record<string, string> = { Accept: 'application/json, application/pdf' };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  return fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'include',
  });
}

/** Obtiene un PDF autenticado como blob; lanza `ApiError` ante un problema. */
export async function fetchPdf(path: string, method: 'GET' | 'POST' = 'GET', body?: unknown): Promise<Blob> {
  const response = await authedFetch(path, method, body);
  if (!response.ok) throw await parseProblem(response);
  return response.blob();
}

/** Abre un blob PDF en una pestaña nueva (vista previa). */
export function openPdfBlob(blob: Blob): void {
  const url = URL.createObjectURL(blob);
  window.open(url, '_blank', 'noopener,noreferrer');
  // El blob se libera tras dar tiempo al navegador a abrirlo.
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/** Guarda un blob con el nombre indicado (descarga). */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export type TemplatePreview =
  | { kind: 'pdf'; blob: Blob }
  | { kind: 'texto'; subject: string; body: string };

/** Vista previa de plantilla: PDF o correo de texto con datos de ejemplo. */
export async function previewTemplate(
  role: 'admin' | 'ejecutivo',
  templateId: string,
  versionId?: string | null,
): Promise<TemplatePreview> {
  const query = versionId ? `?version_id=${encodeURIComponent(versionId)}` : '';
  const response = await authedFetch(
    `/v1/${role === 'admin' ? 'admin' : 'exec'}/templates/${templateId}/preview${query}`,
    'POST',
  );
  if (!response.ok) throw await parseProblem(response);
  const type = response.headers.get('content-type') ?? '';
  if (type.includes('json')) {
    const data = (await response.json()) as { subject?: string; body?: string };
    return { kind: 'texto', subject: data.subject ?? '', body: data.body ?? '' };
  }
  return { kind: 'pdf', blob: await response.blob() };
}

// --- Formato -----------------------------------------------------------------

/** Fecha corta en español de Bolivia (patrón de las pantallas existentes). */
export function fecha(iso: string | null | undefined): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('es-BO', { dateStyle: 'short', timeStyle: 'short' });
}
