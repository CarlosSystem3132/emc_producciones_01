/**
 * Confirmación de la solicitud (docs/03 §1.3, AF-01 paso 10).
 *
 * Muestra el código de solicitud, la cuenta regresiva del bloqueo, los datos
 * del ejecutivo asignado y los enlaces de la constancia y de WhatsApp. El aviso
 * legal es literal de `docs/03` §1.3.
 */

import { useEffect, useState } from 'react';
import { Download, MessageCircle, RefreshCw } from 'lucide-react';
import type { RequestOut } from '../../lib/types';

interface Props {
  result: RequestOut;
  /** Vuelve al plano para elegir otros stands. */
  onBackToPlan: () => void;
}

/** `mm:ss` del tiempo restante del bloqueo. */
function formatRemaining(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export default function ConfirmationPanel({ result, onBackToPlan }: Props) {
  const [remaining, setRemaining] = useState(() =>
    Math.max(0, new Date(result.expira_en).getTime() - Date.now()),
  );
  const [expired, setExpired] = useState(false);

  useEffect(() => {
    const target = new Date(result.expira_en).getTime();
    const tick = () => {
      const diff = Math.max(0, target - Date.now());
      setRemaining(diff);
      setExpired(diff === 0);
    };
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [result.expira_en]);

  return (
    <div className="confirm-card" role="status" aria-live="polite">
      <span className="section-tag">Solicitud registrada</span>
      <h2>Tu solicitud está en proceso</h2>

      <div className="confirm-code-block">
        <span className="k">Código de solicitud</span>
        <strong className="confirm-code">{result.codigo}</strong>
      </div>

      <div className="confirm-timer" aria-label="Tiempo restante del bloqueo">
        <span className="k">Bloqueo temporal de tus stands</span>
        {expired ? (
          <span className="confirm-timer-value expired">Plazo vencido</span>
        ) : (
          <span className="confirm-timer-value">{formatRemaining(remaining)}</span>
        )}
        <span className="confirm-timer-hint">
          {expired
            ? 'El plazo terminó. Un ejecutivo se pondrá en contacto para continuar.'
            : `Tus stands quedan retenidos ${result.minutos} minutos mientras validamos tu solicitud.`}
        </span>
      </div>

      {result.ejecutivo && (
        <div className="confirm-exec">
          <span className="k">Tu ejecutivo asignado</span>
          <strong>{result.ejecutivo.nombre}</strong>
          {result.ejecutivo.cargo && <span className="confirm-exec-role">{result.ejecutivo.cargo}</span>}
          <div className="confirm-exec-contacts">
            {result.ejecutivo.whatsapp && <span>WhatsApp: {result.ejecutivo.whatsapp}</span>}
            {result.ejecutivo.correo && <span>Correo: {result.ejecutivo.correo}</span>}
          </div>
        </div>
      )}

      <div className="confirm-actions">
        <a
          className="btn btn-primary"
          href={result.enlace_constancia}
          target="_blank"
          rel="noopener noreferrer"
        >
          <Download size={16} aria-hidden="true" /> Descargar constancia (PDF)
        </a>

        {result.enlace_whatsapp && (
          <a
            className="btn btn-outline-dark"
            href={result.enlace_whatsapp}
            target="_blank"
            rel="noopener noreferrer"
          >
            <MessageCircle size={16} aria-hidden="true" /> Escribir a mi ejecutivo por WhatsApp
          </a>
        )}

        <button type="button" className="btn btn-ghost" onClick={onBackToPlan}>
          <RefreshCw size={16} aria-hidden="true" /> Volver al plano
        </button>
      </div>

      <p className="confirm-notice">{result.aviso}</p>
    </div>
  );
}
