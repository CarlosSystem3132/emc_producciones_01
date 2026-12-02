/**
 * Botón flotante de WhatsApp (docs/03 §1.4, AF-03).
 *
 * Reutiliza el botón y el tooltip que ya existían en `index.astro`, pero en
 * lugar de saltar directo a `wa.me` abre el formulario corto: la API registra
 * el lead, asigna un ejecutivo y devuelve el enlace `wa.me` con el mensaje
 * prellenado y el código de referencia.
 */

import { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import type { PublicRubro } from '../../lib/types';
import ShortLeadForm from './ShortLeadForm';

interface Props {
  rubros: PublicRubro[];
}

export default function WhatsAppFloat({ rubros }: Props) {
  const [open, setOpen] = useState(false);
  const closeRef = useRef<HTMLButtonElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  // Escape + bloqueo de scroll + devolución del foco al disparador.
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    closeRef.current?.focus();
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = previousOverflow;
      triggerRef.current?.focus();
    };
  }, [open]);

  return (
    <>
      <div className="whatsapp-float-container">
        <button
          type="button"
          ref={triggerRef}
          className="whatsapp-float"
          aria-expanded={open}
          aria-label="Contactar por WhatsApp"
          onClick={() => setOpen(true)}
        >
          <div className="whatsapp-float-pulse" />
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12.04 2c-5.46 0-9.91 4.45-9.91 9.91 0 1.75.46 3.45 1.32 4.95L2.05 22l5.25-1.38c1.45.79 3.08 1.21 4.74 1.21 5.46 0 9.91-4.45 9.91-9.91 0-2.65-1.03-5.14-2.9-7.01A9.816 9.816 0 0 0 12.04 2zM17.5 14.33c-.24.68-1.2 1.26-1.68 1.34-.46.07-.99.1-3.08-.75-2.45-1-4.04-3.5-4.16-3.66-.12-.17-1-1.34-1-2.55s.63-1.81.86-2.05c.23-.24.5-.3.67-.3.17 0 .34.01.49.01.16 0 .37-.06.57.43.21.5.71 1.73.77 1.86.06.12.1.27.02.43-.08.17-.12.27-.24.41-.12.14-.26.31-.37.42-.12.12-.25.25-.11.49.14.24.63 1.04 1.35 1.68.93.83 1.71 1.09 1.95 1.21.24.12.38.1.52-.06.14-.17.6-1.01.76-1.35.16-.35.32-.29.54-.21.22.08 1.4.66 1.64.78.24.12.4.18.46.28.06.1.06.6-.18 1.28z" />
          </svg>
        </button>
        <div className="whatsapp-tooltip">
          <span className="whatsapp-tooltip-dot" />¿Consultas? Escríbenos
        </div>
      </div>

      {open && (
        <div
          className="wa-float-modal open"
          role="dialog"
          aria-modal="true"
          aria-label="Consulta por WhatsApp"
        >
          <div className="wa-float-overlay" onClick={() => setOpen(false)} aria-hidden="true" />
          <div className="wa-float-panel">
            <button
              type="button"
              ref={closeRef}
              className="wa-float-close"
              aria-label="Cerrar"
              onClick={() => setOpen(false)}
            >
              <X size={20} />
            </button>
            <ShortLeadForm rubros={rubros} mode="whatsapp" onCancel={() => setOpen(false)} />
          </div>
        </div>
      )}
    </>
  );
}
