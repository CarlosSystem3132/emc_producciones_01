/**
 * Cloudflare Turnstile en los formularios públicos (docs/04 §8).
 *
 * Sin `PUBLIC_TURNSTILE_SITEKEY` (desarrollo) el control no se renderiza y se
 * envía un token vacío; el backend omite la verificación cuando no tiene
 * `TURNSTILE_SECRET`. En producción ambos valores son obligatorios (docs/08).
 */

import { useEffect, useRef, useState } from 'react';

declare global {
  interface Window {
    turnstile?: {
      render: (
        container: HTMLElement,
        options: {
          sitekey: string;
          callback: (token: string) => void;
          'error-callback'?: () => void;
          'expired-callback'?: () => void;
          theme?: 'light' | 'dark' | 'auto';
          size?: 'normal' | 'compact' | 'invisible';
        },
      ) => string;
      remove: (widgetId: string) => void;
      reset: (widgetId: string) => void;
    };
  }
}

export const TURNSTILE_SITEKEY = import.meta.env.PUBLIC_TURNSTILE_SITEKEY ?? '';
export const turnstileEnabled = Boolean(TURNSTILE_SITEKEY);

const SCRIPT_URL = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';

function loadScript(): Promise<void> {
  if (typeof document === 'undefined') return Promise.resolve();
  if (window.turnstile) return Promise.resolve();
  const existing = document.querySelector<HTMLScriptElement>(`script[src="${SCRIPT_URL}"]`);
  if (existing) {
    return new Promise((resolve) => existing.addEventListener('load', () => resolve()));
  }
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = SCRIPT_URL;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error('No se pudo cargar Turnstile.'));
    document.head.appendChild(script);
  });
}

interface Props {
  /** Recibe el token, o `''` si Turnstile no está configurado. */
  onToken: (token: string) => void;
  theme?: 'light' | 'dark' | 'auto';
}

/**
 * Control de Turnstile. Sin `PUBLIC_TURNSTILE_SITEKEY` no renderiza nada y
 * avisa inmediatamente con token vacío para que el formulario siga siendo
 * utilizable en desarrollo.
 */
export default function TurnstileWidget({ onToken, theme = 'auto' }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!turnstileEnabled) {
      onToken('');
      return;
    }
    let widgetId = '';
    let cancelled = false;

    loadScript()
      .then(() => {
        if (cancelled || !containerRef.current || !window.turnstile) return;
        widgetId = window.turnstile.render(containerRef.current, {
          sitekey: TURNSTILE_SITEKEY,
          theme,
          callback: (token: string) => onToken(token),
          'error-callback': () => setFailed(true),
          'expired-callback': () => onToken(''),
        });
      })
      .catch(() => setFailed(true));

    return () => {
      cancelled = true;
      if (widgetId && window.turnstile) window.turnstile.remove(widgetId);
    };
  }, [onToken, theme]);

  if (!turnstileEnabled) return null;

  return (
    <div className="turnstile-field">
      <div ref={containerRef} />
      {failed && (
        <p className="field-error">
          No pudimos cargar la verificación de seguridad. Recarga la página e inténtalo de nuevo.
        </p>
      )}
    </div>
  );
}
