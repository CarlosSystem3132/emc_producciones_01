/**
 * Panel de Presidencia (docs/03 §5): SOLO LECTURA. Ocupación, avance de meta,
 * ventas, embudo, leads nuevos, ranking y desempeño de ejecutivos, comunicados.
 * «Reportes» llega con la Fase 5 (exportación CSV).
 */

import { useEffect, useState } from 'react';
import { presidencia } from '../../lib/panel/api';
import type {
  AnnouncementOut,
  ExecutiveLoad,
  PresidenciaDashboard,
} from '../../lib/panel/types';

type Tab = 'inicio' | 'ejecutivos' | 'comunicados';

export default function PresidenciaHome() {
  const [tab, setTab] = useState<Tab>('inicio');
  const [data, setData] = useState<PresidenciaDashboard | null>(null);
  const [executives, setExecutives] = useState<ExecutiveLoad[]>([]);
  const [announcements, setAnnouncements] = useState<AnnouncementOut[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    void Promise.all([presidencia.dashboard(), presidencia.executives(), presidencia.announcements()])
      .then(([dash, execs, comms]) => {
        setData(dash);
        setExecutives(execs);
        setAnnouncements(comms);
      })
      .catch(() => setError('No pudimos cargar el panel de Presidencia.'));
  }, []);

  if (error) return <p className="panel-error" role="alert">{error}</p>;
  if (!data) return <p className="panel-empty">Cargando…</p>;

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Presidencia</h1>
          <p>Vista de solo lectura del avance comercial.</p>
        </div>
        <div className="panel-actions">
          {(['inicio', 'ejecutivos', 'comunicados'] as Tab[]).map((t) => (
            <button key={t}
              className={`btn ${tab === t ? 'btn-dark' : 'btn-outline-dark'}`}
              onClick={() => setTab(t)}>
              {t === 'inicio' ? 'Inicio' : t === 'ejecutivos' ? 'Ejecutivos' : 'Comunicados'}
            </button>
          ))}
        </div>
      </div>

      {tab === 'inicio' && <Inicio data={data} />}
      {tab === 'ejecutivos' && <Ejecutivos rows={executives} />}
      {tab === 'comunicados' && <Comunicados rows={announcements} />}
    </>
  );
}

function Inicio({ data }: { data: PresidenciaDashboard }) {
  const { ocupacion, ventas, embudo, leads_nuevos, ranking_ejecutivos } = data;
  return (
    <>
      <div className="panel-cards">
        <Card label="Ocupación" value={`${ocupacion.porcentaje_ocupado}%`}
          sub={`${(ocupacion.por_estado.reservado ?? 0) + (ocupacion.por_estado.vendido ?? 0)} de ${ocupacion.total} stands`} />
        <Card label="Avance de meta" value={`${ocupacion.avance_meta}%`} />
        <Card label="Monto vendido" value={`$us ${ventas.monto_vendido.toLocaleString('es-BO')}`}
          sub={`Anticipos: $us ${ventas.anticipos.toLocaleString('es-BO')}`} />
        <Card label="Leads · semana" value={leads_nuevos.semana} />
        <Card label="Sin primer contacto" value={leads_nuevos.sin_primer_contacto} />
      </div>

      <section className="panel-panel">
        <h2>Embudo resumido</h2>
        <div className="inner">
          <table className="panel-table">
            <thead>
              <tr><th>Etapa</th><th>Oportunidades</th></tr>
            </thead>
            <tbody>
              {Object.entries(embudo).map(([stage, count]) => (
                <tr key={stage}><td>{stage}</td><td>{count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel-panel">
        <h2>Ranking de ejecutivos</h2>
        <div className="inner">
          <table className="panel-table">
            <thead>
              <tr><th>#</th><th>Ejecutivo</th><th>Abiertas</th><th>Ventas</th><th>Monto vendido</th></tr>
            </thead>
            <tbody>
              {ranking_ejecutivos.map((e, i) => (
                <tr key={e.user_id}>
                  <td>{i + 1}</td>
                  <td>{e.full_name}</td>
                  <td>{e.abiertas}</td>
                  <td>{e.ventas}</td>
                  <td>$us {e.monto_vendido.toLocaleString('es-BO')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Ejecutivos({ rows }: { rows: ExecutiveLoad[] }) {
  return (
    <section className="panel-panel">
      <h2>Desempeño por ejecutivo</h2>
      <div className="inner">
        <table className="panel-table">
          <thead>
            <tr>
              <th>Ejecutivo</th><th>Oportunidades abiertas</th><th>Ventas</th>
              <th>Monto vendido</th><th>Meta</th><th>Última actividad</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((e) => (
              <tr key={e.user_id}>
                <td>{e.full_name}</td>
                <td>{e.abiertas}</td>
                <td>{e.ventas}</td>
                <td>$us {e.monto_vendido.toLocaleString('es-BO')}</td>
                <td>{e.meta ? `$us ${e.meta.toLocaleString('es-BO')}` : '—'}</td>
                <td>
                  {e.ultima_actividad
                    ? new Date(e.ultima_actividad).toLocaleDateString('es-BO')
                    : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Comunicados({ rows }: { rows: AnnouncementOut[] }) {
  return (
    <section className="panel-panel">
      <h2>Comunicados</h2>
      <div className="inner">
        {rows.length === 0 ? (
          <p className="panel-empty">No hay comunicados vigentes.</p>
        ) : (
          <ul className="panel-notif-list">
            {rows.map((c) => (
              <li key={c.id} className={`panel-announcement prioridad-${c.prioridad}`}>
                <div className="body">
                  <strong>{c.titulo}</strong>
                  <span>{c.cuerpo}</span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

function Card({ label, value, sub }: { label: string; value: number | string; sub?: string }) {
  return (
    <div className="panel-card">
      <div className="lbl">{label}</div>
      <div className="val">{value}</div>
      {sub && <div className="sub">{sub}</div>}
    </div>
  );
}
