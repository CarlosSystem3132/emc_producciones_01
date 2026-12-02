/**
 * Tipos de la API de paneles (`/v1/auth/*`, `/v1/exec/*`, `/v1/admin/*`).
 *
 * Mantener en sincronía con `backend/app/modules/<módulo>/schemas.py`. Los nombres se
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
  rubro_name: string | null;
  last_activity_at: string | null;
  contact: ContactOut | null;
}

// --- Stands (docs/03 §4.6) ----------------------------------------------------

export interface StandOut {
  id: string;
  code: string;
  zone_id: string;
  zone_name: string;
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

// --- Mi cartera (docs/03 §4.5) -----------------------------------------------

/** Rubro del catálogo (para formularios de empresa). */
export interface RubroOut {
  id: string;
  name: string;
  priority: number;
  active: boolean;
}

// --- Reservas y ventas (docs/03 §4.6) ----------------------------------------

export interface ReservationRow {
  id: string;
  lead_id: string;
  stand_id: string;
  package_id: string | null;
  executive_id: string;
  status: 'reservado' | 'vendido' | 'cancelado';
  reserved_at: string;
  sold_at: string | null;
  total_amount: string | null;
  advance_amount: string | null;
  currency: string;
  notes: string;
  stand_code: string;
  lead_code: string;
  company_name: string;
}

// --- Mi perfil (docs/03 §4.11) -----------------------------------------------

export interface ProfileOut {
  email: string;
  full_name: string;
  display_name: string;
  job_title: string;
  experience: string;
  whatsapp_e164: string;
  public_email: string;
  accepts_assignments: boolean;
  sales_goal: number | null;
}

// --- Dashboards (docs/03 §3.1 y §5) -------------------------------------------

export interface ExecutiveLoad {
  user_id: string;
  full_name: string;
  abiertas: number;
  ventas: number;
  monto_vendido: number;
  meta: number | null;
  ultima_actividad: string | null;
  accepts_assignments: boolean;
}

export interface AdminDashboard {
  ocupacion: {
    total: number;
    por_estado: Record<string, number>;
    porcentaje_ocupado: number;
    avance_meta: number;
    por_zona: Array<Record<string, number | string>>;
    por_tipo: Array<Record<string, number | string>>;
  };
  ventas: { monto_vendido: number; anticipos: number };
  embudo: Record<string, number>;
  leads_nuevos: { hoy: number; semana: number; sin_primer_contacto: number };
  carga_por_ejecutivo: ExecutiveLoad[];
  alertas: { sin_leer: number };
  graficos: {
    leads_por_rubro: Array<{ rubro: string; leads: number }>;
    leads_por_pais: Array<{ pais: string; leads: number }>;
  };
}

export interface PresidenciaDashboard {
  ocupacion: AdminDashboard['ocupacion'];
  ventas: AdminDashboard['ventas'];
  /** Desglose de ventas y proyección lineal al evento (docs/03 §5 «Ventas»). */
  ventas_detalle: SalesBreakdown;
  embudo: Record<string, number>;
  leads_nuevos: AdminDashboard['leads_nuevos'];
  ranking_ejecutivos: ExecutiveLoad[];
}

export interface SalesBreakdown {
  por_paquete: Array<{ paquete: string; ventas: number; monto: number }>;
  por_rubro: Array<{ rubro: string; ventas: number; monto: number }>;
  proyeccion: {
    monto_proyectado: number | null;
    fecha_evento: string | null;
    ritmo_diario?: number;
  };
}

// --- Mis reportes (docs/03 §4.10) --------------------------------------------

export interface ExecReports {
  ocupacion: AdminDashboard['ocupacion'];
  oportunidades_por_etapa: Record<string, number>;
  actividad: {
    total: number;
    por_dia: Array<{ dia: string; total: number }>;
  };
  ventas: { cantidad: number; monto: number; anticipos: number };
  progreso: { meta: number | null; vendido: number; porcentaje: number | null };
}

// --- Importación (docs/03 §3.4 y §4.5) ----------------------------------------

export interface ImportRowOut {
  row_number: number;
  result: 'ok' | 'duplicado' | 'error';
  error: string;
  data: Record<string, unknown>;
}

export interface ImportSummary {
  id: string;
  filename: string;
  status: string;
  total: number;
  ok: number;
  duplicates: number;
  errors: number;
  created_at: string;
}

export interface ImportDetail {
  summary: ImportSummary;
  rows: ImportRowOut[];
}

export interface ImportResult {
  nuevas: number;
  duplicadas: number;
  errores: number;
  sin_contacto: number;
}
