/**
 * Ocupación (docs/03 §5, solo lectura): plano del sitio y tablas por estado,
 * zona y tipo.
 */

import InteractivePlano from '../InteractivePlano';
import { Card, OccupancyTables, usePresidenciaDashboard } from './PresidenciaShared';

export default function PresidenciaOcupacion() {
  const { data, error } = usePresidenciaDashboard();

  if (error) return <p className="panel-error" role="alert">{error}</p>;
  if (!data) return <p className="panel-empty">Cargando ocupación…</p>;

  const { ocupacion } = data;
  const ocupados = (ocupacion.por_estado.reservado ?? 0) + (ocupacion.por_estado.vendido ?? 0);

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Ocupación</h1>
          <p>Vista de solo lectura del inventario de stands.</p>
        </div>
      </div>

      <div className="panel-cards">
        <Card label="Ocupación" value={`${ocupacion.porcentaje_ocupado}%`}
          sub={`${ocupados} de ${ocupacion.total} stands`} />
        <Card label="Avance de meta" value={`${ocupacion.avance_meta}%`} />
        <Card label="Disponibles" value={ocupacion.por_estado.disponible ?? 0} />
      </div>

      <section className="panel-panel">
        <h2>Plano del sitio</h2>
        <div className="inner">
          <InteractivePlano />
        </div>
      </section>

      <OccupancyTables ocupacion={ocupacion} />
    </>
  );
}
