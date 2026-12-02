/**
 * Inicio del panel según el rol (docs/03 §3.1, §4.1 y §5): administrador,
 * ejecutivo o Presidencia.
 */

import { getUser } from '../../lib/panel/api';
import AdminHome from './AdminHome';
import ExecHome from './ExecHome';
import PresidenciaHome from './PresidenciaHome';

export default function PanelHome() {
  const role = typeof window === 'undefined' ? null : getUser()?.role;
  if (role === 'admin') return <AdminHome />;
  if (role === 'presidencia') return <PresidenciaHome />;
  return <ExecHome />;
}
