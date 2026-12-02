/**
 * Piezas compartidas del panel de Presidencia (docs/03 §5, solo lectura).
 *
 * Una sola carga de datos y bloques presentacionales reutilizados por las
 * pantallas de Ocupación, Ventas, Embudo, Ejecutivos y Comunicados.
 */

import { useEffect, useState } from 'react';
import { presidencia } from '../../lib/panel/api';
import type {
  AnnouncementOut,
  ExecutiveLoad,
  PresidenciaDashboard,
} from '../../lib/panel/types';

/** Carga el dashboard de Presidencia (una petición por pantalla). */
export function usePresidenciaDashboard(): {
  data: PresidenciaDashboard | null;
  error: string;
} {
  const [data, setData] = useState<PresidenciaDashboard | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    void presidencia
      .dashboard()
      .then(setData)
      .catch(() => setError('No pudimos cargar la información de Presidencia.'));
  }, []);

  return { data, error };
}

/** Carga el desempeño de ejecutivos. */
export function usePresidenciaExecutives(): { rows: ExecutiveLoad[]; error: string } {
  const [rows, setRows] = useState<ExecutiveLoad[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    void presidencia
      .executives()
      .then(setRows)
      .catch(() => setError('No pudimos cargar el desempeño de los ejecutivos.'));
  }, []);

  return { rows, error };
}

/** Carga los comunicados vigentes. */
export function usePresidenciaAnnouncements(): { rows: AnnouncementOut[]; error: string } {
  const [rows, setRows] = useState<AnnouncementOut[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    void presidencia
      .announcements()
      .then(setRows)
      .catch(() => setError('No pudimos cargar los comunicados.'));
  }, []);

  return { rows, error };
}

export function Card({ label, value, sub }: {
  label: string;
  value: number | string;
  sub?: string;
}) {
  return (
    <div className="panel-card">
      <div className="lbl">{label}</div>
      <div className="val">{value}</div>
      {sub && <div className="sub">{sub}</div>}
    </div>
  );
}

/** Barras simples para embudos y desgloses. */
export function Bars({ rows }: { rows: Array<{ label: string; value: number }> }) {
  if (rows.length === 0) return <p className="panel-empty">Sin datos.</p>;
  const max = Math.max(1, ...rows.map((r) => r.value));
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

/** Tabla de ocupación por estado, zona y tipo (§5 «Ocupación»). */
export function OccupancyTables({ ocupacion }: { ocupacion: PresidenciaDashboard['ocupacion'] }) {
  return (
    <>
      <section className="panel-panel">
        <h2>Por estado</h2>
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

      <section className="panel-panel">
        <h2>Por zona</h2>
        <div className="inner">
          <table className="panel-table">
            <thead>
              <tr>
                <th>Zona</th>
                <th>Total</th>
                <th>Disponibles</th>
                <th>Reservados</th>
                <th>Vendidos</th>
              </tr>
            </thead>
            <tbody>
              {ocupacion.por_zona.map((z) => (
                <tr key={String(z.zona)}>
                  <td>{String(z.zona)}</td>
                  <td>{Number(z.total)}</td>
                  <td>{Number(z.disponible ?? 0)}</td>
                  <td>{Number(z.reservado ?? 0)}</td>
                  <td>{Number(z.vendido ?? 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel-panel">
        <h2>Por tipo</h2>
        <div className="inner">
          <table className="panel-table">
            <thead>
              <tr>
                <th>Tipo</th>
                <th>Total</th>
                <th>Disponibles</th>
                <th>Reservados</th>
                <th>Vendidos</th>
              </tr>
            </thead>
            <tbody>
              {ocupacion.por_tipo.map((t) => (
                <tr key={String(t.tipo)}>
                  <td>{String(t.tipo)}</td>
                  <td>{Number(t.total)}</td>
                  <td>{Number(t.disponible ?? 0)}</td>
                  <td>{Number(t.reservado ?? 0)}</td>
                  <td>{Number(t.vendido ?? 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

/** Desempeño por ejecutivo (§5 «Ejecutivos»). */
export function ExecutiveTable({ rows, ranking }: { rows: ExecutiveLoad[]; ranking?: boolean }) {
  const ordered = ranking
    ? [...rows].sort((a, b) => b.monto_vendido - a.monto_vendido || b.ventas - a.ventas)
    : rows;
  return (
    <section className="panel-panel">
      <h2>{ranking ? 'Ranking de ejecutivos' : 'Desempeño por ejecutivo'}</h2>
      <div className="inner">
        <table className="panel-table">
          <thead>
            <tr>
              {ranking && <th>#</th>}
              <th>Ejecutivo</th>
              <th>Oportunidades abiertas</th>
              <th>Ventas</th>
              <th>Monto vendido</th>
              <th>Meta</th>
              <th>Última actividad</th>
            </tr>
          </thead>
          <tbody>
            {ordered.map((e, i) => (
              <tr key={e.user_id}>
                {ranking && <td>{i + 1}</td>}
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

/** Lista de comunicados (§5 «Comunicados», solo lectura). */
export function AnnouncementList({ rows }: { rows: AnnouncementOut[] }) {
  if (rows.length === 0) return <p className="panel-empty">No hay comunicados vigentes.</p>;
  return (
    <ul className="panel-notif-list">
      {rows.map((c) => (
        <li key={c.id} className={`panel-announcement prioridad-${c.prioridad}`}>
          <div className="body">
            <strong>{c.titulo}</strong>
            <span>{c.cuerpo}</span>
            <span>
              Vigencia: {c.vigencia.desde ? new Date(c.vigencia.desde).toLocaleDateString('es-BO') : '—'}
              {' · '}
              {c.vigencia.hasta
                ? new Date(c.vigencia.hasta).toLocaleDateString('es-BO')
                : 'sin vencimiento'}
            </span>
          </div>
        </li>
      ))}
    </ul>
  );
}
