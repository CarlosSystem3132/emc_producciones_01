/**
 * Cliente autenticado de la API de paneles (`/v1/auth/*`, `/v1/exec/*`).
 *
 * Sesión (docs/03 §2): `POST /v1/auth/login` devuelve un JWT corto
 * (`access_token`) y deja el refresh en una cookie **httpOnly**. El token de
 * acceso vive en `sessionStorage` para sobrevivir el refresco de página; la
 * cookie viaja con `credentials: 'include'` porque panel y API están en
 * dominios distintos (docs/08).
 *
 * Ante un 401 se intenta un único `refresh` y se reintenta la llamada; si el
 * refresh falla, la sesión se cierra y se redirige al acceso.
 */

import type {
  AdminDashboard,
  AnnouncementOut,
  CompanyOut,
  ContactOut,
  ExecutiveLoad,
  ExecHome,
  ExecReports,
  ImportDetail,
  ImportResult,
  LeadOut,
  LoginResponse,
  NotificationOut,
  PageOut,
  PresidenciaDashboard,
  ProblemDetail,
  RubroOut,
  ProfileOut,
  ReservationRow,
  SessionUser,
  StandOut,
  TimelineEntry,
} from './types';

const BASE_URL = (import.meta.env.PUBLIC_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '');
const TOKEN_KEY = 'emc.accion…en';
const USER_KEY = 'emc.panel.user';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fields: Record<string, string>;

  constructor(problem: ProblemDetail) {
    super(problem.detail || problem.title);
    this.name = 'ApiError';
    this.status = problem.status;
    this.code = problem.code;
    this.fields = problem.errors ?? {};
  }
}

export class AuthError extends Error {
  constructor() {
    super('Tu sesión venció. Vuelve a iniciar sesión.');
    this.name = 'AuthError';
  }
}

// --- Estado de sesión ---------------------------------------------------------

export function getToken(): string | null {
  return typeof sessionStorage === 'undefined' ? null : sessionStorage.getItem(TOKEN_KEY);
}

export function getUser(): SessionUser | null {
  if (typeof sessionStorage === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as SessionUser) : null;
  } catch {
    return null;
  }
}

function storeSession(token: string, user: SessionUser): void {
  sessionStorage.setItem(TOKEN_KEY, token);
  sessionStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession(): void {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
}

/** `true` si hay un token en memoria (no valida vigencia; eso lo hace la API). */
export function hasSession(): boolean {
  return getToken() !== null;
}

// --- HTTP ---------------------------------------------------------------------

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
  retryOn401?: boolean;
}

async function rawRequest(path: string, options: RequestOptions): Promise<Response> {
  const { method = 'GET', body } = options;
  const headers: Record<string, string> = { Accept: 'application/json' };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  return fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    // Necesario para que viaje la cookie httpOnly del refresh.
    credentials: 'include',
  });
}

async function parseError(response: Response): Promise<ApiError> {
  let problem: ProblemDetail = {
    status: response.status,
    code: 'error',
    title: 'Error',
    detail: 'No pudimos completar la operación.',
  };
  if ((response.headers.get('content-type') ?? '').includes('json')) {
    try {
      const parsed = (await response.json()) as Partial<ProblemDetail>;
      problem = {
        status: response.status,
        code: String(parsed.code ?? problem.code),
        title: String(parsed.title ?? problem.title),
        detail: String(parsed.detail ?? parsed.title ?? problem.detail),
        errors: parsed.errors,
      };
    } catch {
      // Respuesta ilegible: se conserva el problema genérico.
    }
  }
  return new ApiError(problem);
}

/** Renueva el access token con la cookie httpOnly. `false` si la sesión murió. */
async function refreshSession(): Promise<boolean> {
  try {
    const response = await fetch(`${BASE_URL}/v1/auth/refresh`, {
      method: 'POST',
      headers: { Accept: 'application/json' },
      credentials: 'include',
    });
    if (!response.ok) return false;
    const data = (await response.json()) as LoginResponse;
    const current = getUser();
    storeSession(data.access_token, data.user ?? current ?? ({} as SessionUser));
    return true;
  } catch {
    return false;
  }
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let response = await rawRequest(path, options);

  if (response.status === 401 && options.retryOn401 !== false) {
    const renewed = await refreshSession();
    if (!renewed) {
      clearSession();
      redirectToLogin();
      throw new AuthError();
    }
    response = await rawRequest(path, { ...options, retryOn401: false });
    if (response.status === 401) {
      clearSession();
      redirectToLogin();
      throw new AuthError();
    }
  }

  if (response.status === 204) return undefined as T;
  if (!response.ok) throw await parseError(response);
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

function redirectToLogin(): void {
  if (typeof window !== 'undefined' && !window.location.pathname.startsWith('/panel/login')) {
    window.location.href = '/panel/login';
  }
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body }),
  patch: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PATCH', body }),
  put: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PUT', body }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
};

// --- Carga de archivos (importación de cartera, docs/03 §4.5) -----------------

/** Envía el Excel/CSV de cartera y devuelve la vista previa. */
export async function uploadImport(file: File): Promise<ImportDetail> {
  const form = new FormData();
  form.append('file', file);
  const headers: Record<string, string> = { Accept: 'application/json' };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const response = await fetch(`${BASE_URL}/v1/exec/imports`, {
    method: 'POST',
    headers,
    body: form,
    credentials: 'include',
  });
  if (!response.ok) throw await parseError(response);
  return (await response.json()) as ImportDetail;
}

/** Confirma la importación y crea las empresas de las filas válidas. */
export function confirmImport(importId: string): Promise<ImportResult> {
  return request<ImportResult>(`/v1/exec/imports/${importId}/confirm`, { method: 'POST' });
}

/** Descarga un archivo autenticado (plantilla o errores de importación). */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const response = await fetch(`${BASE_URL}${path}`, { headers, credentials: 'include' });
  if (!response.ok) throw await parseError(response);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

// --- Acceso (docs/03 §2) ------------------------------------------------------

export async function login(email: string, password: string): Promise<LoginResponse> {
  const response = await rawRequest('/v1/auth/login', {
    method: 'POST',
    body: { email, password },
    retryOn401: false,
  });
  if (!response.ok) throw await parseError(response);
  const data = (await response.json()) as LoginResponse;
  storeSession(data.access_token, data.user);
  return data;
}

export async function logout(): Promise<void> {
  try {
    await request('/v1/auth/logout', { method: 'POST', retryOn401: false });
  } finally {
    clearSession();
  }
}

export async function changePassword(current: string, next: string): Promise<void> {
  await request('/v1/auth/password/change', {
    method: 'POST',
    body: { current_password: current, new_password: next },
    retryOn401: false,
  });
}

// --- Fachada tipada de /v1/exec ------------------------------------------------
// Cada función corresponde a una pantalla de docs/03 §4.

export const exec = {
  home: () => api.get<ExecHome>('/v1/exec/home'),

  leads: (params: Record<string, string | number | boolean | undefined> = {}) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== '') query.set(key, String(value));
    }
    const suffix = query.toString() ? `?${query}` : '';
    return api.get<PageOut<LeadOut>>(`/v1/exec/leads${suffix}`);
  },
  lead: (id: string) => api.get<LeadOut>(`/v1/exec/leads/${id}`),
  leadTimeline: (id: string) => api.get<TimelineEntry[]>(`/v1/exec/leads/${id}/timeline`),
  patchLead: (id: string, body: Record<string, unknown>) =>
    api.patch<LeadOut>(`/v1/exec/leads/${id}`, body),
  addActivity: (id: string, body: Record<string, unknown>) =>
    api.post<unknown>(`/v1/exec/leads/${id}/activities`, body),
  firstContact: (id: string) => api.post<LeadOut>(`/v1/exec/leads/${id}/first-contact`, {}),
  setStage: (id: string, stage: string, reason = '') =>
    api.post<LeadOut>(`/v1/exec/leads/${id}/stage`, { stage, reason }),
  discard: (id: string, reason: string) =>
    api.post<LeadOut>(`/v1/exec/leads/${id}/discard`, { reason }),
  setDiscount: (leadId: string, itemId: string, discount_pct: number, reason: string) =>
    api.patch<LeadOut>(`/v1/exec/leads/${leadId}/items/${itemId}`, { discount_pct, reason }),

  companies: () => api.get<PageOut<CompanyOut>>('/v1/exec/companies'),
  createCompany: (body: Record<string, unknown>) => api.post<CompanyOut>('/v1/exec/companies', body),
  updateCompany: (id: string, body: Record<string, unknown>) =>
    api.patch<CompanyOut>(`/v1/exec/companies/${id}`, body),
  companyContacts: (id: string) => api.get<ContactOut[]>(`/v1/exec/companies/${id}/contacts`),
  doNotContact: (id: string, reason: string) =>
    api.post<CompanyOut>(`/v1/exec/companies/${id}/do-not-contact`, { reason }),

  stands: () => api.get<StandOut[]>('/v1/exec/stands'),
  reserve: (standId: string, leadId: string) =>
    api.post<unknown>(`/v1/exec/stands/${standId}/reserve`, { lead_id: leadId }),

  notifications: () => api.get<PageOut<NotificationOut>>('/v1/exec/notifications'),
  markNotificationRead: (id: string) => api.post<unknown>(`/v1/exec/notifications/${id}/read`),
  markAllNotificationsRead: () => api.post<unknown>('/v1/exec/notifications/read-all'),

  announcements: () => api.get<AnnouncementOut[]>('/v1/exec/announcements'),
  markAnnouncementRead: (id: string) => api.post<unknown>(`/v1/exec/announcements/${id}/read`),

  profile: () => api.get<ProfileOut>('/v1/exec/profile'),
  updateProfile: (body: Record<string, unknown>) => api.put<ProfileOut>('/v1/exec/profile', body),

  sellReservation: (id: string, body: Record<string, unknown>) =>
    api.post<ReservationRow>(`/v1/exec/reservations/${id}/sell`, body),
  releaseReservation: (id: string, reason: string) =>
    api.post<ReservationRow>(`/v1/exec/reservations/${id}/release`, {
      reason,
      lead_target_stage: 'descartado',
    }),

  reservations: (params: Record<string, string | number | undefined> = {}) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== '') query.set(key, String(value));
    }
    const suffix = query.toString() ? `?${query}` : '';
    return api.get<PageOut<ReservationRow>>(`/v1/exec/reservations${suffix}`);
  },

  reports: (desde?: string, hasta?: string) => {
    const query = new URLSearchParams();
    if (desde) query.set('desde', desde);
    if (hasta) query.set('hasta', hasta);
    const suffix = query.toString() ? `?${query}` : '';
    return api.get<ExecReports>(`/v1/exec/reports${suffix}`);
  },
};

// --- Fachada tipada de /v1/admin y /v1/presidencia (docs/03 §3.1 y §5) --------

export const admin = {
  dashboard: () => api.get<AdminDashboard>('/v1/admin/dashboard'),
};

export const presidencia = {
  dashboard: () => api.get<PresidenciaDashboard>('/v1/presidencia/dashboard'),
  executives: () => api.get<ExecutiveLoad[]>('/v1/presidencia/executives'),
  announcements: () => api.get<AnnouncementOut[]>('/v1/presidencia/announcements'),
};

/** Catálogo público de rubros (para formularios de empresa). */
export async function publicRubros(): Promise<RubroOut[]> {
  const response = await fetch(`${BASE_URL}/v1/public/rubros`, {
    headers: { Accept: 'application/json' },
    credentials: 'include',
  });
  if (!response.ok) return [];
  return (await response.json()) as RubroOut[];
}

/** URL absoluta de la API (para enlaces que se abren en otra pestaña). */
export function apiUrl(path: string): string {
  return `${BASE_URL}${path}`;
}
