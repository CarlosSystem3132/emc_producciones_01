/**
 * Contenedor de la ficha: lee `?id=` de la URL (la página es estática y el id
 * solo existe en el navegador) y monta `LeadDetail`.
 */

import { useEffect, useState } from 'react';
import LeadDetail from './LeadDetail';

export default function LeadDetailPage() {
  const [leadId, setLeadId] = useState('');

  useEffect(() => {
    setLeadId(new URLSearchParams(window.location.search).get('id') ?? '');
  }, []);

  if (!leadId) {
    return (
      <p className="panel-error" role="alert">
        Falta el identificador de la oportunidad.{' '}
        <a href="/panel/oportunidades">Volver a mis oportunidades</a>
      </p>
    );
  }
  return <LeadDetail leadId={leadId} />;
}
