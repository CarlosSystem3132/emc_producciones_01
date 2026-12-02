/**
 * Inicio del panel del administrador (docs/03 §3.1): ocupación sobre 52,
 * avance de meta, ventas, embudo, leads nuevos, carga por ejecutivo, alertas
 * y gráficos (barras) de ocupación por zona/tipo y leads por rubro/país.
 */

import { useEffect, useState } from 'react';
import { AlertTriangle, BarChart3, Users } from 'lucide-react';
import { admin } from '../../lib/panel/api';
import type { AdminDashboard, ExecutiveLoad } from '../../lib/panel/types';

export default function AdminHome() {
  const [data, setData] = useState<AdminDashboard | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    void admin
      .dashboard()
      .then(setData)
      .catch(() => setError('No pudimos cargar el panel.'));
  }, []);

  if (error) return <p className="panel-error" role="alert">{error}</p>;
  if (!data) return <p className="panel-empty">Cargando el panel…</p>;

  const { ocupacion, ventas, embudo, leads_nuevos, carga_por_ejecutivo, alertas, graficos } = data;

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Inicio</h1>
          <p>Ocupación, ventas y embudo de la Expo El Alto 2027.</p>
        </div>
      </div>

      <div className="panel-cards">
        <Card label="Ocupación" value={`${ocupacion.porcentaje_ocupado}%`}
          sub={`${(ocupacion.por_estado.reservado ?? 0) + (ocupacion.por_estado.vendido ?? 0)} de ${ocupacion.total} stands`} />
        <Card label="Avance de meta" value={`${ocupacion.avance_meta}%`} sub="Reservado + vendido sobre 52" />
        <Card label="Monto vendido" value={`$us ${ventas.monto_vendido.toLocaleString('es-BO')}`}
          sub={`Anticipos: $us ${ventas.anticipos.toLocaleString('es-BO')}`} />
        <Card label="Leads · hoy" value={leads_nuevos.hoy} />
        <Card label="Leads · semana" value={leads_nuevos.semana} />
        <Card label="Sin primer contacto" value={leads_nuevos.sin_primer_contacto}
          alert={leads_nuevos.sin_primer_contacto > 0} />
      </div>

      <div className="panel-cards">
        <Card label="Alertas sin leer" value={alertas.sin_leer} alert={alertas.sin_leer > 0} />
        {Object.entries(ocupacion.por_estado).map(([estado, count]) => (
          <Card key={estado} label={estado.replace('_', ' ')} value={count} />
        ))}
      </div>

      <section className="panel-panel">
        <h2>Embudo de oportunidades</h2>
        <div className="inner">
          {Object.keys(embudo).length === 0 ? (
            <p className="panel-empty">Aún no hay oportunidades.</p>
          ) : (
            <Bars rows={Object.entries(embudo).map(([label, value]) => ({ label, value }))} />
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>
          <Users size={16} aria-hidden="true" /> Carga por ejecutivo
        </h2>
        <div className="inner">
          <table className="panel-table">
            <thead>
              <tr>
                <th>Ejecutivo</th>
                <th>Abiertas</th>
                <th>Ventas</th>
                <th>Monto vendido</th>
                <th>Meta</th>
              </tr>
            </thead>
            <tbody>
              {carga_por_ejecutivo.map((e: ExecutiveLoad) => (
                <tr key={e.user_id}>
                  <td>{e.full_name}</td>
                  <td>{e.abiertas}</td>
                  <td>{e.ventas}</td>
                  <td>$us {e.monto_vendido.toLocaleString('es-BO')}</td>
                  <td>{e.meta ? `$us ${e.meta.toLocaleString('es-BO')}` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel-panel">
        <h2>
          <BarChart3 size={16} aria-hidden="true" /> Gráficos
        </h2>
        <div className="inner panel-charts">
          <div>
            <h3>Ocupación por zona</h3>
            <Bars rows={ocupacion.por_zona.map((z) => ({ label: String(z.zona), value: Number(z.total) }))} />
          </div>
          <div>
            <h3>Ocupación por tipo</h3>
            <Bars rows={ocupacion.por_tipo.map((t) => ({ label: String(t.tipo), value: Number(t.total) }))} />
          </div>
          <div>
            <h3>Leads por rubro</h3>
            <Bars rows={graficos.leads_por_rubro.map((r) => ({ label: r.rubro, value: r.leads }))} />
          </div>
          <div>
            <h3>Leads por país</h3>
            <Bars rows={graficos.leads_por_pais.map((r) => ({ label: r.pais, value: r.leads }))} />
          </div>
        </div>
      </section>

      <section className="panel-panel">
        <h2>
          <AlertTriangle size={16} aria-hidden="true" /> Alertas
        </h2>
        <div className="inner">
          <p>
            {alertas.sin_leer > 0
              ? `Tienes ${alertas.sin_leer} alertas sin leer en Notificaciones.`
              : 'No hay alertas pendientes.'}
          </p>
          <a className="btn btn-outline-dark" href="/panel/notificaciones">
            Ver alertas y comunicados
          </a>
        </div>
      </section>
    </>
  );
}

function Card({ label, value, sub, alert }: {
  label: string;
  value: number | string;
  sub?: string;
  alert?: boolean;
}) {
  return (
    <div className={`panel-card ${alert ? 'alert' : ''}`}>
      <div className="lbl">{label}</div>
      <div className="val">{value}</div>
      {sub && <div className="sub">{sub}</div>}
    </div>
  );
}

function Bars({ rows }: { rows: Array<{ label: string; value: number }> }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  if (rows.length === 0) return <p className="panel-empty">Sin datos.</p>;
  return (
    <ul className="panel-bars">
      {rows.map((r) => (
        <li key={r.label}>
          <span className="lbl">{r.label}</span>
          <span className="bar" style={{ width: `${(r.value / max) * 100}%` }} />
          <span className="val">{r.value}</span>
        </li>
      ))}
    </ul>
  );
}
