/**
 * Embudo (docs/03 §5, solo lectura): conversión entre etapas de las
 * oportunidades.
 */

import { Bars, usePresidenciaDashboard } from './PresidenciaShared';

const STAGE_ORDER = [
  'nuevo',
  'contactado',
  'en_seguimiento',
  'propuesta_enviada',
  'reservado',
  'vendido',
  'descartado',
];

export default function PresidenciaEmbudo() {
  const { data, error } = usePresidenciaDashboard();

  if (error) return <p className="panel-error" role="alert">{error}</p>;
  if (!data) return <p className="panel-empty">Cargando embudo…</p>;

  const { embudo } = data;
  const etapas = [
    ...STAGE_ORDER.filter((s) => s in embudo),
    ...Object.keys(embudo).filter((s) => !STAGE_ORDER.includes(s)),
  ];
  const total = Object.values(embudo).reduce((a, b) => a + b, 0);

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Embudo</h1>
          <p>Conversión por etapa de las oportunidades (solo lectura).</p>
        </div>
      </div>

      <section className="panel-panel">
        <h2>Oportunidades por etapa</h2>
        <div className="inner">
          {etapas.length === 0 ? (
            <p className="panel-empty">Aún no hay oportunidades.</p>
          ) : (
            <>
              <Bars rows={etapas.map((s) => ({ label: s.replace(/_/g, ' '), value: embudo[s] }))} />
              <table className="panel-table">
                <thead>
                  <tr>
                    <th>Etapa</th>
                    <th>Oportunidades</th>
                    <th>% del total</th>
                    <th>Conversión desde la etapa anterior</th>
                  </tr>
                </thead>
                <tbody>
                  {etapas.map((stage, i) => {
                    const count = embudo[stage];
                    const prev = i > 0 ? embudo[etapas[i - 1]] : null;
                    return (
                      <tr key={stage}>
                        <td>{stage.replace(/_/g, ' ')}</td>
                        <td>{count}</td>
                        <td>{total ? `${Math.round((count * 100) / total)}%` : '—'}</td>
                        <td>
                          {prev && prev > 0 ? `${Math.round((count * 100) / prev)}%` : '—'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </>
          )}
        </div>
      </section>
    </>
  );
}
