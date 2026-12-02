/**
 * Inicio del panel de Presidencia (docs/03 §5): SOLO LECTURA. Ocupación,
 * avance de meta, ventas, embudo resumido, leads nuevos y ranking de
 * ejecutivos. Las demás pantallas están en el menú lateral.
 */

import { Card, ExecutiveTable, usePresidenciaDashboard } from './PresidenciaShared';

export default function PresidenciaHome() {
  const { data, error } = usePresidenciaDashboard();

  if (error) return <p className="panel-error" role="alert">{error}</p>;
  if (!data) return <p className="panel-empty">Cargando…</p>;

  const { ocupacion, ventas, ventas_detalle, embudo, leads_nuevos, ranking_ejecutivos } = data;

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Presidencia</h1>
          <p>Vista de solo lectura del avance comercial.</p>
        </div>
      </div>

      <div className="panel-cards">
        <Card label="Ocupación" value={`${ocupacion.porcentaje_ocupado}%`}
          sub={`${(ocupacion.por_estado.reservado ?? 0) + (ocupacion.por_estado.vendido ?? 0)} de ${ocupacion.total} stands`} />
        <Card label="Avance de meta" value={`${ocupacion.avance_meta}%`} />
        <Card label="Monto vendido" value={`$us ${ventas.monto_vendido.toLocaleString('es-BO')}`}
          sub={`Anticipos: $us ${ventas.anticipos.toLocaleString('es-BO')}`} />
        <Card label="Leads · semana" value={leads_nuevos.semana} />
        <Card label="Sin primer contacto" value={leads_nuevos.sin_primer_contacto} />
        <Card
          label="Proyección al evento"
          value={
            ventas_detalle.proyeccion.monto_proyectado !== null
              ? `$us ${ventas_detalle.proyeccion.monto_proyectado.toLocaleString('es-BO')}`
              : '—'
          }
        />
      </div>

      <section className="panel-panel">
        <h2>Embudo resumido</h2>
        <div className="inner">
          <table className="panel-table">
            <thead>
              <tr>
                <th>Etapa</th>
                <th>Oportunidades</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(embudo).map(([stage, count]) => (
                <tr key={stage}>
                  <td>{stage.replace(/_/g, ' ')}</td>
                  <td>{count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <ExecutiveTable rows={ranking_ejecutivos} ranking />
    </>
  );
}
