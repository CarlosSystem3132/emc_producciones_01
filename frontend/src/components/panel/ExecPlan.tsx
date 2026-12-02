/**
 * Plano y reservas del ejecutivo (docs/03 §4.6): estado de todos los stands
 * (los datos de clientes solo en los propios), «Reservar para un cliente» y la
 * lista de reservas/ventas con «Liberar» y «Registrar venta».
 */

import { useCallback, useEffect, useMemo, useState } from 'react';
import { CheckCircle2, Lock, XCircle } from 'lucide-react';
import { exec } from '../../lib/panel/api';
import type { LeadOut, ReservationRow, StandOut } from '../../lib/panel/types';

const ZONES = ['', 'este', 'oeste', 'norte', 'sur'];
const TYPES = ['', 'interior', 'exterior'];
const STATUSES = ['', 'disponible', 'bloqueado_temporal', 'reservado', 'vendido'];

export default function ExecPlan() {
  const [stands, setStands] = useState<StandOut[]>([]);
  const [leads, setLeads] = useState<LeadOut[]>([]);
  const [reservations, setReservations] = useState<ReservationRow[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [zone, setZone] = useState('');
  const [type, setType] = useState('');
  const [status, setStatus] = useState('');

  const [reserveStand, setReserveStand] = useState<StandOut | null>(null);
  const [reserveLead, setReserveLead] = useState('');
  const [sellRow, setSellRow] = useState<ReservationRow | null>(null);
  const [sellForm, setSellForm] = useState({ total_amount: '', manual_reason: '', advance_amount: '', proof_key: '', notes: '' });

  const load = useCallback(async () => {
    try {
      const [standRows, leadPage, resPage] = await Promise.all([
        exec.stands(),
        exec.leads({ open_only: true }),
        exec.reservations(),
      ]);
      setStands(standRows);
      setLeads(leadPage.items);
      setReservations(resPage.items);
    } catch {
      setError('No pudimos cargar el plano.');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const filtered = useMemo(
    () =>
      stands.filter(
        (s) =>
          (!zone || s.zone_name === zone) &&
          (!type || s.type === type) &&
          (!status || s.status === status),
      ),
    [stands, zone, type, status],
  );

  async function confirmReserve() {
    if (!reserveStand || !reserveLead) return;
    setError('');
    try {
      await exec.reserve(reserveStand.id, reserveLead);
      setNotice(`Stand ${reserveStand.code} reservado.`);
      setReserveStand(null);
      setReserveLead('');
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos reservar el stand.');
    }
  }

  function openSell(row: ReservationRow) {
    setSellRow(row);
    setSellForm({
      total_amount: row.total_amount ?? '',
      manual_reason: '',
      advance_amount: row.advance_amount ?? '',
      proof_key: '',
      notes: row.notes ?? '',
    });
  }

  async function confirmSell() {
    if (!sellRow) return;
    setError('');
    try {
      await exec.sellReservation(sellRow.id, {
        total_amount: sellForm.total_amount ? Number(sellForm.total_amount) : null,
        manual_reason: sellForm.manual_reason,
        advance_amount: sellForm.advance_amount ? Number(sellForm.advance_amount) : null,
        proof_key: sellForm.proof_key || null,
        notes: sellForm.notes,
      });
      setNotice(`Venta registrada del stand ${sellRow.stand_code}.`);
      setSellRow(null);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos registrar la venta.');
    }
  }

  async function release(row: ReservationRow) {
    const reason = window.prompt(`Motivo para liberar el stand ${row.stand_code}:`, '');
    if (!reason || !reason.trim()) return;
    setError('');
    try {
      await exec.releaseReservation(row.id, reason.trim());
      setNotice(`Stand ${row.stand_code} liberado.`);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos liberar el stand.');
    }
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Plano y reservas</h1>
          <p>Los datos de clientes solo aparecen en tus propios stands.</p>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-notice" role="status">{notice}</p>}

      <section className="panel-panel">
        <h2>
          <Lock size={16} aria-hidden="true" /> Stands ({filtered.length})
        </h2>
        <div className="inner">
          <div className="panel-filters">
            <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Estado">
              {STATUSES.map((s) => (
                <option key={s} value={s}>{s || 'Todos los estados'}</option>
              ))}
            </select>
            <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Tipo">
              {TYPES.map((t) => (
                <option key={t} value={t}>{t || 'Todos los tipos'}</option>
              ))}
            </select>
            <select value={zone} onChange={(e) => setZone(e.target.value)} aria-label="Zona">
              {ZONES.map((z) => (
                <option key={z} value={z}>{z || 'Todas las zonas'}</option>
              ))}
            </select>
          </div>

          <table className="panel-table">
            <thead>
              <tr>
                <th>Código</th>
                <th>Zona</th>
                <th>Tipo</th>
                <th>Área</th>
                <th>Estado</th>
                <th>Cliente (solo tus stands)</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((s) => (
                <tr key={s.id}>
                  <td>{s.code}</td>
                  <td>{s.zone_name}</td>
                  <td>{s.type}</td>
                  <td>{s.area_m2} m²</td>
                  <td>
                    <span className={`panel-badge estado-${s.status}`}>{s.status}</span>
                    {!s.enabled && <span className="panel-badge">inhabilitado</span>}
                  </td>
                  <td>
                    {s.company_name
                      ? `${s.company_name}${s.lead_code ? ` (${s.lead_code})` : ''}`
                      : '—'}
                  </td>
                  <td>
                    {s.status === 'disponible' && s.enabled && (
                      <button className="btn btn-outline-dark btn-sm"
                        onClick={() => setReserveStand(s)}>
                        Reservar para un cliente
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {reserveStand && (
        <section className="panel-panel">
          <h2>Reservar {reserveStand.code} para un cliente</h2>
          <div className="inner panel-form-grid">
            <label>
              Oportunidad propia
              <select value={reserveLead} onChange={(e) => setReserveLead(e.target.value)}>
                <option value="">Elige una oportunidad…</option>
                {leads.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.code} · {l.company_name} · {l.stage}
                  </option>
                ))}
              </select>
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark" disabled={!reserveLead} onClick={() => void confirmReserve()}>
                Reservar
              </button>
              <button className="btn btn-outline-dark" onClick={() => setReserveStand(null)}>
                Cancelar
              </button>
            </div>
          </div>
        </section>
      )}

      <section className="panel-panel">
        <h2>Reservas y ventas ({reservations.length})</h2>
        <div className="inner">
          {reservations.length === 0 ? (
            <p className="panel-empty">No tienes reservas ni ventas registradas.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Estado</th>
                  <th>Stand</th>
                  <th>Empresa</th>
                  <th>Monto</th>
                  <th>Reservada</th>
                  <th>Vendida</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {reservations.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <span className={`panel-badge estado-${r.status}`}>{r.status}</span>
                    </td>
                    <td>{r.stand_code}</td>
                    <td>{r.company_name}</td>
                    <td>{r.total_amount ? `$us ${r.total_amount}` : '—'}</td>
                    <td>{new Date(r.reserved_at).toLocaleDateString('es-BO')}</td>
                    <td>{r.sold_at ? new Date(r.sold_at).toLocaleDateString('es-BO') : '—'}</td>
                    <td>
                      {r.status === 'reservado' && (
                        <div className="panel-actions">
                          <button className="btn btn-dark btn-sm" onClick={() => openSell(r)}>
                            <CheckCircle2 size={14} aria-hidden="true" /> Registrar venta
                          </button>
                          <button className="btn btn-outline-dark btn-sm" onClick={() => void release(r)}>
                            <XCircle size={14} aria-hidden="true" /> Liberar
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      {sellRow && (
        <section className="panel-panel">
          <h2>Registrar venta · {sellRow.stand_code}</h2>
          <div className="inner panel-form-grid">
            <label>
              Monto total ($us)
              <input value={sellForm.total_amount}
                onChange={(e) => setSellForm({ ...sellForm, total_amount: e.target.value })} />
            </label>
            <label>
              Motivo (si el monto difiere del calculado)
              <input value={sellForm.manual_reason}
                onChange={(e) => setSellForm({ ...sellForm, manual_reason: e.target.value })} />
            </label>
            <label>
              Anticipo pagado ($us)
              <input value={sellForm.advance_amount}
                onChange={(e) => setSellForm({ ...sellForm, advance_amount: e.target.value })} />
            </label>
            <label>
              Comprobante de pago (referencia)*
              <input value={sellForm.proof_key}
                placeholder="Requerido si hay anticipo"
                onChange={(e) => setSellForm({ ...sellForm, proof_key: e.target.value })} />
            </label>
            <label>
              Notas
              <input value={sellForm.notes}
                onChange={(e) => setSellForm({ ...sellForm, notes: e.target.value })} />
            </label>
            <div className="panel-actions">
              <button className="btn btn-dark" onClick={() => void confirmSell()}>
                Confirmar venta
              </button>
              <button className="btn btn-outline-dark" onClick={() => setSellRow(null)}>
                Cancelar
              </button>
            </div>
            <p className="panel-empty">
              * La carga del archivo del comprobante se habilita con el almacenamiento de
              archivos (R2); mientras tanto se registra la referencia.
            </p>
          </div>
        </section>
      )}
    </>
  );
}
