/**
 * Ventas (docs/03 §5, solo lectura): monto vendido, anticipos, desglose por
 * paquete y rubro y proyección lineal simple al evento.
 */

import { Card, usePresidenciaDashboard } from './PresidenciaShared';

export default function PresidenciaVentas() {
  const { data, error } = usePresidenciaDashboard();

  if (error) return <p className="panel-error" role="alert">{error}</p>;
  if (!data) return <p className="panel-empty">Cargando ventas…</p>;

  const { ventas, ventas_detalle } = data;
  const { por_paquete, por_rubro, proyeccion } = ventas_detalle;

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Ventas</h1>
          <p>Vista de solo lectura del avance de ventas.</p>
        </div>
      </div>

      <div className="panel-cards">
        <Card label="Monto vendido" value={`$us ${ventas.monto_vendido.toLocaleString('es-BO')}`} />
        <Card label="Anticipos" value={`$us ${ventas.anticipos.toLocaleString('es-BO')}`} />
        <Card
          label="Proyección lineal al evento"
          value={
            proyeccion.monto_proyectado !== null
              ? `$us ${proyeccion.monto_proyectado.toLocaleString('es-BO')}`
              : '—'
          }
          sub={
            proyeccion.fecha_evento
              ? `Evento: ${proyeccion.fecha_evento}${proyeccion.ritmo_diario !== undefined ? ` · ritmo $us ${proyeccion.ritmo_diario}/día` : ''}`
              : 'Sin fecha de evento registrada'
          }
        />
      </div>

      <section className="panel-panel">
        <h2>Ventas por paquete</h2>
        <div className="inner">
          {por_paquete.length === 0 ? (
            <p className="panel-empty">Sin ventas registradas.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Paquete</th>
                  <th>Ventas</th>
                  <th>Monto</th>
                </tr>
              </thead>
              <tbody>
                {por_paquete.map((p) => (
                  <tr key={p.paquete}>
                    <td>{p.paquete}</td>
                    <td>{p.ventas}</td>
                    <td>$us {p.monto.toLocaleString('es-BO')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>Ventas por rubro</h2>
        <div className="inner">
          {por_rubro.length === 0 ? (
            <p className="panel-empty">Sin ventas registradas.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Rubro</th>
                  <th>Ventas</th>
                  <th>Monto</th>
                </tr>
              </thead>
              <tbody>
                {por_rubro.map((r) => (
                  <tr key={r.rubro}>
                    <td>{r.rubro}</td>
                    <td>{r.ventas}</td>
                    <td>$us {r.monto.toLocaleString('es-BO')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </>
  );
}
