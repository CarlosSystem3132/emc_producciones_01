/**
 * Mis reportes (docs/03 §4.10): ocupación general (solo lectura), oportunidades
 * propias por etapa, actividad, ventas y progreso frente a la meta, con filtros
 * de fecha y exportación CSV.
 */

import { useCallback, useEffect, useState } from 'react';
import { Download, RefreshCw } from 'lucide-react';
import { exec } from '../../lib/panel/api';
import type { ExecReports as ReportsData } from '../../lib/panel/types';

/** Descarga un CSV generado en el navegador. */
function downloadCsv(filename: string, rows: Array<Array<string | number>>): void {
  const csv = rows
    .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
    .join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export default function ExecReports() {
  const [data, setData] = useState<ReportsData | null>(null);
  const [error, setError] = useState('');
  const [desde, setDesde] = useState('');
  const [hasta, setHasta] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      setData(await exec.reports(desde || undefined, hasta || undefined));
    } catch {
      setError('No pudimos cargar tus reportes.');
    }
  }, [desde, hasta]);

  useEffect(() => {
    void load();
  }, [load]);

  if (error) return <p className="panel-error" role="alert">{error}</p>;
  if (!data) return <p className="panel-empty">Cargando reportes…</p>;

  const { ocupacion, oportunidades_por_etapa, actividad, ventas, progreso } = data;

  function exportCsv() {
    const rows: Array<Array<string | number>> = [
      ['Mis reportes', `${desde || 'inicio'} a ${hasta || 'hoy'}`],
      [],
      ['Oportunidades por etapa', 'Cantidad'],
      ...Object.entries(oportunidades_por_etapa).map(([etapa, n]) => [etapa, n]),
      [],
      ['Actividad por día', 'Registros'],
      ...actividad.por_dia.map((d) => [d.dia, d.total]),
      [],
      ['Ventas del período', 'Valor'],
      ['Cantidad', ventas.cantidad],
      ['Monto ($us)', ventas.monto],
      ['Anticipos ($us)', ventas.anticipos],
      [],
      ['Progreso frente a la meta', 'Valor'],
      ['Meta ($us)', progreso.meta ?? 'sin meta'],
      ['Vendido ($us)', progreso.vendido],
      ['Avance (%)', progreso.porcentaje ?? '—'],
    ];
    downloadCsv('mis-reportes.csv', rows);
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Mis reportes</h1>
          <p>Tu actividad, ventas y progreso. La ocupación es general (solo lectura).</p>
        </div>
        <div className="panel-actions">
          <button className="btn btn-outline-dark" onClick={exportCsv}>
            <Download size={16} aria-hidden="true" /> Exportar CSV
          </button>
        </div>
      </div>

      <section className="panel-panel">
        <h2>
          <RefreshCw size={16} aria-hidden="true" /> Filtro de fechas
        </h2>
        <div className="inner panel-form-grid">
          <label>
            Desde
            <input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} />
          </label>
          <label>
            Hasta
            <input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} />
          </label>
          <div className="panel-actions">
            <button className="btn btn-dark" onClick={() => void load()}>
              Aplicar
            </button>
            <button className="btn btn-outline-dark"
              onClick={() => {
                setDesde('');
                setHasta('');
              }}>
              Limpiar
            </button>
          </div>
        </div>
      </section>

      <div className="panel-cards">
        <div className="panel-card">
          <div className="lbl">Oportunidades del período</div>
          <div className="val">
            {Object.values(oportunidades_por_etapa).reduce((a, b) => a + b, 0)}
          </div>
        </div>
        <div className="panel-card">
          <div className="lbl">Actividades registradas</div>
          <div className="val">{actividad.total}</div>
        </div>
        <div className="panel-card">
          <div className="lbl">Ventas del período</div>
          <div className="val">{ventas.cantidad}</div>
          <div className="sub">$us {ventas.monto.toLocaleString('es-BO')}</div>
        </div>
        <div className="panel-card">
          <div className="lbl">Avance de meta</div>
          <div className="val">
            {progreso.porcentaje !== null ? `${progreso.porcentaje}%` : '—'}
          </div>
          <div className="sub">
            {progreso.meta !== null
              ? `$us ${progreso.vendido.toLocaleString('es-BO')} de $us ${progreso.meta.toLocaleString('es-BO')}`
              : 'Sin meta asignada'}
          </div>
        </div>
      </div>

      <section className="panel-panel">
        <h2>Mis oportunidades por etapa</h2>
        <div className="inner">
          {Object.keys(oportunidades_por_etapa).length === 0 ? (
            <p className="panel-empty">Sin oportunidades en el rango.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Etapa</th>
                  <th>Cantidad</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(oportunidades_por_etapa).map(([etapa, n]) => (
                  <tr key={etapa}>
                    <td>{etapa.replace(/_/g, ' ')}</td>
                    <td>{n}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>Mi actividad por día</h2>
        <div className="inner">
          {actividad.por_dia.length === 0 ? (
            <p className="panel-empty">Sin actividades en el rango.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Día</th>
                  <th>Registros</th>
                </tr>
              </thead>
              <tbody>
                {actividad.por_dia.map((d) => (
                  <tr key={d.dia}>
                    <td>{d.dia}</td>
                    <td>{d.total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>Ocupación general (solo lectura)</h2>
        <div className="inner">
          <table className="panel-table">
            <thead>
              <tr>
                <th>Estado</th>
                <th>Stands</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(ocupacion.por_estado).map(([estado, n]) => (
                <tr key={estado}>
                  <td>{estado.replace(/_/g, ' ')}</td>
                  <td>{n}</td>
                </tr>
              ))}
              <tr>
                <td>
                  <strong>Total</strong>
                </td>
                <td>
                  <strong>{ocupacion.total}</strong>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
