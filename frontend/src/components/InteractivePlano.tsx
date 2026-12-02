/**
 * Plano interactivo conectado a la API (docs/03 §1.1).
 *
 * Antes el plano tenía los 52 stands y su disponibilidad escritos a mano. Ahora
 * los datos salen de `GET /v1/public/stands` (una sola fuente de verdad:
 * `docs/data/stands-52.json` → semillas → API) y se refrescan cada 12 s.
 *
 * Comportamiento clave de `docs/03` §1.1: si un stand cambia de estado mientras
 * el cliente lo mira, el plano se actualiza y, si estaba en la selección, avisa
 * «Este stand ya no está disponible» y lo quita.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { Check, Plus, Trash2 } from 'lucide-react';
import { api, NetworkError } from '../lib/api';
import type { PublicPackage, PublicStand, StandStatus, StandType, ZoneName } from '../lib/types';
import {
  MAX_STANDS,
  addStand,
  computeTotal,
  isSelectable,
  loadSelection,
  removeStand,
  saveSelection,
  selectionFromSearch,
  setPackage,
  type Selection,
} from '../lib/selection';

/** Refresco del plano (docs/03 §1.1: cada 10–15 s). */
const POLL_MS = 12_000;

/** Colores de estado de `docs/03` §0.1. */
const STATUS_LABEL: Record<StandStatus, string> = {
  disponible: 'Disponible',
  bloqueado_temporal: 'Bloqueado temporal',
  reservado: 'Reservado',
  vendido: 'Vendido',
};

type StandFilter = 'all' | 'disponibles' | 'bloqueado_temporal' | 'reservado' | 'vendido';
type ZoneFilter = 'all' | ZoneName;
type TypeFilter = 'all' | StandType;

const ZONE_LABEL: Record<ZoneName, string> = {
  este: 'Este',
  oeste: 'Oeste',
  norte: 'Norte',
  sur: 'Sur',
};

const TYPE_LABEL: Record<StandType, string> = {
  interior: 'Interior',
  exterior: 'Exterior',
};

export default function InteractivePlano() {
  const [stands, setStands] = useState<PublicStand[]>([]);
  const [packages, setPackages] = useState<PublicPackage[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [selection, setSelection] = useState<Selection>(() =>
    typeof sessionStorage === 'undefined' ? { items: [] } : loadSelection(),
  );
  const [selectedId, setSelectedId] = useState<string>('');
  const [notice, setNotice] = useState('');
  const [statusFilter, setStatusFilter] = useState<StandFilter>('all');
  const [zoneFilter, setZoneFilter] = useState<ZoneFilter>('all');
  const [typeFilter, setTypeFilter] = useState<TypeFilter>('all');
  const [showPackages, setShowPackages] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const [tooltip, setTooltip] = useState({ show: false, x: 0, y: 0, text: '' });

  /** Estado anterior por id, para detectar cambios sobre stands seleccionados. */
  const previousStatus = useRef<Map<string, StandStatus>>(new Map());
  /** La lectura de `?stands=…` se hace una sola vez, con los datos ya cargados. */
  const urlRead = useRef(false);

  const refresh = useCallback(async () => {
    try {
      const [standRows, packageRows] = await Promise.all([
        api.get<PublicStand[]>('/v1/public/stands'),
        api.get<PublicPackage[]>('/v1/public/packages'),
      ]);

      // Si un stand de la selección dejó de estar disponible, se quita y se avisa.
      const before = previousStatus.current;
      const dropped: string[] = [];
      let next = loadSelection();
      for (const item of next.items) {
        const row = standRows.find((s) => s.id === item.standId);
        const wasAvailable =
          before.get(item.standId) === undefined || isSelectable(before.get(item.standId)!);
        if (!row || (!isSelectable(row.estado) && wasAvailable)) {
          dropped.push(item.code);
          next = removeStand(next, item.standId);
        }
      }
      if (dropped.length > 0) {
        setSelection(next);
        saveSelection(next);
        setNotice(
          dropped.length === 1
            ? `El stand ${dropped[0]} ya no está disponible y se quitó de tu selección.`
            : `Los stands ${dropped.join(', ')} ya no están disponibles y se quitaron de tu selección.`,
        );
      }

      previousStatus.current = new Map(standRows.map((s) => [s.id, s.estado]));
      setStands(standRows);
      setPackages(packageRows);
      setLoadError('');

      // `?stands=01,02` rellena la bandeja solo si está vacía (una sola vez).
      if (!urlRead.current) {
        urlRead.current = true;
        const fromUrl = selectionFromSearch(window.location.search, standRows);
        setSelection((current) => (current.items.length > 0 ? current : fromUrl));
      }
    } catch (error) {
      setLoadError(
        error instanceof NetworkError
          ? error.message
          : 'No pudimos cargar el plano. Intenta de nuevo en unos segundos.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  // Primera carga y refresco periódico (docs/03 §1.1: cada 10–15 s).
  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    saveSelection(selection);
  }, [selection]);

  const filtered = useMemo(
    () =>
      stands.filter(
        (s) =>
          (zoneFilter === 'all' || s.zona === zoneFilter) &&
          (typeFilter === 'all' || s.tipo === typeFilter) &&
          (statusFilter === 'all' ||
            (statusFilter === 'disponibles' ? s.estado === 'disponible' : s.estado === statusFilter)),
      ),
    [stands, zoneFilter, typeFilter, statusFilter],
  );

  const byId = useMemo(() => new Map(stands.map((s) => [s.id, s])), [stands]);
  const current = byId.get(selectedId) ?? filtered[0] ?? stands[0];
  const total = useMemo(() => computeTotal(selection, stands, packages), [selection, stands, packages]);

  const counts = useMemo(() => {
    const c: Record<StandStatus, number> = {
      disponible: 0,
      bloqueado_temporal: 0,
      reservado: 0,
      vendido: 0,
    };
    for (const s of stands) c[s.estado] += 1;
    return c;
  }, [stands]);

  const toggle = (stand: PublicStand) => {
    if (!isSelectable(stand.estado)) return;
    const already = selection.items.some((i) => i.standId === stand.id);
    if (!already && selection.items.length >= MAX_STANDS) {
      setNotice(`Puedes elegir hasta ${MAX_STANDS} stands por solicitud.`);
      return;
    }
    setNotice('');
    setSelection(already ? removeStand(selection, stand.id) : addStand(selection, stand));
    setSelectedId(stand.id);
  };

  const handleMapClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const target = (e.target as HTMLElement).closest('.stand-node');
    const id = target?.getAttribute('data-id');
    if (id && byId.has(id)) setSelectedId(id);
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const target = (e.target as HTMLElement).closest('.stand-node');
    if (!target || !containerRef.current) {
      setTooltip((prev) => ({ ...prev, show: false }));
      return;
    }
    const id = target.getAttribute('data-id') ?? '';
    const stand = byId.get(id);
    if (!stand) return;
    const rect = containerRef.current.getBoundingClientRect();
    setTooltip({
      show: true,
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
      text: `STAND ${stand.code} · ${STATUS_LABEL[stand.estado]} · $us ${stand.precio.toLocaleString('es-BO')}`,
    });
  };

  return (
    <section className="plan" id="plano">
      <div className="wrap">
        <motion.div
          className="section-head"
          initial={{ opacity: 0, y: 24 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.5 }}
        >
          <span className="section-tag">Plano del pabellón</span>
          <h2>Elige tu ubicación</h2>
          <p>
            Plano oficial del Polideportivo Héroes de Octubre. Selecciona hasta {MAX_STANDS} stands
            para tu solicitud; la disponibilidad se actualiza en tiempo real.
          </p>
        </motion.div>

        {loading && !loadError && (
          <div className="plan-loading" role="status">
            Cargando disponibilidad del plano…
          </div>
        )}
        {loadError && (
          <div className="form-error-summary" role="alert">
            {loadError}{' '}
            <button type="button" className="linklike" onClick={() => void refresh()}>
              Reintentar
            </button>
          </div>
        )}
        {notice && (
          <div className="plan-notice" role="status">
            {notice}
          </div>
        )}

        <div className="plan-layout">
          <div className="venue-frame">
            <div className="venue-caption">
              <div className="venue-info-left">
                <strong>Polideportivo Héroes de Octubre</strong>
                <span>El Alto · Capacidad {stands.length} Stands</span>
              </div>
              <div className="stands-filter-group" role="group" aria-label="Filtrar por estado">
                <button
                  type="button"
                  className={`stand-filter-btn ${statusFilter === 'all' ? 'active' : ''}`}
                  aria-pressed={statusFilter === 'all'}
                  onClick={() => setStatusFilter('all')}
                >
                  Todos ({stands.length})
                </button>
                <button
                  type="button"
                  className={`stand-filter-btn ${statusFilter === 'disponibles' ? 'active' : ''}`}
                  aria-pressed={statusFilter === 'disponibles'}
                  onClick={() => setStatusFilter('disponibles')}
                >
                  Disponibles ({counts.disponible})
                </button>
                <button
                  type="button"
                  className={`stand-filter-btn ${statusFilter === 'reservado' ? 'active' : ''}`}
                  aria-pressed={statusFilter === 'reservado'}
                  onClick={() => setStatusFilter('reservado')}
                >
                  Reservados ({counts.reservado})
                </button>
              </div>
            </div>

            <div className="plan-filters">
              <label>
                Zona
                <select value={zoneFilter} onChange={(e) => setZoneFilter(e.target.value as ZoneFilter)}>
                  <option value="all">Todas</option>
                  {(Object.keys(ZONE_LABEL) as ZoneName[]).map((z) => (
                    <option key={z} value={z}>
                      {ZONE_LABEL[z]}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Tipo
                <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value as TypeFilter)}>
                  <option value="all">Todos</option>
                  {(Object.keys(TYPE_LABEL) as StandType[]).map((t) => (
                    <option key={t} value={t}>
                      {TYPE_LABEL[t]}
                    </option>
                  ))}
                </select>
              </label>
              <label className="plan-filter-check">
                <input
                  type="checkbox"
                  checked={statusFilter === 'disponibles'}
                  onChange={(e) => setStatusFilter(e.target.checked ? 'disponibles' : 'all')}
                />
                Solo disponibles
              </label>
            </div>

            <div
              className="arena-svg-container"
              ref={containerRef}
              onClick={handleMapClick}
              onMouseMove={handleMouseMove}
              onMouseLeave={() => setTooltip((prev) => ({ ...prev, show: false }))}
            >
              {tooltip.show && (
                <div
                  className="stand-hover-tooltip"
                  style={{ display: 'block', left: `${tooltip.x}px`, top: `${tooltip.y}px` }}
                >
                  {tooltip.text}
                </div>
              )}

              <svg
                className="arena-map-svg"
                viewBox="90 60 500 520"
                xmlns="http://www.w3.org/2000/svg"
                role="group"
                aria-label="Plano de stands del Polideportivo Héroes de Octubre"
              >
                <rect x="90" y="60" width="500" height="520" fill="#14120f" />
                <ellipse cx="340" cy="330" rx="245" ry="230" fill="#1e1b16" stroke="#484133" strokeWidth="2" />
                <ellipse cx="340" cy="330" rx="230" ry="215" fill="#28241c" stroke="#544c3c" strokeWidth="1.5" />
                <text x="340" y="114" fill="#c9c4b6" fontSize="9" fontFamily="'JetBrains Mono',monospace" fontWeight="700" letterSpacing="1.5" textAnchor="middle">
                  ESCENARIO / ZONA PREFERENCIAL
                </text>
                <ellipse cx="340" cy="330" rx="210" ry="195" fill="#181511" stroke="#fbf8f2" strokeWidth="2.5" />
                <ellipse cx="340" cy="330" rx="202" ry="187" fill="none" stroke="rgba(255,255,255,0.25)" strokeWidth="1" strokeDasharray="4,4" />
                <rect x="256" y="200" width="168" height="288" rx="5" fill="rgba(0,0,0,0.12)" stroke="#fbf8f2" strokeWidth="1.5" strokeDasharray="4,3" />
                <rect x="258" y="320" width="164" height="20" fill="rgba(0,0,0,0.22)" rx="2" />
                <text x="340" y="333" fill="rgba(255,255,255,0.85)" fontSize="8" fontFamily="'JetBrains Mono',monospace" fontWeight="700" letterSpacing="2" textAnchor="middle">
                  PASILLO
                </text>
                <text x="340" y="156" fill="#ffffff" fontSize="8.5" fontFamily="'JetBrains Mono',monospace" fontWeight="700" letterSpacing="1.5" textAnchor="middle">
                  ▲ ACCESO NORTE ▲
                </text>
                <text x="340" y="555" fill="#e8e4d8" fontSize="8.5" fontFamily="'JetBrains Mono',monospace" fontWeight="700" letterSpacing="1.5" textAnchor="middle">
                  ▼ ACCESO PRINCIPAL SUR ▼
                </text>

                {stands.map((stand) => {
                  const coords = stand.map;
                  if (coords.x === null || coords.y === null) return null;
                  const isSelected = selection.items.some((i) => i.standId === stand.id);
                  const isFocused = stand.id === selectedId;
                  const isDimmed =
                    !filtered.some((f) => f.id === stand.id) || !isSelectable(stand.estado);

                  return (
                    <g
                      key={stand.id}
                      className={`stand-node status-${stand.estado} ${isSelected ? 'active' : ''} ${isFocused ? 'focused' : ''} ${isDimmed ? 'dimmed' : ''}`}
                      data-id={stand.id}
                      role="button"
                      tabIndex={isDimmed ? -1 : 0}
                      aria-pressed={isSelected}
                      aria-label={`Stand ${stand.code}, ${STATUS_LABEL[stand.estado]}, ${stand.area_m2} metros cuadrados`}
                      onClick={() => toggle(stand)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          toggle(stand);
                        }
                      }}
                    >
                      <rect className="stand-box" x={coords.x} y={coords.y} width="34" height="24" rx="3" />
                      <text className="stand-num" x={coords.tx ?? coords.x + 17} y={coords.ty ?? coords.y + 12}>
                        {stand.code}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>

            <div className="legend">
              <div className="legend-item">
                <span className="legend-swatch swatch-free" /> Disponible
              </div>
              <div className="legend-item">
                <span className="legend-swatch swatch-hold" /> Bloqueado temporal
              </div>
              <div className="legend-item">
                <span className="legend-swatch swatch-reserved" /> Reservado
              </div>
              <div className="legend-item">
                <span className="legend-swatch swatch-sold" /> Vendido
              </div>
              <div className="legend-item">
                <span className="legend-swatch swatch-active" /> Seleccionado
              </div>
            </div>

            <button
              type="button"
              className="btn btn-outline plan-packages-btn"
              aria-expanded={showPackages}
              onClick={() => setShowPackages((v) => !v)}
            >
              {showPackages ? 'Ocultar paquetes' : 'Ver paquetes'}
            </button>

            {showPackages && (
              <div className="plan-packages">
                {packages.map((pkg) => (
                  <article className="plan-package-card" key={pkg.id}>
                    <h4>{pkg.name}</h4>
                    <p className="plan-package-price">
                      $us {pkg.price.toLocaleString('es-BO')}{' '}
                      <span>({pkg.stands_count} stand{pkg.stands_count === 1 ? '' : 's'})</span>
                    </p>
                    <ul>
                      {pkg.beneficios.map((b) => (
                        <li key={b}>{b}</li>
                      ))}
                    </ul>
                  </article>
                ))}
              </div>
            )}
          </div>

          <div className="stand-info" id="standInfo" aria-live="polite">
            {current ? (
              <>
                <span className="stand-id">STAND {current.code}</span>
                <h3>{current.sector || ZONE_LABEL[current.zona]}</h3>

                <div className="stand-info-row">
                  <span className="k">Estado</span>
                  <span className="v">
                    <span className={`status-pill status-${current.estado}`}>
                      {STATUS_LABEL[current.estado]}
                    </span>
                  </span>
                </div>
                <div className="stand-info-row">
                  <span className="k">Zona</span>
                  <span className="v">{ZONE_LABEL[current.zona]}</span>
                </div>
                <div className="stand-info-row">
                  <span className="k">Tipo</span>
                  <span className="v">{TYPE_LABEL[current.tipo]}</span>
                </div>
                <div className="stand-info-row">
                  <span className="k">Superficie</span>
                  <span className="v">{current.area_m2} m² (3 × 3 m)</span>
                </div>
                <div className="stand-info-row">
                  <span className="k">Precio oficial</span>
                  <span className="v">
                    $us {current.precio.toLocaleString('es-BO')} {current.moneda}
                  </span>
                </div>

                <div className="stand-price">
                  <span className="lbl">Inversión estimada:</span>
                  <span className="amt">$us {current.precio.toLocaleString('es-BO')}</span>
                  <span className="cur">Dólares Americanos · Facturado</span>
                </div>

                <div className="stand-includes">
                  <h4>Beneficios estándar:</h4>
                  <ul>
                    <li>Estructura modular de aluminio perfil estándar</li>
                    <li>Panel de fondo y laterales blancos</li>
                    <li>Cenefa con nombre de la empresa</li>
                    <li>Iluminación spot LED orientable</li>
                    <li>1 punto de toma eléctrica monofásica</li>
                    <li>Acreditaciones para personal expositor</li>
                    <li>Inclusión en catálogo y directorio web</li>
                  </ul>
                </div>

                <button
                  type="button"
                  className="btn btn-primary"
                  style={{ width: '100%', justifyContent: 'center' }}
                  disabled={!isSelectable(current.estado)}
                  onClick={() => toggle(current)}
                >
                  {selection.items.some((i) => i.standId === current.id) ? (
                    <>
                      <Trash2 size={16} aria-hidden="true" /> Quitar de la selección
                    </>
                  ) : (
                    <>
                      <Plus size={16} aria-hidden="true" /> Seleccionar stand
                    </>
                  )}
                </button>
                {!isSelectable(current.estado) && (
                  <p className="plan-unavailable">
                    Este stand no está disponible en este momento. Elige otro o consulta a un
                    ejecutivo.
                  </p>
                )}
              </>
            ) : (
              <p>{loading ? 'Cargando el plano…' : 'No hay stands para mostrar.'}</p>
            )}
          </div>
        </div>

        {/* Bandeja de selección (docs/03 §1.1) */}
        <div className="plan-tray" aria-live="polite">
          <div className="plan-tray-head">
            <strong>
              Tu selección ({selection.items.length}/{MAX_STANDS})
            </strong>
            {selection.items.length > 0 && (
              <button type="button" className="linklike" onClick={() => setSelection({ items: [] })}>
                Vaciar
              </button>
            )}
          </div>

          {selection.items.length === 0 ? (
            <p className="plan-tray-empty">
              Elige un stand en el plano para empezar tu solicitud.
            </p>
          ) : (
            <>
              <div className="plan-tray-items">
                {selection.items.map((item) => {
                  const stand = byId.get(item.standId);
                  const options = packages.filter(
                    (p) => !stand || p.aplica_a === 'ambos' || p.aplica_a === stand.tipo,
                  );
                  return (
                    <div className="plan-tray-item" key={item.standId}>
                      <div>
                        <strong>Stand {item.code}</strong>
                        <span>
                          {stand ? `${stand.area_m2} m² · ${ZONE_LABEL[stand.zona]} · ${TYPE_LABEL[stand.tipo]}` : ''}
                        </span>
                      </div>
                      <select
                        aria-label={`Opción de compra del stand ${item.code}`}
                        value={item.packageId ?? 'solo'}
                        onChange={(e) =>
                          setSelection(
                            setPackage(selection, item.standId, e.target.value === 'solo' ? null : e.target.value),
                          )
                        }
                      >
                        <option value="solo">Solo stand (beneficios estándar)</option>
                        {options.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.name} · $us {p.price.toLocaleString('es-BO')} ({p.stands_count} stand
                            {p.stands_count === 1 ? '' : 's'})
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        className="plan-tray-remove"
                        aria-label={`Quitar el stand ${item.code}`}
                        onClick={() => setSelection(removeStand(selection, item.standId))}
                      >
                        <Trash2 size={16} aria-hidden="true" />
                      </button>
                    </div>
                  );
                })}
              </div>

              <div className="plan-tray-total">
                {total.lines.map((line) => (
                  <div className="plan-tray-line" key={line.label}>
                    <span>{line.label}</span>
                    <span>$us {line.amount.toLocaleString('es-BO')}</span>
                  </div>
                ))}
                <div className="plan-tray-line grand">
                  <span>Total referencial</span>
                  <span>
                    $us {total.total.toLocaleString('es-BO')} {total.moneda}
                  </span>
                </div>
              </div>

              {total.warnings.map((w) => (
                <p className="field-error" key={w}>
                  {w}
                </p>
              ))}

              <a
                className={`btn btn-primary plan-tray-cta ${total.warnings.length > 0 ? 'disabled' : ''}`}
                href={total.warnings.length > 0 ? undefined : '/solicitud'}
                aria-disabled={total.warnings.length > 0}
                onClick={(e) => {
                  if (total.warnings.length > 0) {
                    e.preventDefault();
                    return;
                  }
                  saveSelection(selection);
                }}
              >
                <Check size={16} aria-hidden="true" /> Reservar
              </a>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
