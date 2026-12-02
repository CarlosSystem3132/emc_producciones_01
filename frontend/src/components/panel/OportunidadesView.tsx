/**
 * Oportunidades según el rol (docs/03 §3.7 administrador, §4.2 ejecutivo).
 */

import { getUser } from '../../lib/panel/api';
import AdminOportunidades from './AdminOportunidades';
import ExecLeads from './ExecLeads';

export default function OportunidadesView() {
  const role = typeof window === 'undefined' ? null : getUser()?.role;
  if (role === 'admin') return <AdminOportunidades />;
  return <ExecLeads />;
}
