/**
 * Estructura común de los paneles (docs/03 §0.2).
 *
 * Barra superior (logo, sección, búsqueda global, campana, menú de usuario),
 * menú lateral por rol, banner de comunicados vigentes y aviso de cambio
 * obligatorio de contraseña en el primer ingreso.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { Bell, LogOut, Menu, Search, X } from 'lucide-react';
import {
  api,
  changePassword,
  clearSession,
  exec,
  getToken,
  getUser,
  logout,
} from '../../lib/panel/api';
import type { AnnouncementOut, NotificationOut, Role, SessionUser } from '../../lib/panel/types';

interface Props {
  /** Título de la sección, para la barra superior. */
  section: string;
  /** Identificador de la ruta activa en el menú lateral. */
  active: string;
  children: React.ReactNode;
}

interface NavItem {
  id: string;
  href: string;
  label: string;
}

/** Menú por rol (docs/03 §3 administrador, §4 ejecutivo, §5 Presidencia). */
const NAV: Record<Role, NavItem[]> = {
  admin: [
    { id: 'inicio', href: '/panel', label: 'Inicio' },
    { id: 'empresas', href: '/panel/empresas', label: 'Empresas' },
    { id: 'importar', href: '/panel/importar', label: 'Importar' },
    { id: 'duplicados', href: '/panel/duplicados', label: 'Duplicados' },
    { id: 'oportunidades', href: '/panel/oportunidades', label: 'Oportunidades' },
    { id: 'ejecutivos', href: '/panel/ejecutivos', label: 'Ejecutivos' },
    { id: 'asignacion', href: '/panel/asignacion', label: 'Asignación' },
    { id: 'plano', href: '/panel/plano', label: 'Plano e inventario' },
    { id: 'paquetes', href: '/panel/paquetes', label: 'Paquetes' },
    { id: 'reservas', href: '/panel/reservas', label: 'Reservas y ventas' },
    { id: 'faq', href: '/panel/faq', label: 'Chat y FAQ' },
    { id: 'comunicados', href: '/panel/comunicados', label: 'Comunicados' },
    { id: 'configuracion', href: '/panel/configuracion', label: 'Configuración' },
    { id: 'auditoria', href: '/panel/auditoria', label: 'Auditoría' },
  ],
  ejecutivo: [
    { id: 'inicio', href: '/panel', label: 'Inicio' },
    { id: 'oportunidades', href: '/panel/oportunidades', label: 'Mis oportunidades' },
    { id: 'cartera', href: '/panel/cartera', label: 'Mi cartera' },
    { id: 'plano', href: '/panel/plano', label: 'Plano y reservas' },
    { id: 'notificaciones', href: '/panel/notificaciones', label: 'Notificaciones' },
    { id: 'reportes', href: '/panel/reportes', label: 'Mis reportes' },
    { id: 'perfil', href: '/panel/perfil', label: 'Mi perfil' },
  ],
  presidencia: [
    { id: 'inicio', href: '/panel', label: 'Inicio' },
    { id: 'ocupacion', href: '/panel/presidencia/ocupacion', label: 'Ocupación' },
    { id: 'ventas', href: '/panel/presidencia/ventas', label: 'Ventas' },
    { id: 'embudo', href: '/panel/presidencia/embudo', label: 'Embudo' },
    { id: 'ejecutivos', href: '/panel/presidencia/ejecutivos', label: 'Ejecutivos' },
    { id: 'comunicados', href: '/panel/presidencia/comunicados', label: 'Comunicados' },
  ],
};

const KIND_LABEL: Record<string, string> = {
  lead_asignado: 'Nueva oportunidad asignada',
  comunicado: 'Comunicado',
  stand_bloqueado: 'Stand bloqueado',
  bloqueo_expirado: 'Bloqueo expirado',
  bloqueo_por_expirar: 'Stand por expirar',
  documento_generado: 'Documento generado',
};

function initials(name: string): string {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p.charAt(0).toUpperCase())
    .join('');
}

function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.max(0, Math.floor(diff / 60000));
  if (mins < 1) return 'hace un momento';
  if (mins < 60) return `hace ${mins} min`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `hace ${hours} h`;
  return `hace ${Math.floor(hours / 24)} d`;
}

export default function PanelShell({ section, active, children }: Props) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [unread, setUnread] = useState(0);
  const [notifications, setNotifications] = useState<NotificationOut[]>([]);
  const [announcements, setAnnouncements] = useState<AnnouncementOut[]>([]);
  const [notifOpen, setNotifOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [search, setSearch] = useState('');
  const [showPasswordForm, setShowPasswordForm] = useState(false);
  const popRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Guardia de sesión: sin token no hay panel (docs/03 §2).
    if (typeof window !== 'undefined' && !getToken()) {
      window.location.href = '/panel/login';
      return;
    }
    setUser(getUser());
  }, []);

  const loadNotifications = useCallback(async () => {
    try {
      const page = await exec.notifications();
      setNotifications(page.items);
      setUnread(page.items.filter((n) => n.read_at === null).length);
    } catch {
      // Sin conexión el panel sigue usable; la campana queda en 0.
    }
  }, []);

  useEffect(() => {
    void loadNotifications();
    void exec
      .announcements()
      .then((rows) => setAnnouncements(rows.filter((a) => !a.leido)))
      .catch(() => undefined);
  }, [loadNotifications]);

  // Cierra el desplegable de notificaciones al hacer clic fuera.
  useEffect(() => {
    if (!notifOpen) return;
    const onClick = (e: MouseEvent) => {
      if (popRef.current && !popRef.current.contains(e.target as Node)) setNotifOpen(false);
    };
    window.addEventListener('mousedown', onClick);
    return () => window.removeEventListener('mousedown', onClick);
  }, [notifOpen]);

  const nav = NAV[user?.role ?? 'ejecutivo'];

  return (
    <div className="panel-shell">
      <header className="panel-topbar">
        <div className="panel-brand">
          <img src="/assets/expoinco-logo.jpg" alt="EXPOINCO 2027" />
          <strong>EXPOINCO</strong>
        </div>
        <span className="panel-section-title">{section}</span>

        <div className="panel-search">
          <label htmlFor="panel-global-search" className="sr-only">
            Búsqueda global
          </label>
          <input
            id="panel-global-search"
            type="search"
            placeholder="Buscar empresa, contacto o código de lead…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && search.trim()) {
                window.location.href = `/panel/oportunidades?q=${encodeURIComponent(search.trim())}`;
              }
            }}
          />
        </div>

        <button
          type="button"
          className="panel-bell"
          aria-label={`Notificaciones${unread ? `, ${unread} sin leer` : ''}`}
          aria-expanded={notifOpen}
          onClick={() => setNotifOpen((v) => !v)}
        >
          <Bell size={20} />
          {unread > 0 && <span className="badge">{unread > 99 ? '99+' : unread}</span>}
        </button>

        <div className="panel-usermenu">
          <span className="panel-avatar">{user ? initials(user.full_name) : '··'}</span>
          <span className="who">
            <strong>{user?.full_name ?? ''}</strong>
            <span>{user?.role ?? ''}</span>
          </span>
          <button
            type="button"
            className="panel-bell"
            aria-label="Cerrar sesión"
            onClick={async () => {
              await logout();
              clearSession();
              window.location.href = '/panel/login';
            }}
          >
            <LogOut size={18} />
          </button>
          <button
            type="button"
            className="panel-bell panel-menu-toggle"
            aria-label="Menú"
            onClick={() => setMenuOpen((v) => !v)}
          >
            {menuOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>

        {notifOpen && (
          <div className="panel-notif-pop" ref={popRef}>
            <header>
              <strong>Notificaciones</strong>
              <button
                type="button"
                className="linklike"
                onClick={async () => {
                  await exec.markAllNotificationsRead();
                  await loadNotifications();
                }}
              >
                Marcar todas como leídas
              </button>
            </header>
            {notifications.length === 0 && <p className="panel-empty">Sin notificaciones.</p>}
            {notifications.slice(0, 12).map((n) => (
              <div
                key={n.id}
                className={`item ${n.read_at === null ? 'unread' : ''}`}
                role="button"
                tabIndex={0}
                onClick={async () => {
                  await exec.markNotificationRead(n.id);
                  await loadNotifications();
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') void exec.markNotificationRead(n.id).then(loadNotifications);
                }}
              >
                <strong>{KIND_LABEL[n.kind] ?? n.kind}</strong>
                <div className="when">{timeAgo(n.created_at)}</div>
              </div>
            ))}
          </div>
        )}
      </header>

      <div className="panel-layout">
        <nav className={`panel-sidebar ${menuOpen ? 'open' : ''}`} aria-label="Módulos">
          <ul className="panel-nav">
            {nav.map((item) => (
              <li key={item.id}>
                <a href={item.href} className={item.id === active ? 'active' : ''}>
                  {item.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <main className="panel-main">
          {user?.must_change_password && (
            <MustChangePassword
              open={showPasswordForm}
              onToggle={() => setShowPasswordForm((v) => !v)}
            />
          )}

          {announcements.length > 0 && (
            <div className="panel-announcements">
              {announcements.map((a) => (
                <div
                  key={a.id}
                  className={`panel-announcement prioridad-${a.prioridad}`}
                  role="status"
                >
                  <div className="body">
                    <strong>{a.titulo}</strong>
                    <span>{a.cuerpo}</span>
                  </div>
                  <button
                    type="button"
                    className="linklike"
                    onClick={async () => {
                      await exec.markAnnouncementRead(a.id);
                      setAnnouncements((prev) => prev.filter((x) => x.id !== a.id));
                    }}
                  >
                    Marcar como leído
                  </button>
                </div>
              ))}
            </div>
          )}

          {children}
        </main>
      </div>
    </div>
  );
}

/** Aviso de cambio obligatorio de contraseña (docs/03 §2). */
function MustChangePassword({
  open,
  onToggle,
}: {
  open: boolean;
  onToggle: () => void;
}) {
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (next.length < 10) {
      setError('La nueva contraseña debe tener al menos 10 caracteres.');
      return;
    }
    if (next !== confirm) {
      setError('La confirmación no coincide.');
      return;
    }
    try {
      await changePassword(current, next);
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos cambiar la contraseña.');
    }
  };

  return (
    <div className={done ? 'panel-ok' : 'panel-announcement prioridad-alta'} role="status">
      <div className="body">
        <strong>Debes cambiar tu contraseña antes de continuar</strong>
        <span>Es tu primer ingreso: define una contraseña propia.</span>
        {open && !done && (
          <form className="panel-form" onSubmit={submit} style={{ marginTop: 12 }}>
            <div className="panel-field">
              <label htmlFor="cur-pw">Contraseña actual</label>
              <input
                id="cur-pw"
                type="password"
                value={current}
                onChange={(e) => setCurrent(e.target.value)}
                autoComplete="current-password"
              />
            </div>
            <div className="panel-field">
              <label htmlFor="new-pw">Nueva contraseña</label>
              <input
                id="new-pw"
                type="password"
                value={next}
                onChange={(e) => setNext(e.target.value)}
                autoComplete="new-password"
              />
            </div>
            <div className="panel-field">
              <label htmlFor="conf-pw">Confirmar contraseña</label>
              <input
                id="conf-pw"
                type="password"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                autoComplete="new-password"
              />
            </div>
            {error && <p className="panel-error">{error}</p>}
            <button type="submit" className="btn btn-primary">
              Guardar contraseña
            </button>
          </form>
        )}
        {done && <p>Tu contraseña quedó actualizada.</p>}
      </div>
      {!done && (
        <button type="button" className="linklike" onClick={onToggle}>
          {open ? 'Ocultar' : 'Cambiar contraseña'}
        </button>
      )}
    </div>
  );
}

/** Reexport para las pantallas que necesitan el cliente de la API. */
export { api };
