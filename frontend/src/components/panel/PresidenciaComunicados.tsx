/**
 * Comunicados (docs/03 §5): lectura de los comunicados vigentes.
 */

import { AnnouncementList, usePresidenciaAnnouncements } from './PresidenciaShared';

export default function PresidenciaComunicados() {
  const { rows, error } = usePresidenciaAnnouncements();

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Comunicados</h1>
          <p>Comunicados vigentes para Presidencia (solo lectura).</p>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      <section className="panel-panel">
        <h2>Comunicados ({rows.length})</h2>
        <div className="inner">
          <AnnouncementList rows={rows} />
        </div>
      </section>
    </>
  );
}
