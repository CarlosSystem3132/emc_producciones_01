/**
 * Ejecutivos (docs/03 §5, solo lectura): oportunidades, actividad, ventas y
 * progreso por ejecutivo.
 */

import { ExecutiveTable, usePresidenciaExecutives } from './PresidenciaShared';

export default function PresidenciaEjecutivos() {
  const { rows, error } = usePresidenciaExecutives();

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Ejecutivos</h1>
          <p>Desempeño por ejecutivo (solo lectura).</p>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {rows.length === 0 && !error ? (
        <p className="panel-empty">Cargando desempeño…</p>
      ) : (
        <ExecutiveTable rows={rows} />
      )}
    </>
  );
}
