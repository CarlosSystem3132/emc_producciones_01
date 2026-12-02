/**
 * Datos y validación del formulario público (docs/03 §1.2).
 *
 * La validación de cliente es un refuerzo: la API es la autoridad y devuelve
 * `application/problem+json` con `errors` por campo (docs/03 §0.2).
 */

/** Países admitidos (docs/03 §1.2); debe coincidir con `COUNTRIES` del backend. */
export const COUNTRIES = ['Bolivia', 'Perú', 'Brasil', 'Argentina', 'Otro'] as const;

/** Los 9 departamentos de Bolivia (docs/03 §1.2). */
export const BOLIVIA_DEPARTMENTS = [
  'La Paz',
  'Cochabamba',
  'Santa Cruz',
  'Oruro',
  'Potosí',
  'Chuquisaca',
  'Tarija',
  'Beni',
  'Pando',
] as const;

export const isBolivia = (country: string): boolean => country === 'Bolivia';

/** `true` si el correo tiene un formato plausible (la API valida el definitivo). */
export function isEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

/**
 * Normaliza un teléfono a `+<dígitos>` para el campo `contact_whatsapp`.
 * La validación E.164 la hace la API con `phonenumbers`.
 */
export function toE164(value: string): string {
  const trimmed = value.trim();
  if (!trimmed) return '';
  const digits = trimmed.replace(/[^\d]/g, '');
  return trimmed.startsWith('+') ? `+${digits}` : `+${digits}`;
}

export interface FieldErrors {
  [field: string]: string;
}

/** Errores de validación en cliente, por campo. */
export function validateRequest(fields: {
  legal_name: string;
  rubro_id: string;
  country: string;
  department: string;
  city: string;
  contact_name: string;
  contact_position: string;
  contact_email: string;
  contact_whatsapp: string;
  data_consent: boolean;
}): FieldErrors {
  const errors: FieldErrors = {};
  if (fields.legal_name.trim().length < 2) errors.legal_name = 'Escribe la razón social.';
  if (!fields.rubro_id) errors.rubro_id = 'Elige un rubro.';
  if (!fields.country) errors.country = 'Elige un país.';
  if (isBolivia(fields.country) && !fields.department) {
    errors.department = 'Elige un departamento.';
  }
  if (!isBolivia(fields.country) && fields.department.trim().length < 2) {
    errors.department = 'Escribe la región.';
  }
  if (fields.city.trim().length < 1) errors.city = 'Escribe la ciudad.';
  if (fields.contact_name.trim().length < 2) errors.contact_name = 'Escribe el nombre del contacto.';
  if (fields.contact_position.trim().length < 2) errors.contact_position = 'Escribe el cargo.';
  if (!isEmail(fields.contact_email)) errors.contact_email = 'Escribe un correo válido.';
  if (fields.contact_whatsapp.replace(/\D/g, '').length < 7) {
    errors.contact_whatsapp = 'Escribe el WhatsApp con prefijo de país.';
  }
  if (!fields.data_consent) errors.data_consent = 'Debes aceptar el tratamiento de datos.';
  return errors;
}

/** Errores de cliente para el formulario corto (AF-03 y AF-09). */
export function validateShortLead(fields: {
  legal_name: string;
  rubro_id: string;
  country: string;
  department: string;
  city: string;
  contact_name: string;
  contact_position: string;
  contact_email: string;
  contact_whatsapp: string;
  data_consent: boolean;
}): FieldErrors {
  return validateRequest(fields);
}

/** Primer error para resumir arriba del formulario. */
export function firstError(errors: FieldErrors): string {
  const values = Object.values(errors);
  return values.length > 0 ? values[0] : '';
}
