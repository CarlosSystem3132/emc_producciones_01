/**
 * Plano según el rol (docs/03 §3.10 administrador, §4.6 ejecutivo).
 */

import { getUser } from '../../lib/panel/api';
import AdminInventario from './AdminInventario';
import ExecPlan from './ExecPlan';

export default function PlanoView() {
  const role = typeof window === 'undefined' ? null : getUser()?.role;
  if (role === 'admin') return <AdminInventario />;
  return <ExecPlan />;
}
