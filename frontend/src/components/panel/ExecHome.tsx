/**
 * Inicio del panel del ejecutivo (docs/03 §4.1).
 *
 * Tarjetas, «Hoy» (próximas acciones y vencidas), alertas, comunicados vigentes
 * y accesos rápidos. Todo sale de `GET /v1/exec/home`.
 */

import { useEffect, useState } from 'react';
import { AlertTriangle, Building2, CalendarClock, FileText, Map, Users } from 'lucide-react';
import { exec } from '../../lib/panel/api';
import type { ExecHome } from '../../lib/panel/types';

const QUICK_LINKS = [
  { href: '/panel/cartera', label: 'Nueva empresa', icon: Building2 },
  { href: '/panel/cartera#importar', label: 'Importar cartera', icon: Users },
  { href: '/panel/plano', label: 'Ver plano', icon: Map },
  { href: '/panel/oportunidades', label: 'Mis oportunidades', icon: FileText },
];

export default function ExecHome() {
  const [data, setData] = useState<ExecHome | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    void exec
      .home()
      .then(setData)
      .catch(() => setError('No pudimos cargar tu inicio. Intenta de nuevo.'));
  }, []);

  if (error) return <p className="panel-error" role="alert">{error}</p>;
  if (!data) return <p className="panel-empty">Cargando tu inicio…</p>;

  const { tarjetas, hoy, alertas } = data;

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Inicio</h1>
          <p>Resumen de tu cartera y de lo que toca hoy.</p>
        </div>
      </div>

      <div className="panel-cards">
        <Card label="Oportunidades activas" value={tarjetas.oportunidades_activas} />
        <Card label="Nuevas sin contactar" value={tarjetas.nuevas_sin_contactar} />
        <Card label="Propuestas enviadas" value={tarjetas.propuestas_enviadas} />
        <Card label="Reservas" value={tarjetas.reservadas} />
        <Card label="Ventas" value={tarjetas.vendidas} />
        <Card
          label="Monto vendido"
          value={`$us ${tarjetas.monto_vendido.toLocaleString('es-BO')}`}
        />
      </div>

      <div className="panel-cards">
        <Card
          label="Alertas · sin actividad"
          value={alertas.oportunidades_sin_actividad}
          alert={alertas.oportunidades_sin_actividad > 0}
        />
        <Card
          label="Alertas · bloqueos por expirar"
          value={alertas.bloqueos_por_expirar}
          alert={alertas.bloqueos_por_expirar > 0}
        />
        <Card
          label="Notificaciones sin leer"
          value={alertas.notificaciones_sin_leer}
          alert={alertas.notificaciones_sin_leer > 0}
        />
      </div>

      <section className="panel-panel">
        <h2>
          <CalendarClock size={16} aria-hidden="true" /> Hoy
        </h2>
        <div className="inner">
          <p>
            <strong>{hoy.vencidas}</strong> acciones vencidas ·{' '}
            <strong>{hoy.proximas.length}</strong> próximas acciones programadas
          </p>
          {hoy.proximas.length === 0 && (
            <p className="panel-empty">No hay acciones programadas para hoy.</p>
          )}
        </div>
      </section>

      {data.comunicados.length > 0 && (
        <section className="panel-panel">
          <h2>Comunicados vigentes</h2>
          <div className="inner">
            {data.comunicados.map((c) => (
              <div key={c.id} className={`panel-announcement prioridad-${c.prioridad}`}>
                <div className="body">
                  <strong>{c.titulo}</strong>
                  <span>{c.cuerpo}</span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="panel-panel">
        <h2>
          <AlertTriangle size={16} aria-hidden="true" /> Accesos rápidos
        </h2>
        <div className="inner">
          <div className="panel-actions">
            {QUICK_LINKS.map((link) => (
              <a key={link.href} className="btn btn-outline-dark" href={link.href}>
                <link.icon size={16} aria-hidden="true" /> {link.label}
              </a>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}

function Card({
  label,
  value,
  sub,
  alert,
}: {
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
