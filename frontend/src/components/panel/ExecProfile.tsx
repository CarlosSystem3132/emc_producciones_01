/**
 * Mi perfil (docs/03 §4.11): datos editables del ejecutivo y cambio de
 * contraseña. El WhatsApp aparece en documentos y enlaces `wa.me`: su cambio
 * lo confirma el administrador. «Foto» llega con el almacenamiento de archivos.
 */

import { useEffect, useState } from 'react';
import { KeyRound, Save } from 'lucide-react';
import { changePassword, exec } from '../../lib/panel/api';
import type { ProfileOut } from '../../lib/panel/types';

export default function ExecProfile() {
  const [profile, setProfile] = useState<ProfileOut | null>(null);
  const [form, setForm] = useState({ full_name: '', display_name: '', job_title: '', experience: '', public_email: '' });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);

  // Cambio de contraseña (mismo contrato que el panel, docs/03 §2).
  const [pwd, setPwd] = useState({ current_password: '', new_password: '', confirm: '' });

  useEffect(() => {
    void exec
      .profile()
      .then((p) => {
        setProfile(p);
        setForm({
          full_name: p.full_name,
          display_name: p.display_name,
          job_title: p.job_title,
          experience: p.experience,
          public_email: p.public_email,
        });
      })
      .catch(() => setError('No pudimos cargar tu perfil.'));
  }, []);

  async function save() {
    setSaving(true);
    setError('');
    try {
      const updated = await exec.updateProfile(form);
      setProfile(updated);
      setNotice('Perfil guardado.');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos guardar el perfil.');
    } finally {
      setSaving(false);
    }
  }

  async function savePassword() {
    setError('');
    if (pwd.new_password !== pwd.confirm) {
      setError('La confirmación no coincide con la contraseña nueva.');
      return;
    }
    try {
      await changePassword(pwd.current_password, pwd.new_password);
      setPwd({ current_password: '', new_password: '', confirm: '' });
      setNotice('Contraseña actualizada. Tus otras sesiones se cerraron.');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No pudimos cambiar la contraseña.');
    }
  }

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Mi perfil</h1>
          <p>Tus datos aparecen en los documentos y enlaces que reciben los clientes.</p>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-notice" role="status">{notice}</p>}

      <section className="panel-panel">
        <h2>Datos del perfil</h2>
        <div className="inner panel-form-grid">
          <label>
            Nombre completo *
            <input value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </label>
          <label>
            Nombre público
            <input value={form.display_name}
              onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
          </label>
          <label>
            Cargo (aparece en documentos)
            <input value={form.job_title}
              onChange={(e) => setForm({ ...form, job_title: e.target.value })} />
          </label>
          <label>
            Experiencia
            <input value={form.experience}
              onChange={(e) => setForm({ ...form, experience: e.target.value })} />
          </label>
          <label>
            Correo público (Reply-To y firma)
            <input type="email" value={form.public_email}
              onChange={(e) => setForm({ ...form, public_email: e.target.value })} />
          </label>
          <label>
            WhatsApp
            <input value={profile?.whatsapp_e164 ?? ''} readOnly disabled
              title="El cambio de WhatsApp lo confirma el administrador" />
            <small>Para cambiarlo, solicítalo al administrador.</small>
          </label>
          <label>
            Recibe asignaciones
            <input value={profile ? (profile.accepts_assignments ? 'Sí' : 'No') : ''} readOnly disabled />
          </label>
          <label>
            Foto
            <input type="file" disabled title="Llega con el almacenamiento de archivos (R2)" />
            <small>La carga de la foto se habilita con el almacenamiento de archivos.</small>
          </label>
          <div className="panel-actions">
            <button className="btn btn-dark" disabled={saving} onClick={() => void save()}>
              <Save size={16} aria-hidden="true" /> {saving ? 'Guardando…' : 'Guardar'}
            </button>
          </div>
        </div>
      </section>

      <section className="panel-panel">
        <h2>
          <KeyRound size={16} aria-hidden="true" /> Cambiar contraseña
        </h2>
        <div className="inner panel-form-grid">
          <label>
            Contraseña actual
            <input type="password" value={pwd.current_password}
              onChange={(e) => setPwd({ ...pwd, current_password: e.target.value })} />
          </label>
          <label>
            Contraseña nueva (mínimo 10 caracteres)
            <input type="password" value={pwd.new_password}
              onChange={(e) => setPwd({ ...pwd, new_password: e.target.value })} />
          </label>
          <label>
            Confirmar contraseña nueva
            <input type="password" value={pwd.confirm}
              onChange={(e) => setPwd({ ...pwd, confirm: e.target.value })} />
          </label>
          <div className="panel-actions">
            <button className="btn btn-dark"
              disabled={!pwd.current_password || pwd.new_password.length < 10}
              onClick={() => void savePassword()}>
              Cambiar contraseña
            </button>
          </div>
        </div>
      </section>
    </>
  );
}
