/**
 * Cliente HTTP tipado de la API pública (docs/04 §6.1).
 *
 * Toda la comunicación con `/v1/public/*` pasa por aquí para que un solo punto
 * traduzca los errores `application/problem+json` (docs/04 §6) a un error
 * tipado. Nunca se muestran errores técnicos al usuario público (docs/03 §0.2):
 * la capa de interfaz usa `ProblemDetail.code` para decidir el mensaje.
 */

import type { ProblemDetail } from './types';

/** Base de la API. En producción se define como `PUBLIC_API_URL`. */
const BASE_URL = (import.meta.env.PUBLIC_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '');

/** Error de negocio de la API, con el código estable de `docs/04` §6. */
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

  /** Mensaje apto para el usuario público (siempre el `detail` de la API). */
  get userMessage(): string {
    return this.detail || 'No pudimos procesar la solicitud.';
  }

  private get detail(): string {
    return this.message;
  }
}

/** Error de red o de formato: la API no respondió como se esperaba. */
export class NetworkError extends Error {
  constructor(message = 'Sin conexión con el servidor. Revisa tu internet e inténtalo de nuevo.') {
    super(message);
    this.name = 'NetworkError';
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
  /** Cabecera `Idempotency-Key` (AF-01): evita duplicar la solicitud al reintentar. */
  idempotencyKey?: string;
  signal?: AbortSignal;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, idempotencyKey, signal } = options;

  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (idempotencyKey) headers['Idempotency-Key'] = idempotencyKey;

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: 'omit',
      signal,
    });
  } catch {
    throw new NetworkError();
  }

  if (response.status === 204) return undefined as T;

  const contentType = response.headers.get('content-type') ?? '';
  const isJson = contentType.includes('json');

  if (!response.ok) {
    let problem: ProblemDetail = {
      status: response.status,
      code: 'error',
      title: 'Error',
      detail: 'No pudimos procesar la solicitud.',
    };
    if (isJson) {
      try {
        const parsed = (await response.json()) as Partial<ProblemDetail> & Record<string, unknown>;
        problem = {
          status: response.status,
          code: String(parsed.code ?? problem.code),
          title: String(parsed.title ?? problem.title),
          detail: String(parsed.detail ?? parsed.title ?? problem.detail),
          errors:
            parsed.errors && typeof parsed.errors === 'object'
              ? (parsed.errors as Record<string, string>)
              : undefined,
        };
      } catch {
        // Respuesta de error ilegible: se conserva el problema genérico.
      }
    }
    throw new ApiError(problem);
  }

  if (!isJson) throw new NetworkError('Respuesta inesperada del servidor.');
  return (await response.json()) as T;
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal) => request<T>(path, { signal }),
  post: <T>(path: string, body: unknown, idempotencyKey?: string) =>
    request<T>(path, { method: 'POST', body, idempotencyKey }),
};

/** URL absoluta de la API (para enlaces que se abren en otra pestaña). */
export function apiUrl(path: string): string {
  return `${BASE_URL}${path}`;
}
