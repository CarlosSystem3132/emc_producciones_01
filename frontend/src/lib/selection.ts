/**
 * Selección de stands («bandeja de selección», docs/03 §1.1).
 *
 * La selección vive en `sessionStorage` para sobrevivir la navegación entre el
 * plano (`/`) y el formulario (`/solicitud`) sin depender de un estado global.
 * También se acepta `?stands=01,02` en la URL para enlaces directos.
 *
 * `packageId` es el UUID que el formulario envía como `stands[].package_id`.
 */

import type { PublicPackage, PublicStand, StandStatus, StandType } from './types';

const STORAGE_KEY = 'expoinco.seleccion.v1';

/** Máximo de stands por solicitud (docs/03 §1.1: `stands` admite 1–4). */
export const MAX_STANDS = 4;

export interface SelectionItem {
  /** UUID del stand: lo que se envía como `stands[].stand_id`. */
  standId: string;
  /** Referencia visible («01»). */
  code: string;
  /** UUID del paquete elegido, o `null` para «Solo stand». */
  packageId: string | null;
}

export interface Selection {
  items: SelectionItem[];
}

export const emptySelection = (): Selection => ({ items: [] });

// --- Persistencia -------------------------------------------------------------

export function loadSelection(): Selection {
  if (typeof sessionStorage === 'undefined') return emptySelection();
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return emptySelection();
    const parsed = JSON.parse(raw) as Partial<Selection>;
    const items = Array.isArray(parsed.items) ? parsed.items : [];
    return {
      items: items
        .filter((i): i is SelectionItem => Boolean(i && typeof i.standId === 'string'))
        .map((i) => ({
          standId: i.standId,
          code: String(i.code ?? ''),
          packageId: typeof i.packageId === 'string' ? i.packageId : null,
        })),
    };
  } catch {
    return emptySelection();
  }
}

export function saveSelection(selection: Selection): void {
  if (typeof sessionStorage === 'undefined') return;
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify(selection));
}

export function clearSelection(): void {
  if (typeof sessionStorage === 'undefined') return;
  sessionStorage.removeItem(STORAGE_KEY);
}

/**
 * Selección inicial desde `?stands=01,02` (códigos separados por coma).
 * Solo rellena si la bandeja está vacía: la URL no pisa una selección previa.
 */
export function selectionFromSearch(search: string, stands: PublicStand[]): Selection {
  const current = loadSelection();
  if (current.items.length > 0) return current;

  const codes = new URLSearchParams(search)
    .get('stands')
    ?.split(',')
    .map((c) => c.trim())
    .filter(Boolean);
  if (!codes || codes.length === 0) return current;

  const byCode = new Map(stands.map((s) => [s.code, s]));
  const items: SelectionItem[] = [];
  for (const code of codes.slice(0, MAX_STANDS)) {
    const stand = byCode.get(code) ?? byCode.get(code.padStart(2, '0'));
    if (stand && stand.estado === 'disponible' && !items.some((i) => i.standId === stand.id)) {
      items.push({ standId: stand.id, code: stand.code, packageId: null });
    }
  }
  const selection = { items };
  saveSelection(selection);
  return selection;
}

// --- Operaciones ---------------------------------------------------------------

/** Añade un stand. Devuelve la selección sin cambios si ya estaba o se llegó al máximo. */
export function addStand(selection: Selection, stand: PublicStand): Selection {
  if (selection.items.length >= MAX_STANDS) return selection;
  if (selection.items.some((i) => i.standId === stand.id)) return selection;
  return {
    items: [...selection.items, { standId: stand.id, code: stand.code, packageId: null }],
  };
}

export function removeStand(selection: Selection, standId: string): Selection {
  return { items: selection.items.filter((i) => i.standId !== standId) };
}

/** Asigna (o quita, con `null`) la opción de compra de un stand. */
export function setPackage(
  selection: Selection,
  standId: string,
  packageId: string | null,
): Selection {
  return {
    items: selection.items.map((i) => (i.standId === standId ? { ...i, packageId } : i)),
  };
}

// --- Opción de compra y total (docs/03 §1.1) -----------------------------------

export interface PackageCheck {
  ok: boolean;
  reason: string;
}

/**
 * Valida un paquete sobre los stands que lo llevan asignado.
 *
 * Regla de `docs/03` §1.1: elegir un paquete exige seleccionar sus
 * `stands_count` stands, del mismo tipo y zona, y el paquete debe aplicar al
 * tipo de stand.
 */
export function checkPackage(
  members: PublicStand[],
  pkg: PublicPackage,
): PackageCheck {
  if (members.length !== pkg.stands_count) {
    return {
      ok: false,
      reason: `${pkg.name} exige ${pkg.stands_count} stands; seleccionaste ${members.length}.`,
    };
  }
  if (new Set(members.map((s) => s.tipo)).size > 1) {
    return { ok: false, reason: `${pkg.name} exige stands del mismo tipo.` };
  }
  if (new Set(members.map((s) => s.zona)).size > 1) {
    return { ok: false, reason: `${pkg.name} exige stands de la misma zona.` };
  }
  if (pkg.aplica_a !== 'ambos' && pkg.aplica_a !== members[0].tipo) {
    return { ok: false, reason: `${pkg.name} no aplica a stands de tipo ${members[0].tipo}.` };
  }
  return { ok: true, reason: '' };
}

export interface SelectionTotal {
  /** Total referencial en la moneda de los stands (USD). */
  total: number;
  moneda: string;
  /** Desglose para la bandeja. */
  lines: { label: string; amount: number }[];
  /** Advertencias de la opción de compra: bloquean el envío mientras existan. */
  warnings: string[];
}

/**
 * Total referencial: **el precio del paquete o el del stand, sin sumarlos**
 * (docs/03 §1.1). Un grupo con paquete válido aporta el precio del paquete una
 * sola vez; los stands «solo stand» aportan su precio.
 */
export function computeTotal(
  selection: Selection,
  stands: PublicStand[],
  packages: PublicPackage[],
): SelectionTotal {
  const byId = new Map(stands.map((s) => [s.id, s]));
  const byIdPkg = new Map(packages.map((p) => [p.id, p]));
  const lines: SelectionTotal['lines'] = [];
  const warnings: string[] = [];
  let total = 0;
  let moneda = 'USD';

  for (const item of selection.items) {
    const stand = byId.get(item.standId);
    if (!stand) continue;
    if (item.packageId === null) {
      moneda = stand.moneda;
      total += stand.precio;
      lines.push({ label: `Stand ${stand.code} · solo stand`, amount: stand.precio });
    }
  }

  const grouped = new Map<string, PublicStand[]>();
  for (const item of selection.items) {
    if (item.packageId === null) continue;
    const stand = byId.get(item.standId);
    if (!stand) continue;
    const list = grouped.get(item.packageId) ?? [];
    list.push(stand);
    grouped.set(item.packageId, list);
  }

  for (const [packageId, members] of grouped) {
    const pkg = byIdPkg.get(packageId);
    if (!pkg) {
      warnings.push('Uno de los paquetes elegidos ya no está disponible.');
      continue;
    }
    const check = checkPackage(members, pkg);
    if (!check.ok) warnings.push(check.reason);
    // El paquete se cobra una vez (no la suma de stands) cuando la agrupación es válida.
    const amount = check.ok
      ? pkg.price
      : members.reduce((acc, s) => acc + s.precio, 0);
    moneda = pkg.moneda;
    total += amount;
    lines.push({
      label: `${pkg.name} (${members.length} stand${members.length === 1 ? '' : 's'})`,
      amount,
    });
  }

  return { total, moneda, lines, warnings };
}

/** Regla de disponibilidad: solo un stand `disponible` se puede seleccionar. */
export function isSelectable(status: StandStatus): boolean {
  return status === 'disponible';
}
