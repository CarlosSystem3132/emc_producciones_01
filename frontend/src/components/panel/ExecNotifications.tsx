/**
 * Notificaciones y comunicados del ejecutivo (docs/03 §4.9): «Marcar como
 * leída», «Marcar todas» y lectura de comunicados vigentes y anteriores.
 */

import { useCallback, useEffect, useState } from 'react';
import { Bell, CheckCheck, Mail } from 'lucide-react';
import { exec } from '../../lib/panel/api';
import type { AnnouncementOut, NotificationOut } from '../../lib/panel/types';

const KIND_LABELS: Record<string, string> = {
  lead_asignado: 'Lead asignado',
  stand_bloqueado: 'Stand bloqueado',
  bloqueo_por_expirar: 'Bloqueo por expirar',
  bloqueo_expirado: 'Bloqueo expirado',
  documento_aprobado: 'Documento aprobado',
  documento_rechazado: 'Documento rechazado',
  descuento_decidido: 'Descuento decidido',
  reasignacion: 'Reasignación',
  alerta_seguimiento: 'Alerta de seguimiento',
  lead_sin_asignar: 'Lead sin asignar',
  ejecutivo_bloqueado_con_oportunidades: 'Oportunidades para redistribuir',
};

export default function ExecNotifications() {
  const [notifications, setNotifications] = useState<NotificationOut[]>([]);
  const [announcements, setAnnouncements] = useState<AnnouncementOut[]>([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const [page, comms] = await Promise.all([exec.notifications(), exec.announcements()]);
      setNotifications(page.items);
      setAnnouncements(comms);
    } catch {
      setError('No pudimos cargar tus notificaciones.');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function markRead(id: string) {
    await exec.markNotificationRead(id);
    await load();
  }

  async function markAllRead() {
    await exec.markAllNotificationsRead();
    await load();
  }

  async function markAnnouncement(id: string) {
    await exec.markAnnouncementRead(id);
    await load();
  }

  const unread = notifications.filter((n) => n.read_at === null).length;

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Notificaciones</h1>
          <p>{unread} sin leer · comunicados vigentes y anteriores.</p>
        </div>
        {unread > 0 && (
          <div className="panel-actions">
            <button className="btn btn-outline-dark" onClick={() => void markAllRead()}>
              <CheckCheck size={16} aria-hidden="true" /> Marcar todas
            </button>
          </div>
        )}
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}

      <section className="panel-panel">
        <h2>
          <Bell size={16} aria-hidden="true" /> Notificaciones ({notifications.length})
        </h2>
        <div className="inner">
          {notifications.length === 0 ? (
            <p className="panel-empty">No tienes notificaciones.</p>
          ) : (
            <ul className="panel-notif-list">
              {notifications.map((n) => (
                <li key={n.id} className={n.read_at === null ? 'sin-leer' : ''}>
                  <div className="body">
                    <strong>{KIND_LABELS[n.kind] ?? n.kind}</strong>
                    <span>{new Date(n.created_at).toLocaleString('es-BO')}</span>
                    <pre>{JSON.stringify(n.payload)}</pre>
                  </div>
                  {n.read_at === null && (
                    <button className="btn btn-outline-dark btn-sm"
                      onClick={() => void markRead(n.id)}>
                      Marcar como leída
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>
          <Mail size={16} aria-hidden="true" /> Comunicados ({announcements.length})
        </h2>
        <div className="inner">
          {announcements.length === 0 ? (
            <p className="panel-empty">No hay comunicados.</p>
          ) : (
            <ul className="panel-notif-list">
              {announcements.map((c) => (
                <li key={c.id} className={`panel-announcement prioridad-${c.prioridad}`}>
                  <div className="body">
                    <strong>{c.titulo}</strong>
                    <span>{c.cuerpo}</span>
                    <span>
                      Vigencia: {c.vigencia.desde ? new Date(c.vigencia.desde).toLocaleDateString('es-BO') : '—'}
                      {' · '}
                      {c.vigencia.hasta ? new Date(c.vigencia.hasta).toLocaleDateString('es-BO') : 'sin vencimiento'}
                    </span>
                  </div>
                  {!c.leido && (
                    <button className="btn btn-outline-dark btn-sm"
                      onClick={() => void markAnnouncement(c.id)}>
                      Marcar como leído
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </>
  );
}
