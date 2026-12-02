/**
 * Reservas y ventas del administrador (docs/03 §3.12): lista con filtros,
 * ficha con historial, «Confirmar venta», «Liberar stand», «Cancelar venta»,
 * exportación CSV y «Registrar venta directa» (§3.12.1, AF-13).
 *
 * El listado admin de reservas (`ReservationOut`) no expone código de lead,
 * empresa ni stand: la tabla se enriquece con `/v1/admin/stands`,
 * `/v1/admin/leads` y `/v1/admin/executives`. Zona, tipo y fechas se filtran
 * en cliente porque la API de reservas solo acepta `status` y `executive_id`.
 */

import { useCallback, useEffect, useMemo, useState } from 'react';
import { CheckCircle2, Download, FileText, ShoppingCart, XCircle } from 'lucide-react';
import { ApiError, api, publicRubros } from '../../lib/panel/api';

// --- Contratos de la API (backend/app/modules/reservations/schemas.py) -----

interface ReservationRow {
  id: string;
  lead_id: string;
  stand_id: string;
  package_id: string | null;
  executive_id: string;
  status: string;
  reserved_at: string;
  sold_at: string | null;
  total_amount: string | null;
  advance_amount: string | null;
  currency: string;
  proof_key: string | null;
  contract_key: string | null;
  price_snapshot: Record<string, unknown>;
  notes: string;
}

/** Fila enriquecida para la tabla (los nombres no vienen de la API admin). */
interface EnrichedRow extends ReservationRow {
  stand_code: string;
  zone_name: string;
  stand_type: string;
  lead_code: string;
  company_name: string;
  package_name: string;
  executive_name: string;
}

interface PageOut<T> {
  items: T[];
  next_cursor: string | null;
}

interface StandRef {
  id: string;
  code: string;
  zone_id: string;
  type: string;
  area_m2: string;
  price_per_m2: string;
  status: string;
  enabled: boolean;
}

interface LeadRef {
  id: string;
  code: string;
  company_name: string | null;
}

interface ExecutiveRef {
  user: { id: string; full_name: string };
}

interface PackageRef {
  id: string;
  name: string;
  price: string;
  applies_to: string;
  stands_count: number;
  active: boolean;
}

interface ZoneRef {
  id: string;
  name: string;
}

interface CompanyRef {
  id: string;
  legal_name: string;
  country: string;
  city: string;
}

interface RubroRef {
  id: string;
  name: string;
}

interface AuditRow {
  id: string;
  actor_kind: string;
  action: string;
  entity: string;
  diff: Record<string, unknown>;
  created_at: string;
}

interface DirectSaleOut {
  lead_id: string;
  lead_code: string;
  company_id: string;
  total: string;
  stands: string[];
  duplicates: string[];
}

// --- Constantes -------------------------------------------------------------

const STATUS_LABEL: Record<string, string> = {
  reservado: 'Reservado',
  vendido: 'Vendido',
  cancelado: 'Cancelado',
};

const TYPE_LABEL: Record<string, string> = {
  interior: 'Interior',
  exterior: 'Exterior',
};

/** Etapas destino del lead al liberar o cancelar (docs/03 §3.12, leads `STAGES`). */
const LEAD_STAGES = [
  { value: 'descartado', label: 'Descartado' },
  { value: 'negociacion', label: 'Negociación' },
  { value: 'propuesta_enviada', label: 'Propuesta enviada' },
  { value: 'interesado', label: 'Interesado' },
  { value: 'contactado', label: 'Contactado' },
  { value: 'nuevo', label: 'Nuevo' },
];

const PROBLEM_TEXT: Record<string, string> = {
  reservation_not_active: 'La reserva ya no está activa.',
  reservation_not_sold: 'La reserva no está vendida.',
  stand_unavailable: 'Uno de los stands ya no está disponible; no se registró nada.',
  stand_conflict: 'Un stand cambió de estado durante la operación; no se registró nada.',
  stand_not_found: 'Uno de los stands ya no existe.',
  stand_disabled: 'Uno de los stands está inhabilitado.',
  package_exists: 'Ya existe un paquete con ese nombre.',
  not_found: 'El registro ya no existe.',
};

function errorMessage(e: unknown, fallback: string): string {
  if (e instanceof ApiError) return PROBLEM_TEXT[e.code] ?? e.message ?? fallback;
  return e instanceof Error && e.message ? e.message : fallback;
}

async function fetchAllPages<T>(path: string, maxPages = 5): Promise<T[]> {
  const items: T[] = [];
  let cursor: string | null = null;
  for (let page = 0; page < maxPages; page += 1) {
    const sep = path.includes('?') ? '&' : '?';
    const suffix = cursor ? `${sep}cursor=${encodeURIComponent(cursor)}` : '';
    const out: PageOut<T> = await api.get<PageOut<T>>(`${path}${suffix}`);
    items.push(...out.items);
    cursor = out.next_cursor;
    if (!cursor) break;
  }
  return items;
}

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleDateString('es-BO') : '—';
}

function money(value: string | null | undefined): string {
  return value == null || value === '' ? '—' : `$us ${value}`;
}

function FieldError({ message }: { message?: string }) {
  return message ? <span className="panel-error">{message}</span> : null;
}

function exportCsv(rows: EnrichedRow[]) {
  const header = [
    'Código', 'Empresa', 'Stand', 'Zona', 'Tipo', 'Paquete', 'Estado',
    'Monto', 'Anticipo', 'Moneda', 'Ejecutivo', 'Reservada', 'Vendida', 'Notas',
  ];
  const body = rows.map((r) => [
    r.lead_code || r.id.slice(0, 8),
    r.company_name,
    r.stand_code,
    r.zone_name,
    TYPE_LABEL[r.stand_type] ?? r.stand_type,
    r.package_name,
    STATUS_LABEL[r.status] ?? r.status,
    r.total_amount ?? '',
    r.advance_amount ?? '',
    r.currency,
    r.executive_name,
    formatDate(r.reserved_at),
    r.sold_at ? formatDate(r.sold_at) : '',
    r.notes,
  ]);
  const csv = [header, ...body]
    .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
    .join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'reservas-ventas.csv';
  link.click();
  URL.revokeObjectURL(url);
}

// --- Formularios ------------------------------------------------------------

interface SellForm {
  total_amount: string;
  manual_reason: string;
  advance_amount: string;
  proof_key: string;
  contract_key: string;
  notes: string;
}

interface StageForm {
  reason: string;
  stage: string;
}

interface DirectSaleForm {
  company_mode: 'existente' | 'nueva';
  company_id: string;
  legal_name: string;
  rubro_id: string;
  country: string;
  department: string;
  city: string;
  tax_id: string;
  contact_name: string;
  contact_position: string;
  contact_email: string;
  contact_whatsapp: string;
  stand_ids: string[];
  purchase: Record<string, string>;
  executive_id: string;
  total_override: string;
  manual_reason: string;
  advance_amount: string;
  sale_date: string;
  proof_key: string;
  contract_key: string;
  notes: string;
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function emptyDirectSale(): DirectSaleForm {
  return {
    company_mode: 'existente',
    company_id: '',
    legal_name: '',
    rubro_id: '',
    country: 'Bolivia',
    department: '',
    city: '',
    tax_id: '',
    contact_name: '',
    contact_position: '',
    contact_email: '',
    contact_whatsapp: '',
    stand_ids: [],
    purchase: {},
    executive_id: '',
    total_override: '',
    manual_reason: '',
    advance_amount: '',
    sale_date: todayIso(),
    proof_key: '',
    contract_key: '',
    notes: '',
  };
}

// --- Pantalla ---------------------------------------------------------------

export default function AdminReservas() {
  const [rows, setRows] = useState<ReservationRow[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  // Filtros del servidor.
  const [status, setStatus] = useState('');
  const [executiveId, setExecutiveId] = useState('');
  // Filtros en cliente (la API de reservas no los soporta).
  const [zone, setZone] = useState('');
  const [type, setType] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');

  // Catálogos de apoyo.
  const [standList, setStandList] = useState<StandRef[]>([]);
  const [leadList, setLeadList] = useState<LeadRef[]>([]);
  const [execList, setExecList] = useState<ExecutiveRef[]>([]);
  const [pkgList, setPkgList] = useState<PackageRef[]>([]);
  const [zoneList, setZoneList] = useState<ZoneRef[]>([]);
  const [companyList, setCompanyList] = useState<CompanyRef[]>([]);
  const [rubroList, setRubroList] = useState<RubroRef[]>([]);

  // Acciones.
  const [sellRow, setSellRow] = useState<EnrichedRow | null>(null);
  const [sellForm, setSellForm] = useState<SellForm | null>(null);
  const [releaseRow, setReleaseRow] = useState<EnrichedRow | null>(null);
  const [releaseForm, setReleaseForm] = useState<StageForm>({ reason: '', stage: 'descartado' });
  const [cancelRow, setCancelRow] = useState<EnrichedRow | null>(null);
  const [cancelForm, setCancelForm] = useState<StageForm>({ reason: '', stage: 'negociacion' });
  const [showDirectSale, setShowDirectSale] = useState(false);
  const [dsForm, setDsForm] = useState<DirectSaleForm>(emptyDirectSale);

  // Ficha.
  const [detailRow, setDetailRow] = useState<EnrichedRow | null>(null);
  const [auditRows, setAuditRows] = useState<AuditRow[]>([]);

  const loadLookups = useCallback(async () => {
    const [standRows, leadRows, execRows, pkgRows, zoneRows, companyRows] = await Promise.all([
      fetchAllPages<StandRef>('/v1/admin/stands?limit=100').catch(() => [] as StandRef[]),
      fetchAllPages<LeadRef>('/v1/admin/leads?open_only=false&limit=100', 3).catch(() => [] as LeadRef[]),
      api.get<ExecutiveRef[]>('/v1/admin/executives').catch(() => [] as ExecutiveRef[]),
      api.get<PackageRef[]>('/v1/admin/packages').catch(() => [] as PackageRef[]),
      api.get<ZoneRef[]>('/v1/admin/zones').catch(() => [] as ZoneRef[]),
      fetchAllPages<CompanyRef>('/v1/admin/companies?limit=100', 2).catch(() => [] as CompanyRef[]),
    ]);
    setStandList(standRows);
    setLeadList(leadRows);
    setExecList(execRows);
    setPkgList(pkgRows);
    setZoneList(zoneRows);
    setCompanyList(companyRows);
    publicRubros()
      .then((rs) => setRubroList(rs.map((r) => ({ id: r.id, name: r.name }))))
      .catch(() => setRubroList([]));
  }, []);

  const fetchRows = useCallback(
    async (reset: boolean, statusFilter: string, executiveFilter: string, cursor: string | null) => {
      setLoading(reset);
      setError('');
      try {
        const params = new URLSearchParams();
        params.set('limit', '25');
        if (statusFilter) params.set('status', statusFilter);
        if (executiveFilter) params.set('executive_id', executiveFilter);
        if (cursor) params.set('cursor', cursor);
        const out = await api.get<PageOut<ReservationRow>>(`/v1/admin/reservations?${params}`);
        setRows((prev) => (reset ? out.items : [...prev, ...out.items]));
        setNextCursor(out.next_cursor);
      } catch (e) {
        setError(errorMessage(e, 'No pudimos cargar las reservas.'));
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    void loadLookups();
    void fetchRows(true, '', '', null);
  }, [loadLookups, fetchRows]);

  function applyServerFilters(nextStatus: string, nextExecutive: string) {
    setStatus(nextStatus);
    setExecutiveId(nextExecutive);
    void fetchRows(true, nextStatus, nextExecutive, null);
  }

  // --- Filas enriquecidas y filtros en cliente -----------------------------

  const enriched = useMemo(() => {
    const standById = new Map(standList.map((s) => [s.id, s]));
    const leadById = new Map(leadList.map((l) => [l.id, l]));
    const execById = new Map(execList.map((x) => [x.user.id, x.user.full_name]));
    const pkgById = new Map(pkgList.map((p) => [p.id, p]));
    const zoneById = new Map(zoneList.map((z) => [z.id, z.name]));
    return rows.map((r): EnrichedRow => {
      const stand = standById.get(r.stand_id);
      const lead = leadById.get(r.lead_id);
      const pkg = r.package_id ? pkgById.get(r.package_id) : undefined;
      return {
        ...r,
        stand_code: stand?.code ?? r.stand_id.slice(0, 8),
        zone_name: stand ? (zoneById.get(stand.zone_id) ?? '—') : '—',
        stand_type: stand?.type ?? '',
        lead_code: lead?.code ?? '',
        company_name: lead?.company_name ?? '—',
        package_name: pkg?.name ?? '—',
        executive_name: execById.get(r.executive_id) ?? '—',
      };
    });
  }, [rows, standList, leadList, execList, pkgList, zoneList]);

  const filtered = useMemo(
    () =>
      enriched.filter((r) => {
        const day = r.reserved_at.slice(0, 10);
        return (
          (!zone || r.zone_name === zone) &&
          (!type || r.stand_type === type) &&
          (!from || day >= from) &&
          (!to || day <= to)
        );
      }),
    [enriched, zone, type, from, to],
  );

  // --- Confirmar venta (reservado → vendido) -------------------------------

  function openSell(row: EnrichedRow) {
    setSellRow(row);
    setFieldErrors({});
    setSellForm({
      total_amount: row.total_amount ?? '',
      manual_reason: '',
      advance_amount: row.advance_amount ?? '',
      proof_key: row.proof_key ?? '',
      contract_key: row.contract_key ?? '',
      notes: row.notes ?? '',
    });
  }

  async function submitSell() {
    if (!sellRow || !sellForm) return;
    setFieldErrors({});
    const expected = sellRow.total_amount ?? '0';
    if (sellForm.total_amount.trim() && Number(sellForm.total_amount) !== Number(expected)
      && !sellForm.manual_reason.trim()) {
      setFieldErrors({ manual_reason: 'El monto difiere del calculado; indica el motivo.' });
      return;
    }
    if (Number(sellForm.advance_amount || '0') > 0 && !sellForm.proof_key.trim()) {
      setFieldErrors({ proof_key: 'Con anticipo pagado se requiere el comprobante de pago.' });
      return;
    }
    if (!window.confirm(`¿Confirmar la venta del stand ${sellRow.stand_code}?`)) return;
    setSaving(true);
    try {
      await api.post<ReservationRow>(`/v1/admin/reservations/${sellRow.id}/sell`, {
        total_amount: sellForm.total_amount.trim() ? Number(sellForm.total_amount) : null,
        manual_reason: sellForm.manual_reason.trim(),
        advance_amount: sellForm.advance_amount.trim() ? Number(sellForm.advance_amount) : null,
        proof_key: sellForm.proof_key.trim() || null,
        contract_key: sellForm.contract_key.trim() || null,
        notes: sellForm.notes,
      });
      setNotice(`Venta registrada del stand ${sellRow.stand_code}.`);
      setSellRow(null);
      setSellForm(null);
      await fetchRows(true, status, executiveId, null);
    } catch (e) {
      if (e instanceof ApiError) setFieldErrors(e.fields ?? {});
      setError(errorMessage(e, 'No pudimos registrar la venta.'));
    } finally {
      setSaving(false);
    }
  }

  // --- Liberar stand (reservado → disponible) ------------------------------

  function openRelease(row: EnrichedRow) {
    setReleaseRow(row);
    setFieldErrors({});
    setReleaseForm({ reason: '', stage: 'descartado' });
  }

  async function submitRelease() {
    if (!releaseRow) return;
    setFieldErrors({});
    if (!releaseForm.reason.trim()) {
      setFieldErrors({ reason: 'Debes indicar el motivo.' });
      return;
    }
    const stageLabel = LEAD_STAGES.find((s) => s.value === releaseForm.stage)?.label ?? releaseForm.stage;
    if (
      !window.confirm(
        `¿Liberar el stand ${releaseRow.stand_code}? Vuelve a Disponible y el lead pasa a «${stageLabel}».`,
      )
    ) {
      return;
    }
    setSaving(true);
    try {
      await api.post<ReservationRow>(`/v1/admin/reservations/${releaseRow.id}/release`, {
        reason: releaseForm.reason.trim(),
        lead_target_stage: releaseForm.stage,
      });
      setNotice(`Stand ${releaseRow.stand_code} liberado.`);
      setReleaseRow(null);
      await fetchRows(true, status, executiveId, null);
    } catch (e) {
      if (e instanceof ApiError) setFieldErrors(e.fields ?? {});
      setError(errorMessage(e, 'No pudimos liberar el stand.'));
    } finally {
      setSaving(false);
    }
  }

  // --- Cancelar venta (vendido → disponible, solo administrador) -----------

  function openCancel(row: EnrichedRow) {
    setCancelRow(row);
    setFieldErrors({});
    setCancelForm({ reason: '', stage: 'negociacion' });
  }

  async function submitCancel() {
    if (!cancelRow) return;
    setFieldErrors({});
    if (!cancelForm.reason.trim()) {
      setFieldErrors({ reason: 'Debes indicar el motivo.' });
      return;
    }
    const stageLabel = LEAD_STAGES.find((s) => s.value === cancelForm.stage)?.label ?? cancelForm.stage;
    if (
      !window.confirm(
        `¿Cancelar la venta del stand ${cancelRow.stand_code}? Vuelve a Disponible y el lead pasa a «${stageLabel}».`,
      )
    ) {
      return;
    }
    setSaving(true);
    try {
      await api.post<ReservationRow>(`/v1/admin/reservations/${cancelRow.id}/cancel`, {
        reason: cancelForm.reason.trim(),
        lead_target_stage: cancelForm.stage,
      });
      setNotice(`Venta cancelada del stand ${cancelRow.stand_code}.`);
      setCancelRow(null);
      await fetchRows(true, status, executiveId, null);
    } catch (e) {
      if (e instanceof ApiError) setFieldErrors(e.fields ?? {});
      setError(errorMessage(e, 'No pudimos cancelar la venta.'));
    } finally {
      setSaving(false);
    }
  }

  // --- Venta directa (§3.12.1) --------------------------------------------

  const availableStands = useMemo(
    () => standList.filter((s) => s.status === 'disponible' && s.enabled),
    [standList],
  );

  const estimatedTotal = useMemo(() => {
    let total = 0;
    const groups = new Set<string>();
    for (const id of dsForm.stand_ids) {
      const stand = availableStands.find((s) => s.id === id);
      if (!stand) continue;
      const packageId = dsForm.purchase[id] ?? '';
      if (packageId) {
        // El paquete incluye sus stands y reemplaza su precio (04 §1.8).
        if (!groups.has(packageId)) {
          groups.add(packageId);
          const pkg = pkgList.find((p) => p.id === packageId);
          if (pkg) total += Number(pkg.price);
        }
      } else {
        total += Number(stand.area_m2) * Number(stand.price_per_m2);
      }
    }
    return total;
  }, [dsForm, availableStands, pkgList]);

  function toggleDsStand(id: string) {
    setDsForm((prev) => {
      const has = prev.stand_ids.includes(id);
      const stand_ids = has ? prev.stand_ids.filter((s) => s !== id) : [...prev.stand_ids, id];
      const purchase = { ...prev.purchase };
      if (!has && purchase[id] === undefined) purchase[id] = '';
      return { ...prev, stand_ids, purchase };
    });
  }

  async function submitDirectSale() {
    setFieldErrors({});
    const errs: Record<string, string> = {};
    if (dsForm.stand_ids.length === 0) errs.stands = 'Elige al menos un stand disponible.';
    if (!dsForm.executive_id) errs.executive_id = 'Elige el ejecutivo que cerró la venta.';
    if (dsForm.company_mode === 'existente' && !dsForm.company_id) {
      errs.company_id = 'Elige la empresa.';
    }
    if (dsForm.company_mode === 'nueva') {
      if (!dsForm.legal_name.trim()) errs.legal_name = 'La razón social es obligatoria.';
      if (!dsForm.country.trim()) errs.country = 'El país es obligatorio.';
      if (!dsForm.city.trim()) errs.city = 'La ciudad es obligatoria.';
      if (!dsForm.rubro_id && rubroList.length > 0) errs.rubro_id = 'Elige el rubro.';
    }
    const override = dsForm.total_override.trim();
    if (override && Number(override) !== estimatedTotal && !dsForm.manual_reason.trim()) {
      errs.manual_reason = 'El monto difiere del calculado; indica el motivo.';
    }
    if (Object.keys(errs).length > 0) {
      setFieldErrors(errs);
      return;
    }
    const company =
      dsForm.company_mode === 'existente'
        ? { id: dsForm.company_id }
        : {
            legal_name: dsForm.legal_name.trim(),
            rubro_id: dsForm.rubro_id || null,
            country: dsForm.country.trim(),
            department: dsForm.department.trim(),
            city: dsForm.city.trim(),
            tax_id: dsForm.tax_id.trim() || null,
          };
    const contact = dsForm.contact_name.trim()
      ? {
          full_name: dsForm.contact_name.trim(),
          position: dsForm.contact_position.trim(),
          email: dsForm.contact_email.trim() || null,
          whatsapp: dsForm.contact_whatsapp.trim() || null,
        }
      : null;
    const stands = dsForm.stand_ids.map((id) => ({
      stand_id: id,
      package_id: dsForm.purchase[id] || null,
    }));
    if (
      !window.confirm(
        '¿Registrar la venta directa? Los stands elegidos pasarán de Disponible a Vendido.',
      )
    ) {
      return;
    }
    setSaving(true);
    try {
      const out = await api.post<DirectSaleOut>('/v1/admin/reservations/direct-sale', {
        company,
        contact,
        stands,
        executive_id: dsForm.executive_id,
        total_amount: override ? Number(override) : null,
        manual_reason: dsForm.manual_reason.trim(),
        advance_amount: dsForm.advance_amount.trim() ? Number(dsForm.advance_amount) : null,
        sale_date: dsForm.sale_date
          ? new Date(`${dsForm.sale_date}T12:00:00`).toISOString()
          : null,
        proof_key: dsForm.proof_key.trim() || null,
        contract_key: dsForm.contract_key.trim() || null,
        notes: dsForm.notes,
      });
      let message = `Venta directa registrada: ${out.stands.join(', ')} → ${out.lead_code} por $us ${out.total}.`;
      if (out.duplicates.length > 0) {
        message += ` Se detectaron ${out.duplicates.length} posibles duplicados de empresa: revísalos en «Duplicados».`;
      }
      setNotice(message);
      setShowDirectSale(false);
      setDsForm(emptyDirectSale());
      await loadLookups();
      await fetchRows(true, status, executiveId, null);
    } catch (e) {
      if (e instanceof ApiError) setFieldErrors(e.fields ?? {});
      setError(errorMessage(e, 'No pudimos registrar la venta directa.'));
    } finally {
      setSaving(false);
    }
  }

  // --- Ficha ---------------------------------------------------------------

  async function openDetail(row: EnrichedRow) {
    setDetailRow(row);
    setAuditRows([]);
    try {
      const out = await api.get<PageOut<AuditRow>>(
        `/v1/admin/audit?entity=reservations&entity_id=${row.id}&limit=25`,
      );
      setAuditRows(out.items);
    } catch {
      // El historial es opcional: la ficha se muestra igual.
    }
  }

  // --- Render --------------------------------------------------------------

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Reservas y ventas</h1>
          <p>Operación completa de la Expo El Alto 2027: reservas, ventas y venta directa.</p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-dark"
            onClick={() => {
              setShowDirectSale((v) => !v);
              setFieldErrors({});
            }}>
            <ShoppingCart size={16} aria-hidden="true" /> Registrar venta directa
          </button>
          <button className="btn btn-outline-dark" onClick={() => exportCsv(filtered)}>
            <Download size={16} aria-hidden="true" /> Exportar
          </button>
        </div>
      </div>

      {error && (
        <p className="panel-error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="panel-notice" role="status">
          {notice}
        </p>
      )}

      {showDirectSale && (
        <section className="panel-panel">
          <h2>
            <ShoppingCart size={16} aria-hidden="true" /> Registrar venta directa
          </h2>
          <div className="inner panel-form-grid">
            <p>
              Registra stands vendidos fuera del flujo web: no pasa por bloqueo ni reserva. Si
              algún stand ya no está disponible, no se registra nada y se indica cuál.
            </p>
            <label>
              Empresa *
              <select value={dsForm.company_mode}
                onChange={(e) =>
                  setDsForm({ ...dsForm, company_mode: e.target.value as 'existente' | 'nueva' })
                }>
                <option value="existente">Empresa existente</option>
                <option value="nueva">Empresa nueva</option>
              </select>
            </label>
            {dsForm.company_mode === 'existente' ? (
              <label>
                Empresa existente *
                <select value={dsForm.company_id}
                  onChange={(e) => setDsForm({ ...dsForm, company_id: e.target.value })}>
                  <option value="">Elige una empresa…</option>
                  {companyList.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.legal_name} · {c.city || c.country}
                    </option>
                  ))}
                </select>
                <FieldError message={fieldErrors.company_id} />
              </label>
            ) : (
              <>
                <label>
                  Razón social *
                  <input value={dsForm.legal_name}
                    onChange={(e) => setDsForm({ ...dsForm, legal_name: e.target.value })} />
                  <FieldError message={fieldErrors.legal_name} />
                </label>
                <label>
                  Rubro {rubroList.length > 0 ? '*' : ''}
                  <select value={dsForm.rubro_id}
                    onChange={(e) => setDsForm({ ...dsForm, rubro_id: e.target.value })}>
                    <option value="">Sin rubro</option>
                    {rubroList.map((r) => (
                      <option key={r.id} value={r.id}>{r.name}</option>
                    ))}
                  </select>
                  <FieldError message={fieldErrors.rubro_id} />
                </label>
                <label>
                  País *
                  <input value={dsForm.country}
                    onChange={(e) => setDsForm({ ...dsForm, country: e.target.value })} />
                  <FieldError message={fieldErrors.country} />
                </label>
                <label>
                  Departamento
                  <input value={dsForm.department}
                    onChange={(e) => setDsForm({ ...dsForm, department: e.target.value })} />
                </label>
                <label>
                  Ciudad *
                  <input value={dsForm.city}
                    onChange={(e) => setDsForm({ ...dsForm, city: e.target.value })} />
                  <FieldError message={fieldErrors.city} />
                </label>
                <label>
                  NIT
                  <input value={dsForm.tax_id}
                    onChange={(e) => setDsForm({ ...dsForm, tax_id: e.target.value })} />
                </label>
              </>
            )}
            <p className="panel-empty">
              Si la empresa es nueva y parece existir, el sistema la marcará como posible
              duplicado para revisión en «Duplicados».
            </p>

            <label>
              Nombre del contacto
              <input value={dsForm.contact_name}
                onChange={(e) => setDsForm({ ...dsForm, contact_name: e.target.value })} />
            </label>
            <label>
              Cargo del contacto
              <input value={dsForm.contact_position}
                onChange={(e) => setDsForm({ ...dsForm, contact_position: e.target.value })} />
            </label>
            <label>
              Correo del contacto
              <input type="email" value={dsForm.contact_email}
                onChange={(e) => setDsForm({ ...dsForm, contact_email: e.target.value })} />
            </label>
            <label>
              WhatsApp del contacto
              <input value={dsForm.contact_whatsapp}
                onChange={(e) => setDsForm({ ...dsForm, contact_whatsapp: e.target.value })} />
            </label>

            <div>
              <span className="panel-section-title">Stand(s) *</span>
              <p className="panel-empty">
                Solo stands disponibles y habilitados. Con paquete, el grupo debe completar sus
                stands del mismo tipo y zona.
              </p>
              <FieldError message={fieldErrors.stands} />
              {availableStands.length === 0 ? (
                <p className="panel-empty">No hay stands disponibles ahora.</p>
              ) : (
                <table className="panel-table">
                  <thead>
                    <tr>
                      <th></th>
                      <th>Stand</th>
                      <th>Zona</th>
                      <th>Tipo</th>
                      <th>Área</th>
                      <th>Opción de compra</th>
                    </tr>
                  </thead>
                  <tbody>
                    {availableStands.map((s) => (
                      <tr key={s.id}>
                        <td>
                          <input type="checkbox" checked={dsForm.stand_ids.includes(s.id)}
                            onChange={() => toggleDsStand(s.id)}
                            aria-label={`Elegir ${s.code}`} />
                        </td>
                        <td>{s.code}</td>
                        <td>{zoneList.find((z) => z.id === s.zone_id)?.name ?? '—'}</td>
                        <td>{TYPE_LABEL[s.type] ?? s.type}</td>
                        <td>{s.area_m2} m²</td>
                        <td>
                          <select value={dsForm.purchase[s.id] ?? ''}
                            disabled={!dsForm.stand_ids.includes(s.id)}
                            onChange={(e) =>
                              setDsForm({
                                ...dsForm,
                                purchase: { ...dsForm.purchase, [s.id]: e.target.value },
                              })
                            }
                            aria-label={`Opción de compra de ${s.code}`}>
                            <option value="">Solo stand (beneficios estándar)</option>
                            {pkgList
                              .filter(
                                (p) =>
                                  p.active &&
                                  (p.applies_to === 'ambos' || p.applies_to === s.type),
                              )
                              .map((p) => (
                                <option key={p.id} value={p.id}>
                                  {p.name} ({p.stands_count} stand{p.stands_count > 1 ? 's' : ''})
                                </option>
                              ))}
                          </select>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

            <label>
              Ejecutivo que cerró la venta *
              <select value={dsForm.executive_id}
                onChange={(e) => setDsForm({ ...dsForm, executive_id: e.target.value })}>
                <option value="">Elige un ejecutivo…</option>
                {execList.map((x) => (
                  <option key={x.user.id} value={x.user.id}>{x.user.full_name}</option>
                ))}
              </select>
              <FieldError message={fieldErrors.executive_id} />
            </label>

            <label>
              Monto total ($us) — calculado: $us {estimatedTotal.toFixed(2)}
              <input type="number" min="0" step="0.01"
                placeholder={`Se usará el calculado ($us ${estimatedTotal.toFixed(2)})`}
                value={dsForm.total_override}
                onChange={(e) => setDsForm({ ...dsForm, total_override: e.target.value })} />
            </label>
            <label>
              Motivo (si el monto difiere del calculado)
              <input value={dsForm.manual_reason}
                onChange={(e) => setDsForm({ ...dsForm, manual_reason: e.target.value })} />
              <FieldError message={fieldErrors.manual_reason} />
            </label>
            <label>
              Anticipo pagado ($us)
              <input type="number" min="0" step="0.01" value={dsForm.advance_amount}
                onChange={(e) => setDsForm({ ...dsForm, advance_amount: e.target.value })} />
            </label>
            <label>
              Fecha de la venta
              <input type="date" value={dsForm.sale_date}
                onChange={(e) => setDsForm({ ...dsForm, sale_date: e.target.value })} />
            </label>
            <label>
              Comprobante de pago (referencia)
              <input value={dsForm.proof_key}
                placeholder="Requerido si hay anticipo (PDF o imagen, máx. 10 MB)"
                onChange={(e) => setDsForm({ ...dsForm, proof_key: e.target.value })} />
            </label>
            <label>
              Contrato firmado (referencia)
              <input value={dsForm.contract_key}
                placeholder="PDF"
                onChange={(e) => setDsForm({ ...dsForm, contract_key: e.target.value })} />
            </label>
            <label>
              Notas
              <input value={dsForm.notes}
                onChange={(e) => setDsForm({ ...dsForm, notes: e.target.value })} />
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark" disabled={saving}
                onClick={() => void submitDirectSale()}>
                {saving ? 'Registrando…' : 'Registrar venta'}
              </button>
              <button className="btn btn-outline-dark" onClick={() => setShowDirectSale(false)}>
                Cancelar
              </button>
            </div>
            <p className="panel-empty">
              Moneda por defecto: USD (la de Configuración). La carga de archivos del comprobante y
              el contrato se habilita con el almacenamiento de archivos; mientras tanto se registra
              la referencia.
            </p>
          </div>
        </section>
      )}

      <section className="panel-panel">
        <h2>Filtros</h2>
        <div className="inner panel-filters">
          <select value={status}
            onChange={(e) => applyServerFilters(e.target.value, executiveId)} aria-label="Estado">
            <option value="">Todos los estados</option>
            {Object.entries(STATUS_LABEL).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          <select value={executiveId}
            onChange={(e) => applyServerFilters(status, e.target.value)} aria-label="Ejecutivo">
            <option value="">Todos los ejecutivos</option>
            {execList.map((x) => (
              <option key={x.user.id} value={x.user.id}>{x.user.full_name}</option>
            ))}
          </select>
          <select value={zone} onChange={(e) => setZone(e.target.value)} aria-label="Zona">
            <option value="">Todas las zonas</option>
            {zoneList.map((z) => (
              <option key={z.id} value={z.name}>{z.name}</option>
            ))}
          </select>
          <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Tipo">
            <option value="">Todos los tipos</option>
            <option value="interior">Interior</option>
            <option value="exterior">Exterior</option>
          </select>
          <input type="date" value={from} onChange={(e) => setFrom(e.target.value)}
            aria-label="Reservadas desde" />
          <input type="date" value={to} onChange={(e) => setTo(e.target.value)}
            aria-label="Reservadas hasta" />
        </div>
      </section>

      {(sellRow && sellForm) && (
        <section className="panel-panel">
          <h2>
            <CheckCircle2 size={16} aria-hidden="true" /> Confirmar venta · {sellRow.stand_code}
          </h2>
          <div className="inner panel-form-grid">
            <label>
              Monto total ($us) — calculado: {money(sellRow.total_amount)}
              <input type="number" min="0" step="0.01" value={sellForm.total_amount}
                onChange={(e) => setSellForm({ ...sellForm, total_amount: e.target.value })} />
            </label>
            <label>
              Motivo (si el monto difiere del calculado)
              <input value={sellForm.manual_reason}
                onChange={(e) => setSellForm({ ...sellForm, manual_reason: e.target.value })} />
              <FieldError message={fieldErrors.manual_reason} />
            </label>
            <label>
              Anticipo pagado ($us)
              <input type="number" min="0" step="0.01" value={sellForm.advance_amount}
                onChange={(e) => setSellForm({ ...sellForm, advance_amount: e.target.value })} />
            </label>
            <label>
              Comprobante de pago (referencia)
              <input value={sellForm.proof_key}
                placeholder="Requerido si hay anticipo"
                onChange={(e) => setSellForm({ ...sellForm, proof_key: e.target.value })} />
              <FieldError message={fieldErrors.proof_key} />
            </label>
            <label>
              Contrato firmado (referencia)
              <input value={sellForm.contract_key}
                onChange={(e) => setSellForm({ ...sellForm, contract_key: e.target.value })} />
            </label>
            <label>
              Notas
              <input value={sellForm.notes}
                onChange={(e) => setSellForm({ ...sellForm, notes: e.target.value })} />
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark" disabled={saving} onClick={() => void submitSell()}>
                {saving ? 'Guardando…' : 'Confirmar venta'}
              </button>
              <button className="btn btn-outline-dark"
                onClick={() => {
                  setSellRow(null);
                  setSellForm(null);
                }}>
                Cancelar
              </button>
            </div>
          </div>
        </section>
      )}

      {releaseRow && (
        <section className="panel-panel">
          <h2>
            <XCircle size={16} aria-hidden="true" /> Liberar stand · {releaseRow.stand_code}
          </h2>
          <div className="inner panel-form-grid">
            <p>
              El stand vuelve a Disponible y la oportunidad {releaseRow.lead_code} cambia de etapa.
            </p>
            <label>
              Motivo *
              <input value={releaseForm.reason}
                onChange={(e) => setReleaseForm({ ...releaseForm, reason: e.target.value })} />
              <FieldError message={fieldErrors.reason} />
            </label>
            <label>
              Etapa del lead
              <select value={releaseForm.stage}
                onChange={(e) => setReleaseForm({ ...releaseForm, stage: e.target.value })}>
                {LEAD_STAGES.map((s) => (
                  <option key={s.value} value={s.value}>{s.label}</option>
                ))}
              </select>
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark" disabled={saving} onClick={() => void submitRelease()}>
                {saving ? 'Guardando…' : 'Liberar stand'}
              </button>
              <button className="btn btn-outline-dark" onClick={() => setReleaseRow(null)}>
                Cancelar
              </button>
            </div>
          </div>
        </section>
      )}

      {cancelRow && (
        <section className="panel-panel">
          <h2>
            <XCircle size={16} aria-hidden="true" /> Cancelar venta · {cancelRow.stand_code}
          </h2>
          <div className="inner panel-form-grid">
            <p>
              Solo el administrador cancela ventas. El stand {cancelRow.stand_code} vuelve a
              Disponible y la oportunidad {cancelRow.lead_code} cambia de etapa.
            </p>
            <label>
              Motivo *
              <input value={cancelForm.reason}
                onChange={(e) => setCancelForm({ ...cancelForm, reason: e.target.value })} />
              <FieldError message={fieldErrors.reason} />
            </label>
            <label>
              Etapa del lead
              <select value={cancelForm.stage}
                onChange={(e) => setCancelForm({ ...cancelForm, stage: e.target.value })}>
                {LEAD_STAGES.map((s) => (
                  <option key={s.value} value={s.value}>{s.label}</option>
                ))}
              </select>
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark" disabled={saving} onClick={() => void submitCancel()}>
                {saving ? 'Guardando…' : 'Cancelar venta'}
              </button>
              <button className="btn btn-outline-dark" onClick={() => setCancelRow(null)}>
                Cerrar
              </button>
            </div>
          </div>
        </section>
      )}

      <section className="panel-panel">
        <h2>
          Reservas y ventas ({filtered.length}
          {filtered.length !== rows.length ? ` de ${rows.length}` : ''})
        </h2>
        <div className="inner">
          {loading ? (
            <p className="panel-empty">Cargando reservas…</p>
          ) : filtered.length === 0 ? (
            <p className="panel-empty">No hay reservas ni ventas con esos filtros.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Empresa</th>
                  <th>Stand</th>
                  <th>Paquete</th>
                  <th>Estado</th>
                  <th>Monto</th>
                  <th>Anticipo</th>
                  <th>Ejecutivo</th>
                  <th>Reservada</th>
                  <th>Vendida</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((r) => (
                  <tr key={r.id}>
                    <td>{r.lead_code || r.id.slice(0, 8)}</td>
                    <td>{r.company_name}</td>
                    <td>{r.stand_code}</td>
                    <td>{r.package_name}</td>
                    <td>
                      <span className={`panel-badge estado-${r.status}`}>
                        {STATUS_LABEL[r.status] ?? r.status}
                      </span>
                    </td>
                    <td>{money(r.total_amount)}</td>
                    <td>{money(r.advance_amount)}</td>
                    <td>{r.executive_name}</td>
                    <td>{formatDate(r.reserved_at)}</td>
                    <td>{r.sold_at ? formatDate(r.sold_at) : '—'}</td>
                    <td>
                      <div className="panel-actions">
                        <button className="btn btn-outline-dark btn-sm"
                          onClick={() => void openDetail(r)}>
                          <FileText size={14} aria-hidden="true" /> Ficha
                        </button>
                        {r.status === 'reservado' && (
                          <>
                            <button className="btn btn-dark btn-sm"
                              onClick={() => openSell(r)}>
                              <CheckCircle2 size={14} aria-hidden="true" /> Confirmar venta
                            </button>
                            <button className="btn btn-outline-dark btn-sm"
                              onClick={() => openRelease(r)}>
                              <XCircle size={14} aria-hidden="true" /> Liberar
                            </button>
                          </>
                        )}
                        {r.status === 'vendido' && (
                          <button className="btn btn-outline-dark btn-sm"
                            onClick={() => openCancel(r)}>
                            <XCircle size={14} aria-hidden="true" /> Cancelar venta
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {nextCursor && (
            <div className="panel-actions">
              <button className="btn btn-outline-dark"
                onClick={() => void fetchRows(false, status, executiveId, nextCursor)}>
                Cargar más
              </button>
            </div>
          )}
        </div>
      </section>

      {detailRow && (
        <section className="panel-panel">
          <h2>
            <FileText size={16} aria-hidden="true" /> Ficha · {detailRow.stand_code} ·{' '}
            {detailRow.company_name}
          </h2>
          <div className="inner">
            <table className="panel-table">
              <tbody>
                <tr>
                  <th>Código</th>
                  <td>{detailRow.lead_code || detailRow.id.slice(0, 8)}</td>
                  <th>Empresa</th>
                  <td>{detailRow.company_name}</td>
                </tr>
                <tr>
                  <th>Stand</th>
                  <td>
                    {detailRow.stand_code} · {detailRow.zone_name} ·{' '}
                    {TYPE_LABEL[detailRow.stand_type] ?? detailRow.stand_type}
                  </td>
                  <th>Paquete</th>
                  <td>{detailRow.package_name}</td>
                </tr>
                <tr>
                  <th>Estado</th>
                  <td>{STATUS_LABEL[detailRow.status] ?? detailRow.status}</td>
                  <th>Ejecutivo</th>
                  <td>{detailRow.executive_name}</td>
                </tr>
                <tr>
                  <th>Monto</th>
                  <td>{money(detailRow.total_amount)}</td>
                  <th>Anticipo</th>
                  <td>{money(detailRow.advance_amount)}</td>
                </tr>
                <tr>
                  <th>Reservada</th>
                  <td>{formatDate(detailRow.reserved_at)}</td>
                  <th>Vendida</th>
                  <td>{detailRow.sold_at ? formatDate(detailRow.sold_at) : '—'}</td>
                </tr>
                <tr>
                  <th>Comprobante</th>
                  <td>{detailRow.proof_key || '—'}</td>
                  <th>Contrato</th>
                  <td>{detailRow.contract_key || '—'}</td>
                </tr>
                <tr>
                  <th>Notas</th>
                  <td colSpan={3}>{detailRow.notes || '—'}</td>
                </tr>
              </tbody>
            </table>
            <p className="panel-empty">
              El comprobante y el contrato se muestran por referencia: la descarga se habilita con
              el almacenamiento de archivos.
            </p>

            <h3 className="panel-section-title">Historial</h3>
            {auditRows.length === 0 ? (
              <p className="panel-empty">Sin movimientos de auditoría registrados aún.</p>
            ) : (
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Acción</th>
                    <th>Origen</th>
                    <th>Detalle</th>
                  </tr>
                </thead>
                <tbody>
                  {auditRows.map((a) => (
                    <tr key={a.id}>
                      <td>{formatDate(a.created_at)}</td>
                      <td>{a.action}</td>
                      <td>{a.actor_kind}</td>
                      <td>{Object.entries(a.diff).map(([k, v]) => `${k}: ${String(v)}`).join(' · ') || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div className="panel-actions">
              <button className="btn btn-outline-dark" onClick={() => setDetailRow(null)}>
                Cerrar
              </button>
            </div>
          </div>
        </section>
      )}
    </>
  );
}
