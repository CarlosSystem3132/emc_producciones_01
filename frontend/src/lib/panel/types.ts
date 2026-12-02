/**
 * Tipos de la API de paneles (`/v1/auth/*`, `/v1/exec/*`, `/v1/admin/*`).
 *
 * Mantener en sincronía con `backend/app/modules/*/schemas.py`. Los nombres se
 * copian tal cual los devuelve el backend (mezcla de español e inglés).
 */

// --- Sesión (docs/03 §2) ------------------------------------------------------

export type Role = 'admin' | 'ejecutivo' | 'presidencia';

export interface SessionUser {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  /** El primer ingreso obliga a cambiar la contraseña (docs/03 §2). */
  must_change_password: boolean;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: SessionUser;
}

// --- Listados con cursor ------------------------------------------------------

export interface PageOut<T> {
  items: T[];
  next_cursor: string | null;
}

// --- Inicio del ejecutivo (docs/03 §4.1) --------------------------------------

export interface ExecHome {
  tarjetas: {
    oportunidades_activas: number;
    nuevas_sin_contactar: number;
    propuestas_enviadas: number;
    reservadas: number;
    vendidas: number;
    monto_vendido: number;
  };
  hoy: {
    proximas: unknown[];
    vencidas: number;
  };
  alertas: {
    oportunidades_sin_actividad: number;
    bloqueos_por_expirar: number;
    notificaciones_sin_leer: number;
  };
  comunicados: AnnouncementOut[];
}

// --- Comunicados (docs/03 §4.9) -----------------------------------------------

export interface AnnouncementOut {
  id: string;
  titulo: string;
  cuerpo: string;
  prioridad: string;
  vigencia: { desde: string | null; hasta: string | null };
  leido: boolean;
}

// --- Notificaciones (docs/03 §4.9) --------------------------------------------

export interface NotificationOut {
  id: string;
  kind: string;
  payload: Record<string, unknown>;
  channel: string;
  read_at: string | null;
  created_at: string;
}

// --- Oportunidades (docs/03 §4.2 y §4.4) --------------------------------------

export interface LeadItemOut {
  id: string;
  stand_id: string;
  package_id: string | null;
  package_group_id: string | null;
  price_snapshot: {
    currency?: string;
    stand_price?: string;
    applied_price?: string;
    package_price?: string | null;
  };
  discount_pct: string;
  discount_reason: string;
}

export interface LeadOut {
  id: string;
  code: string;
  company_id: string;
  contact_id: string | null;
  executive_id: string | null;
  stage: string;
  origin: string;
  interest_level: string | null;
  message: string;
  first_contact_at: string | null;
  last_activity_at: string;
  next_action_at: string | null;
  discard_reason: string | null;
  created_at: string;
  company_name: string | null;
  contact_name: string;
  contact_email: string;
  contact_whatsapp: string;
  contact_phone: string;
  items: LeadItemOut[];
}

/** Fila de `GET /v1/exec/leads/{id}/timeline` (docs/03 §4.4). */
export interface TimelineEntry {
  id: string;
  kind: 'actividad' | 'etapa' | 'documento' | 'envio' | 'sistema';
  at: string;
  title: string;
  detail: string;
  actor: string;
}

export interface ActivityIn {
  type: string;
  summary: string;
  occurred_at?: string | null;
  next_action_at?: string | null;
}

// --- Empresas y contactos (docs/03 §4.5) --------------------------------------

export interface ContactOut {
  id: string;
  full_name: string;
  position: string;
  email: string;
  whatsapp_e164: string;
  phone: string;
  is_primary: boolean;
}

export interface CompanyOut {
  id: string;
  legal_name: string;
  rubro_id: string;
  country: string;
  department: string;
  city: string;
  tax_id: string;
  website: string;
  social: Record<string, unknown>;
  origin: string;
  owner_executive_id: string;
  contact_status: string;
  do_not_contact: boolean;
  status: string;
  created_at: string;
  contact: ContactOut | null;
}

// --- Stands (docs/03 §4.6) ----------------------------------------------------

export interface StandOut {
  id: string;
  code: string;
  zone_id: string;
  type: string;
  area_m2: string;
  price_per_m2: string;
  currency: string;
  status: 'disponible' | 'bloqueado_temporal' | 'reservado' | 'vendido';
  enabled: boolean;
  hold_expires_at: string | null;
  held_by_lead_id: string | null;
  map_ref: { x?: number; y?: number; tx?: number; ty?: number; sector?: string };
  notes: string;
  lead_code: string | null;
  company_name: string | null;
}

// --- Errores ------------------------------------------------------------------

export interface ProblemDetail {
  status: number;
  code: string;
  title: string;
  detail: string;
  errors?: Record<string, string>;
}
