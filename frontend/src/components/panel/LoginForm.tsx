/**
 * Acceso al panel (docs/03 §2).
 *
 * Tres estados en una sola vista: inicio de sesión, «olvidé mi contraseña» y
 * restablecimiento con el enlace firmado. Tras 5 intentos fallidos la API
 * bloquea 15 minutos y lo expresa en el error.
 */

import { useCallback, useEffect, useState } from 'react';
import { Eye, EyeOff, Lock, LogIn, Mail } from 'lucide-react';
import { ApiError, api, login } from '../../lib/panel/api';

type Mode = 'login' | 'forgot' | 'reset';

interface Props {
  /** Modo inicial: `reset` cuando la URL trae `?token=…`. */
  initialMode?: Mode;
  /** Token de restablecimiento recibido por correo. */
  resetToken?: string;
}

export default function LoginForm({ initialMode = 'login', resetToken = '' }: Props) {
  const [mode, setMode] = useState<Mode>(initialMode);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [sending, setSending] = useState(false);
  // El token llega en la URL del enlace del correo (`?token=…`).
  const [token, setToken] = useState(resetToken);

  useEffect(() => {
    if (!token && typeof window !== 'undefined') {
      setToken(new URLSearchParams(window.location.search).get('token') ?? '');
    }
  }, [token]);

  const submitLogin = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setError('');
      setSending(true);
      try {
        const session = await login(email.trim(), password);
        const next = session.user.must_change_password ? '/panel' : '/panel';
        window.location.href = next;
      } catch (err) {
        setError(
          err instanceof ApiError
            ? err.userMessage || err.message
            : 'No pudimos iniciar sesión. Revisa tu conexión.',
        );
      } finally {
        setSending(false);
      }
    },
    [email, password],
  );

  const submitForgot = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setError('');
      setSending(true);
      try {
        const response = await api.post<{ message: string }>('/v1/auth/password/forgot', {
          email: email.trim(),
        });
        setNotice(response.message);
      } catch (err) {
        setError(
          err instanceof ApiError ? err.message : 'No pudimos procesar la solicitud.',
        );
      } finally {
        setSending(false);
      }
    },
    [email],
  );

  const submitReset = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setError('');
      if (newPassword.length < 10) {
        setError('La nueva contraseña debe tener al menos 10 caracteres.');
        return;
      }
      if (newPassword !== confirm) {
        setError('La confirmación no coincide.');
        return;
      }
      setSending(true);
      try {
        await api.post('/v1/auth/password/reset', { token, new_password: newPassword });
        setNotice('Contraseña restablecida. Ya puedes iniciar sesión.');
        setMode('login');
      } catch (err) {
        setError(
          err instanceof ApiError ? err.message : 'No pudimos restablecer la contraseña.',
        );
      } finally {
        setSending(false);
      }
    },
    [newPassword, confirm, token],
  );

  return (
    <div className="panel-login-wrap">
      <form
        className="panel-login"
        onSubmit={mode === 'login' ? submitLogin : mode === 'forgot' ? submitForgot : submitReset}
        noValidate
      >
        <h1>
          {mode === 'login' ? 'Iniciar sesión' : mode === 'forgot' ? 'Recuperar contraseña' : 'Restablecer contraseña'}
        </h1>
        <p className="sub">Panel de gestión comercial — Expo Inmobiliaria y Construcción 2027.</p>

        {error && (
          <p className="panel-error" role="alert">
            {error}
          </p>
        )}
        {notice && (
          <p className="panel-ok" role="status">
            {notice}
          </p>
        )}

        {mode !== 'reset' && (
          <div className="panel-field">
            <label htmlFor="login-email">Correo</label>
            <input
              id="login-email"
              type="email"
              value={email}
              autoComplete="username"
              required
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
        )}

        {mode === 'login' && (
          <div className="panel-field">
            <label htmlFor="login-password">
              Contraseña
              <button
                type="button"
                className="panel-pw-toggle"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
              >
                {showPassword ? <EyeOff size={14} /> : <Eye size={14} />}
              </button>
            </label>
            <input
              id="login-password"
              type={showPassword ? 'text' : 'password'}
              value={password}
              autoComplete="current-password"
              required
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
        )}

        {mode === 'reset' && (
          <>
            <div className="panel-field">
              <label htmlFor="reset-new">Nueva contraseña</label>
              <input
                id="reset-new"
                type="password"
                value={newPassword}
                autoComplete="new-password"
                required
                onChange={(e) => setNewPassword(e.target.value)}
              />
              <span className="field-hint">
                Mínimo 10 caracteres, con mayúscula, minúscula y número.
              </span>
            </div>
            <div className="panel-field">
              <label htmlFor="reset-confirm">Confirmar contraseña</label>
              <input
                id="reset-confirm"
                type="password"
                value={confirm}
                autoComplete="new-password"
                required
                onChange={(e) => setConfirm(e.target.value)}
              />
            </div>
          </>
        )}

        <button type="submit" className="btn btn-primary" disabled={sending} style={{ width: '100%', justifyContent: 'center' }}>
          {mode === 'login' ? (
            <>
              <LogIn size={16} aria-hidden="true" /> {sending ? 'Ingresando…' : 'Ingresar'}
            </>
          ) : mode === 'forgot' ? (
            <>
              <Mail size={16} aria-hidden="true" /> {sending ? 'Enviando…' : 'Enviar enlace'}
            </>
          ) : (
            <>
              <Lock size={16} aria-hidden="true" /> {sending ? 'Guardando…' : 'Guardar contraseña'}
            </>
          )}
        </button>

        <div className="panel-actions" style={{ marginTop: 14 }}>
          {mode === 'login' && (
            <button type="button" className="linklike" onClick={() => { setMode('forgot'); setNotice(''); setError(''); }}>
              ¿Olvidaste tu contraseña?
            </button>
          )}
          {mode !== 'login' && (
            <button type="button" className="linklike" onClick={() => { setMode('login'); setNotice(''); setError(''); }}>
              Volver al inicio de sesión
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
