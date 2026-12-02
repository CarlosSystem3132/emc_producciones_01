/**
 * Ficha de la oportunidad (docs/03 §4.4).
 *
 * Encabezado, empresa y contacto, stands con precio aplicado y descuento,
 * acciones de la ficha y la línea de tiempo unificada
 * (`GET /v1/exec/leads/{id}/timeline`): actividades, etapas, documentos, envíos
 * y avisos del sistema.
 */

import { useCallback, useEffect, useState } from 'react';
import { ArrowLeft, Check, MessageCircle, Plus, Trash2, X } from 'lucide-react';
import { ApiError, exec } from '../../lib/panel/api';
import type { LeadOut, TimelineEntry } from '../../lib/panel/types';

interface Props {
  leadId: string;
}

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

const NEXT_STAGES = [
  'contactado',
  'interesado',
  'propuesta_enviada',
  'negociacion',
  'reservado',
  'vendido',
];

const TIMELINE_LABEL: Record<TimelineEntry['kind'], string> = {
  actividad: 'Actividad',
  etapa: 'Cambio de etapa',
  documento: 'Documento',
  envio: 'Envío',
  sistema: 'Aviso del sistema',
};

function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('es-BO', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function money(value: string | number | undefined): string {
  const n = Number(value ?? 0);
  return `$us ${n.toLocaleString('es-BO', { minimumFractionDigits: 2 })}`;
}

export default function LeadDetail({ leadId }: Props) {
  const [lead, setLead] = useState<LeadOut | null>(null);
  const [timeline, setTimeline] = useState<TimelineEntry[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [dialog, setDialog] = useState<'activity' | 'stage' | 'discard' | 'discount' | null>(null);

  const load = useCallback(async () => {
    try {
      const [detail, entries] = await Promise.all([
        exec.lead(leadId),
        exec.leadTimeline(leadId),
      ]);
      setLead(detail);
      setTimeline(entries);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos cargar la oportunidad.');
    }
  }, [leadId]);

  useEffect(() => {
    void load();
  }, [load]);

  const run = async (action: () => Promise<unknown>, message = '') => {
    setBusy(true);
    setError('');
    try {
      await action();
      await load();
      setNotice(message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No pudimos completar la acción.');
    } finally {
      setBusy(false);
    }
  };

  if (error && !lead) return <p className="panel-error" role="alert">{error}</p>;
  if (!lead) return <p className="panel-empty">Cargando la oportunidad…</p>;

  const total = lead.items.reduce(
    (acc, item) => acc + Number(item.price_snapshot.applied_price ?? 0),
    0,
  );

  return (
    <>
      <div className="panel-page-head">
        <div>
          <a className="panel-back" href="/panel/oportunidades">
            <ArrowLeft size={15} /> Volver a mis oportunidades
          </a>
          <h1>Ficha de la oportunidad</h1>
        </div>
      </div>

      {error && <p className="panel-error" role="alert">{error}</p>}
      {notice && <p className="panel-ok" role="status">{notice}</p>}

      <div className="panel-detail-head">
        <span className="code">{lead.code}</span>
        <h2>{lead.company_name ?? 'Sin empresa'}</h2>
        <div className="panel-actions">
          <span className={`pill ${lead.stage}`}>{STAGE_LABEL[lead.stage] ?? lead.stage}</span>
          <span className="pill descartado">Origen: {lead.origin}</span>
          {lead.interest_level && <span className="pill descartado">Interés: {lead.interest_level}</span>}
        </div>
        {lead.message && <p className="panel-detail-message">«{lead.message}»</p>}

        <div className="panel-actions" style={{ marginTop: 12 }}>
          <button type="button" className="btn btn-primary" disabled={busy} onClick={() => setDialog('activity')}>
            <Plus size={14} /> Registrar actividad
          </button>
          <button type="button" className="btn btn-outline-dark" disabled={busy} onClick={() => setDialog('stage')}>
            Cambiar etapa
          </button>
          <button type="button" className="btn btn-outline-dark" disabled={busy} onClick={() => setDialog('discount')}>
            Ajustar descuento
          </button>
          <button
            type="button"
            className="btn btn-outline-dark"
            disabled={busy}
            onClick={() => run(() => exec.firstContact(lead.id), 'Primer contacto registrado.')}
          >
            <MessageCircle size={14} /> Contacté por WhatsApp
          </button>
          {lead.stage !== 'descartado' && (
            <button type="button" className="btn btn-ghost" disabled={busy} onClick={() => setDialog('discard')}>
              <Trash2 size={14} /> Descartar oportunidad
            </button>
          )}
        </div>
      </div>

      <section className="panel-panel">
        <h2>Empresa y contacto</h2>
        <div className="inner">
          <table className="panel-table">
            <tbody>
              <tr>
                <th>Razón social</th>
                <td>{lead.company_name ?? '—'}</td>
              </tr>
              <tr>
                <th>Contacto</th>
                <td>{lead.contact_name || '—'}</td>
              </tr>
              <tr>
                <th>Correo</th>
                <td>{lead.contact_email || '—'}</td>
              </tr>
              <tr>
                <th>WhatsApp</th>
                <td>{lead.contact_whatsapp || '—'}</td>
              </tr>
              <tr>
                <th>Teléfono</th>
                <td>{lead.contact_phone || '—'}</td>
              </tr>
            </tbody>
          </table>
          {!lead.contact_email && !lead.contact_whatsapp && !lead.contact_phone && (
            <p className="panel-empty">
              Seguimiento manual: esta oportunidad no tiene datos de contacto. Completa los datos en
              «Mi cartera».
            </p>
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>Stands y paquete</h2>
        <div className="inner" style={{ padding: 0 }}>
          {lead.items.length === 0 ? (
            <p className="panel-empty">Esta oportunidad aún no tiene stands asociados.</p>
          ) : (
            <table className="panel-table">
              <thead>
                <tr>
                  <th>Stand</th>
                  <th>Paquete</th>
                  <th>Precio aplicado</th>
                  <th>Descuento</th>
                </tr>
              </thead>
              <tbody>
                {lead.items.map((item) => (
                  <tr key={item.id}>
                    <td>{item.price_snapshot.currency ? `Stand ${item.stand_id.slice(0, 8)}…` : '—'}</td>
                    <td>{item.package_id ? 'Con paquete' : 'Solo stand'}</td>
                    <td>{money(item.price_snapshot.applied_price)}</td>
                    <td>
                      {Number(item.discount_pct) > 0
                        ? `${Number(item.discount_pct)}% — ${item.discount_reason || 'sin motivo'}`
                        : '—'}
                    </td>
                  </tr>
                ))}
                <tr>
                  <th>Total</th>
                  <td />
                  <th>{money(total)}</th>
                  <td />
                </tr>
              </tbody>
            </table>
          )}
        </div>
      </section>

      <section className="panel-panel">
        <h2>Línea de tiempo</h2>
        <div className="inner">
          {timeline.length === 0 ? (
            <p className="panel-empty">Aún no hay movimientos en esta oportunidad.</p>
          ) : (
            <ul className="panel-timeline">
              {timeline.map((entry) => (
                <li key={`${entry.kind}-${entry.id}`} data-kind={entry.kind}>
                  <div className="when">
                    {formatDateTime(entry.at)} · {TIMELINE_LABEL[entry.kind]}
                    {entry.actor ? ` · ${entry.actor}` : ''}
                  </div>
                  <div className="title">{entry.title}</div>
                  {entry.detail && entry.detail !== entry.title && (
                    <div className="detail">{entry.detail}</div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {dialog === 'activity' && (
        <SimpleDialog title={`Registrar actividad — ${lead.code}`} onClose={() => setDialog(null)}>
          <ActivityForm
            leadId={lead.id}
            onSaved={async () => {
              setDialog(null);
              await load();
            }}
          />
        </SimpleDialog>
      )}

      {dialog === 'stage' && (
        <SimpleDialog title="Cambiar etapa" onClose={() => setDialog(null)}>
          <StageForm
            leadId={lead.id}
            current={lead.stage}
            onSaved={async (message) => {
              setDialog(null);
              await load();
              setNotice(message);
            }}
          />
        </SimpleDialog>
      )}

      {dialog === 'discard' && (
        <SimpleDialog title="Descartar oportunidad" onClose={() => setDialog(null)}>
          <DiscardForm
            leadId={lead.id}
            onSaved={async () => {
              setDialog(null);
              await load();
              setNotice('Oportunidad descartada. Sus stands quedaron liberados.');
            }}
          />
        </SimpleDialog>
      )}

      {dialog === 'discount' && (
        <SimpleDialog title="Ajustar descuento" onClose={() => setDialog(null)}>
          <DiscountForm
            leadId={lead.id}
            items={lead.items}
            onSaved={async () => {
              setDialog(null);
              await load();
              setNotice('Descuento actualizado.');
            }}
          />
        </SimpleDialog>
      )}
    </>
  );
}

// --- Diálogos ----------------------------------------------------------------

function SimpleDialog({
  title,
  children,
  onClose,
}: {
  title: string;
  children: React.ReactNode;
  onClose: () => void;
}) {
  return (
    <div className="wa-float-modal open" role="dialog" aria-modal="true" aria-label={title}>
      <div className="wa-float-overlay" onClick={onClose} aria-hidden="true" />
      <div className="wa-float-panel">
        <button type="button" className="wa-float-close" aria-label="Cerrar" onClick={onClose}>
          <X size={20} />
        </button>
        <h2>{title}</h2>
        {children}
      </div>
    </div>
  );
}

function ActivityForm({ leadId, onSaved }: { leadId: string; onSaved: () => void | Promise<void> }) {
  const [type, setType] = useState('llamada');
  const [summary, setSummary] = useState('');
  const [nextAction, setNextAction] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (summary.trim().length < 2) {
      setError('Escribe un resumen de la actividad.');
      return;
    }
    setSaving(true);
    try {
      await exec.addActivity(leadId, {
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
    <form className="panel-form" onSubmit={submit}>
      {error && <p className="panel-error" role="alert">{error}</p>}
      <div className="panel-field">
        <label htmlFor="d-act-type">Tipo</label>
        <select id="d-act-type" value={type} onChange={(e) => setType(e.target.value)}>
          <option value="llamada">Llamada</option>
          <option value="whatsapp">WhatsApp</option>
          <option value="correo">Correo</option>
          <option value="visita">Visita</option>
          <option value="reunion">Reunión</option>
          <option value="otro">Otro</option>
        </select>
      </div>
      <div className="panel-field">
        <label htmlFor="d-act-summary">Resumen</label>
        <textarea id="d-act-summary" rows={3} maxLength={1000} value={summary} onChange={(e) => setSummary(e.target.value)} />
      </div>
      <div className="panel-field">
        <label htmlFor="d-act-next">Próxima acción (opcional)</label>
        <input id="d-act-next" type="datetime-local" value={nextAction} onChange={(e) => setNextAction(e.target.value)} />
      </div>
      <button type="submit" className="btn btn-primary" disabled={saving}>
        <Check size={14} /> {saving ? 'Guardando…' : 'Guardar actividad'}
      </button>
    </form>
  );
}

function StageForm({
  leadId,
  current,
  onSaved,
}: {
  leadId: string;
  current: string;
  onSaved: (message: string) => void | Promise<void>;
}) {
  const [stage, setStage] = useState(current);
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (stage === 'descartado' && reason.trim().length < 2) {
      setError('«Descartado» exige un motivo.');
      return;
    }
    setSaving(true);
    try {
      await exec.setStage(leadId, stage, reason.trim());
      await onSaved(`Etapa actualizada a «${STAGE_LABEL[stage] ?? stage}».`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No pudimos cambiar la etapa.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="panel-form" onSubmit={submit}>
      {error && <p className="panel-error" role="alert">{error}</p>}
      <div className="panel-field">
        <label htmlFor="d-stage">Nueva etapa</label>
        <select id="d-stage" value={stage} onChange={(e) => setStage(e.target.value)}>
          {NEXT_STAGES.map((s) => (
            <option key={s} value={s}>
              {STAGE_LABEL[s] ?? s}
            </option>
          ))}
          <option value="descartado">Descartada</option>
        </select>
      </div>
      <div className="panel-field">
        <label htmlFor="d-stage-reason">Motivo {stage === 'descartado' ? '*' : '(opcional)'}</label>
        <textarea id="d-stage-reason" rows={2} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
      </div>
      <button type="submit" className="btn btn-primary" disabled={saving}>
        <Check size={14} /> {saving ? 'Guardando…' : 'Cambiar etapa'}
      </button>
    </form>
  );
}

function DiscardForm({ leadId, onSaved }: { leadId: string; onSaved: () => void | Promise<void> }) {
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (reason.trim().length < 2) {
      setError('El motivo es obligatorio.');
      return;
    }
    setSaving(true);
    try {
      await exec.discard(leadId, reason.trim());
      await onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No pudimos descartar la oportunidad.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="panel-form" onSubmit={submit}>
      {error && <p className="panel-error" role="alert">{error}</p>}
      <p>
        Al descartar se <strong>liberan los stands</strong> bloqueados o reservados de esta
        oportunidad. La acción queda registrada en la auditoría.
      </p>
      <div className="panel-field">
        <label htmlFor="d-discard-reason">Motivo</label>
        <textarea id="d-discard-reason" rows={3} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
      </div>
      <button type="submit" className="btn btn-primary" disabled={saving}>
        <Trash2 size={14} /> {saving ? 'Descartando…' : 'Descartar oportunidad'}
      </button>
    </form>
  );
}

function DiscountForm({
  leadId,
  items,
  onSaved,
}: {
  leadId: string;
  items: LeadOut['items'];
  onSaved: () => void | Promise<void>;
}) {
  const [itemId, setItemId] = useState(items[0]?.id ?? '');
  const [pct, setPct] = useState('0');
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!itemId) {
      setError('Elige un stand.');
      return;
    }
    if (reason.trim().length < 2) {
      setError('El motivo es obligatorio.');
      return;
    }
    setSaving(true);
    try {
      await exec.setDiscount(leadId, itemId, Number(pct), reason.trim());
      await onSaved();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'No pudimos aplicar el descuento.',
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="panel-form" onSubmit={submit}>
      {error && <p className="panel-error" role="alert">{error}</p>}
      <p>
        Dentro del tope el descuento se aplica de inmediato; sobre el tope, la API responde con el
        error que indica que lo solicites al administrador (docs/03 §4.4).
      </p>
      <div className="panel-field">
        <label htmlFor="d-disc-item">Stand</label>
        <select id="d-disc-item" value={itemId} onChange={(e) => setItemId(e.target.value)}>
          {items.map((i, index) => (
            <option key={i.id} value={i.id}>
              Stand {index + 1} · {money(i.price_snapshot.applied_price)}
            </option>
          ))}
        </select>
      </div>
      <div className="panel-field">
        <label htmlFor="d-disc-pct">Porcentaje de descuento</label>
        <input id="d-disc-pct" type="number" min={0} max={100} step={0.5} value={pct} onChange={(e) => setPct(e.target.value)} />
      </div>
      <div className="panel-field">
        <label htmlFor="d-disc-reason">Motivo</label>
        <textarea id="d-disc-reason" rows={2} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
      </div>
      <button type="submit" className="btn btn-primary" disabled={saving}>
        <Check size={14} /> {saving ? 'Aplicando…' : 'Aplicar descuento'}
      </button>
    </form>
  );
}
