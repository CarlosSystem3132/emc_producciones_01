/**
 * «Mis oportunidades» (docs/03 §4.2).
 *
 * Pestañas por etapa, fila con código, empresa, contacto, stands, paquete,
 * etapa, días sin actividad y próxima acción; acciones de un clic:
 * «Contacté por WhatsApp», «WhatsApp», «Llamar», «Correo» y «Registrar
 * actividad». El seguimiento manual (§4.3) es el filtro de cartera sin datos de
 * contacto.
 */

import { useCallback, useEffect, useMemo, useState } from 'react';
import { ExternalLink, MessageCircle, Phone, Plus, Search } from 'lucide-react';
import { ApiError, exec } from '../../lib/panel/api';
import type { LeadOut } from '../../lib/panel/types';

interface Tab {
  id: string;
  label: string;
  stages: string[];
}

const TABS: Tab[] = [
  { id: 'nuevas', label: 'Nuevas', stages: ['nuevo'] },
  { id: 'seguimiento', label: 'En seguimiento', stages: ['contactado', 'interesado', 'negociacion'] },
  { id: 'propuesta', label: 'Con propuesta', stages: ['propuesta_enviada'] },
  { id: 'reservadas', label: 'Reservadas', stages: ['reservado'] },
  { id: 'vendidas', label: 'Vendidas', stages: ['vendido'] },
  { id: 'descartadas', label: 'Descartadas', stages: ['descartado'] },
];

const STAGE_LABEL: Record<string, string> = {
  nuevo: 'Nueva',
  contactado: 'Contactada',
  interesado: 'Interesada',
  propuesta_enviada: 'Con propuesta',
  negociacion: 'En negociación',
  reservado: 'Reservada',
  vendido: 'Vendida',
  descartado: 'Descartada',
};

/** Días desde la última actividad (docs/03 §4.2). */
function daysSince(iso: string): number {
  return Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000));
}

function formatDate(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString('es-BO', { day: '2-digit', month: 'short' });
}

export default function ExecLeads() {
  const [tab, setTab] = useState<Tab>(TABS[0]);
  const [items, setItems] = useState<LeadOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [query, setQuery] = useState('');
  const [manualOnly, setManualOnly] = useState(false);
  const [busyId, setBusyId] = useState('');
  const [activityFor, setActivityFor] = useState<LeadOut | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      // La API filtra por una etapa a la vez: se consultan las de la pestaña.
      const results = await Promise.all(
        tab.stages.map((stage) => exec.leads({ stage, open_only: false })),
      );
      setItems(results.flatMap((r) => r.items));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos cargar tus oportunidades.');
    } finally {
      setLoading(false);
    }
  }, [tab]);

  useEffect(() => {
    void load();
  }, [load]);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return items.filter((lead) => {
      if (manualOnly) {
        const sinContacto =
          !lead.contact_email && !lead.contact_whatsapp && !lead.contact_phone;
        if (!sinContacto) return false;
      }
      if (!q) return true;
      return (
        lead.code.toLowerCase().includes(q) ||
        (lead.company_name ?? '').toLowerCase().includes(q) ||
        lead.contact_name.toLowerCase().includes(q)
      );
    });
  }, [items, query, manualOnly]);

  const run = async (id: string, action: () => Promise<unknown>) => {
    setBusyId(id);
    setError('');
    try {
      await action();
      await load();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'No pudimos completar la acción. Intenta de nuevo.',
      );
    } finally {
      setBusyId('');
    }
  };

  return (
    <>
      <div className="panel-page-head">
        <div>
          <h1>Mis oportunidades</h1>
          <p>Oportunidades asignadas a ti, por etapa.</p>
        </div>
      </div>

      <div className="panel-actions" style={{ marginBottom: 16 }}>
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            className={`btn ${t.id === tab.id ? 'btn-primary' : 'btn-outline-dark'}`}
            onClick={() => setTab(t)}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="panel-actions" style={{ marginBottom: 16 }}>
        <div className="panel-search" style={{ maxWidth: 320 }}>
          <label htmlFor="leads-search" className="sr-only">
            Buscar oportunidad
          </label>
          <input
            id="leads-search"
            type="search"
            placeholder="Buscar por código, empresa o contacto…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            style={{ background: 'var(--panel-surface)', color: 'var(--panel-ink)', borderColor: 'var(--panel-border)' }}
          />
        </div>
        <label className="panel-filter-check" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <input type="checkbox" checked={manualOnly} onChange={(e) => setManualOnly(e.target.checked)} />
          <span>
            <Search size={13} aria-hidden="true" /> Seguimiento manual (sin datos de contacto)
          </span>
        </label>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}

      <section className="panel-panel">
        <div className="inner" style={{ padding: 0 }}>
          {loading ? (
            <p className="panel-empty">Cargando…</p>
          ) : rows.length === 0 ? (
            <p className="panel-empty">
              {manualOnly
                ? 'Ninguna oportunidad sin datos de contacto.'
                : 'No hay oportunidades en esta pestaña.'}
            </p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Empresa</th>
                  <th>Contacto</th>
                  <th>Stands</th>
                  <th>Etapa</th>
                  <th>Sin actividad</th>
                  <th>Próxima acción</th>
                  <th>Acciones</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((lead) => (
                  <tr key={lead.id}>
                    <td>
                      <a href={`/panel/oportunidad?id=${lead.id}`}>{lead.code}</a>
                    </td>
                    <td>{lead.company_name ?? '—'}</td>
                    <td>
                      {lead.contact_name || '—'}
                      {!lead.contact_email && !lead.contact_whatsapp && !lead.contact_phone && (
                        <span className="pill descartado" style={{ marginLeft: 6 }}>
                          manual
                        </span>
                      )}
                    </td>
                    <td>{lead.items.length > 0 ? `${lead.items.length} stand(s)` : '—'}</td>
                    <td>
                      <span className={`pill ${lead.stage}`}>{STAGE_LABEL[lead.stage] ?? lead.stage}</span>
                    </td>
                    <td>{daysSince(lead.last_activity_at)} d</td>
                    <td>{formatDate(lead.next_action_at)}</td>
                    <td>
                      <div className="panel-actions">
                        <a className="btn btn-outline-dark" href={`/panel/oportunidad?id=${lead.id}`}>
                          <ExternalLink size={13} /> Abrir
                        </a>
                        <button
                          type="button"
                          className="btn btn-outline-dark"
                          disabled={busyId === lead.id}
                          onClick={() => run(lead.id, () => exec.firstContact(lead.id))}
                        >
                          <MessageCircle size={13} /> Contacté por WhatsApp
                        </button>
                        {lead.contact_whatsapp && (
                          <a
                            className="btn btn-outline-dark"
                            href={`https://wa.me/${lead.contact_whatsapp.replace(/[^\d]/g, '')}`}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            WhatsApp
                          </a>
                        )}
                        {lead.contact_phone && (
                          <a className="btn btn-outline-dark" href={`tel:${lead.contact_phone}`}>
                            <Phone size={13} /> Llamar
                          </a>
                        )}
                        {lead.contact_email && (
                          <a className="btn btn-outline-dark" href={`mailto:${lead.contact_email}`}>
                            Correo
                          </a>
                        )}
                        <button
                          type="button"
                          className="btn btn-outline-dark"
                          onClick={() => setActivityFor(lead)}
                        >
                          <Plus size={13} /> Registrar actividad
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      {activityFor && (
        <ActivityDialog
          lead={activityFor}
          onClose={() => setActivityFor(null)}
          onSaved={async () => {
            setActivityFor(null);
            await load();
          }}
        />
      )}
    </>
  );
}

/** Diálogo rápido de «Registrar actividad» (docs/03 §4.2). */
function ActivityDialog({
  lead,
  onClose,
  onSaved,
}: {
  lead: LeadOut;
  onClose: () => void;
  onSaved: () => void | Promise<void>;
}) {
  const [type, setType] = useState('llamada');
  const [summary, setSummary] = useState('');
  const [nextAction, setNextAction] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (summary.trim().length < 2) {
      setError('Escribe un resumen de la actividad.');
      return;
    }
    setSaving(true);
    try {
      await exec.addActivity(lead.id, {
        type,
        summary: summary.trim(),
        next_action_at: nextAction ? new Date(nextAction).toISOString() : null,
      });
      await onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No pudimos registrar la actividad.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="wa-float-modal open" role="dialog" aria-modal="true" aria-label="Registrar actividad">
      <div className="wa-float-overlay" onClick={onClose} aria-hidden="true" />
      <form className="wa-float-panel" onSubmit={submit}>
        <h2>Registrar actividad — {lead.code}</h2>
        {error && <p className="panel-error" role="alert">{error}</p>}
        <div className="panel-field">
          <label htmlFor="act-type">Tipo</label>
          <select id="act-type" value={type} onChange={(e) => setType(e.target.value)}>
            <option value="llamada">Llamada</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="correo">Correo</option>
            <option value="visita">Visita</option>
            <option value="reunion">Reunión</option>
            <option value="otro">Otro</option>
          </select>
        </div>
        <div className="panel-field">
          <label htmlFor="act-summary">Resumen</label>
          <textarea
            id="act-summary"
            rows={3}
            maxLength={1000}
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
          />
        </div>
        <div className="panel-field">
          <label htmlFor="act-next">Próxima acción (opcional)</label>
          <input
            id="act-next"
            type="datetime-local"
            value={nextAction}
            onChange={(e) => setNextAction(e.target.value)}
          />
        </div>
        <div className="panel-actions">
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Guardando…' : 'Guardar actividad'}
          </button>
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancelar
          </button>
        </div>
      </form>
    </div>
  );
}
