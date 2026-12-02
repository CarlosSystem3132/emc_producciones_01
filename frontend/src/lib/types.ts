/**
 * Tipos de la API pública (`/v1/public/*`, docs/04 §6.1).
 *
 * Mantener en sincronía con `backend/app/modules/public/schemas.py`. Los
 * nombres de campo se copian tal cual los devuelve el backend (mezcla de
 * español e inglés) para no traducir en dos capas.
 */

// --- Plano, paquetes y evento -------------------------------------------------

export type StandStatus = 'disponible' | 'bloqueado_temporal' | 'reservado' | 'vendido';
export type StandType = 'interior' | 'exterior';
export type ZoneName = 'este' | 'oeste' | 'norte' | 'sur';

/** Fila de `GET /v1/public/stands`. */
export interface PublicStand {
  /** UUID: es el valor que el formulario devuelve en `stands[].stand_id`. */
  id: string;
  /** Referencia visible para el cliente («01» … «52»). */
  code: string;
  zona: ZoneName;
  tipo: StandType;
  area_m2: number;
  precio: number;
  moneda: string;
  /** Estado visible: un bloqueo vencido ya viene expuesto como `disponible`. */
  estado: StandStatus;
  /** Sector del plano, tomado de `map_ref`. */
  sector: string;
  /** Coordenadas SVG del plano (una sola fuente de verdad: `docs/data/stands-52.json`). */
  map: { x: number | null; y: number | null; tx: number | null; ty: number | null };
}

/** Fila de `GET /v1/public/packages`. */
export interface PublicPackage {
  /** UUID: es el valor que el formulario devuelve en `stands[].package_id`. */
  id: string;
  name: string;
  price: number;
  moneda: string;
  /** Cuántos stands exige el paquete (Oro 1, Platino 2, Diamante 4). */
  stands_count: number;
  /** Tipo de stand al que aplica: `interior`, `exterior` o `ambos`. */
  aplica_a: StandType | 'ambos';
  beneficios: string[];
}

/** Respuesta de `GET /v1/public/event`. */
export interface PublicEvent {
  name: string;
  fecha_inicio: string | null;
  fecha_fin: string | null;
  lugar: string;
}

/** Fila de `GET /v1/public/rubros`. */
export interface PublicRubro {
  id: string;
  name: string;
}

// --- Formularios --------------------------------------------------------------

/** Opción de compra por stand (docs/03 §1.1). */
export interface StandPick {
  stand_id: string;
  package_id?: string | null;
}

/** Cuerpo de `POST /v1/public/requests` (AF-01). */
export interface RequestIn {
  legal_name: string;
  tax_id: string;
  rubro_id: string;
  country: string;
  department: string;
  city: string;
  contact_name: string;
  contact_position: string;
  contact_email: string;
  contact_whatsapp: string;
  contact_phone: string;
  stands: StandPick[];
  comments: string;
  data_consent: boolean;
  /** Honeypot: debe enviarse vacío. */
  website: string;
  turnstile_token: string;
}

export interface ExecutiveOut {
  nombre: string;
  cargo: string;
  whatsapp: string;
  correo: string;
}

/** Respuesta de `POST /v1/public/requests` (docs/03 §1.3). */
export interface RequestOut {
  codigo: string;
  expira_en: string;
  minutos: number;
  ejecutivo: ExecutiveOut | null;
  enlace_constancia: string;
  enlace_whatsapp: string;
  aviso: string;
}

/** Cuerpo de `POST /v1/public/whatsapp-leads` y `/v1/public/chat/lead`. */
export interface ShortLeadIn {
  session_id: string;
  legal_name: string;
  tax_id: string;
  rubro_id: string;
  country: string;
  department: string;
  city: string;
  contact_name: string;
  contact_position: string;
  contact_email: string;
  contact_whatsapp: string;
  message: string;
  data_consent: boolean;
  website: string;
  turnstile_token: string;
}

export interface ShortLeadOut {
  codigo: string;
  ejecutivo: ExecutiveOut | null;
  enlace_whatsapp: string;
}

// --- Chat (AF-09) -------------------------------------------------------------

export interface ChatIn {
  session_id: string;
  message: string;
  website: string;
}

export interface ChatOut {
  session_id: string;
  conversation_id: string;
  respuesta: string;
  intencion: string;
  confianza: number;
  /**
   * Acción que la interfaz debe ejecutar junto a la respuesta:
   * `abrir_formulario`, `reservar` o vacío (solo texto). Es la degradación
   * definida de AF-09.
   */
  accion_ui: string;
}

// --- Errores ------------------------------------------------------------------

/** `application/problem+json` de la API (docs/04 §6). */
export interface ProblemDetail {
  status: number;
  code: string;
  title: string;
  detail: string;
  errors?: Record<string, string>;
}
