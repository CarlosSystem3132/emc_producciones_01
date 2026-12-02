/**
 * Ayuda flotante del sitio público (docs/03 §1.4 y §1.5).
 *
 * Carga los rubros una vez y monta el botón de WhatsApp (AF-03) y el chat
 * (AF-09). Se incluye en todas las páginas públicas.
 */

import { useEffect, useState } from 'react';
import { api } from '../../lib/api';
import type { PublicRubro } from '../../lib/types';
import ChatWidget from './ChatWidget';
import WhatsAppFloat from './WhatsAppFloat';

export default function FloatingHelp() {
  const [rubros, setRubros] = useState<PublicRubro[]>([]);

  useEffect(() => {
    let cancelled = false;
    void api
      .get<PublicRubro[]>('/v1/public/rubros')
      .then((rows) => {
        if (!cancelled) setRubros(rows);
      })
      .catch(() => {
        // Sin catálogo los formularios siguen abiertos; el usuario verá el error al enviar.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <WhatsAppFloat rubros={rubros} />
      <ChatWidget rubros={rubros} />
    </>
  );
}
