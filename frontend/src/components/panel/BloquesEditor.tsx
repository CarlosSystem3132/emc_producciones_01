/**
 * Editor de bloques del cuerpo de plantillas y documentos (docs/07 §6).
 *
 * Compartido por «Plantillas» (docs/03 §3.13) y el paso 4 del asistente
 * «Nuevo documento» (§3.14.1): bloques `texto`, `texto_formato` y `clausula`
 * (solo contratos, con interruptor «Bloqueado»), «Insertar variable» con la
 * lista blanca de `docs/07` §5, validador de variables desconocidas, aviso si
 * no cabe en una hoja y «Restaurar bloque» cuando hay un texto original.
 */

import { useMemo, useRef, useState } from 'react';
import { AlertTriangle, Plus, RotateCcw, Trash2 } from 'lucide-react';
import {
  BLOCK_TYPE_LABELS,
  VARIABLE_GROUPS,
  estimateOverflow,
  validateBlocks,
  type BlockType,
  type TemplateBlock,
  type TemplateKind,
} from '../../lib/panel/documentos';

interface Props {
  kind: TemplateKind;
  blocks: TemplateBlock[];
  onChange: (blocks: TemplateBlock[]) => void;
  /** Texto original de la plantilla, para «Restaurar bloque». */
  originalBlocks?: TemplateBlock[];
  /** Solo lectura (vista del ejecutivo). */
  readOnly?: boolean;
  /** Asunto, solo para plantillas de correo. */
  subject?: string;
  onSubjectChange?: (subject: string) => void;
  showSubject?: boolean;
}

const EMPTY_BLOCK = (): TemplateBlock => ({
  id: `bloque-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
  tipo: 'texto',
  contenido: '',
  locked: false,
});

export default function BloquesEditor({
  kind,
  blocks,
  onChange,
  originalBlocks,
  readOnly = false,
  subject,
  onSubjectChange,
  showSubject = false,
}: Props) {
  const [activeId, setActiveId] = useState<string | null>(null);
  const [variable, setVariable] = useState('');
  const areas = useRef<Map<string, HTMLTextAreaElement>>(new Map());

  const issues = useMemo(() => validateBlocks(blocks, kind), [blocks, kind]);
  const overflow = useMemo(() => estimateOverflow(blocks), [blocks]);
  const isContract = kind === 'contrato';
  const lockedCount = blocks.filter((b) => b.locked).length;

  function update(blockId: string, patch: Partial<TemplateBlock>) {
    onChange(blocks.map((b) => (b.id === blockId ? { ...b, ...patch } : b)));
  }

  function insertVariable() {
    if (!variable) return;
    const targetId = activeId ?? blocks[blocks.length - 1]?.id ?? null;
    const token = `{{ ${variable} }}`;
    if (!targetId) {
      const nuevo = EMPTY_BLOCK();
      nuevo.contenido = token;
      onChange([nuevo]);
      setVariable('');
      return;
    }
    const area = areas.current.get(targetId);
    const block = blocks.find((b) => b.id === targetId);
    if (!block || block.locked) return;
    const start = area && area.selectionStart != null ? area.selectionStart : block.contenido.length;
    const end = area && area.selectionEnd != null ? area.selectionEnd : start;
    const contenido = block.contenido.slice(0, start) + token + block.contenido.slice(end);
    update(targetId, { contenido });
    setVariable('');
    requestAnimationFrame(() => {
      if (!area) return;
      area.focus();
      const pos = start + token.length;
      area.setSelectionRange(pos, pos);
    });
  }

  function restore(blockId: string) {
    const original = originalBlocks?.find((b) => b.id === blockId);
    if (!original) return;
    update(blockId, { contenido: original.contenido, locked: original.locked, tipo: original.tipo });
  }

  return (
    <div className="panel-form-grid">
      {showSubject && (
        <label>
          Asunto del correo *
          <input
            value={subject ?? ''}
            maxLength={255}
            disabled={readOnly}
            onChange={(e) => onSubjectChange?.(e.target.value)}
          />
          <span className="field-hint">
            Se muestra al destinatario; admite las mismas variables del cuerpo.
          </span>
        </label>
      )}

      {isContract && (
        <p className="field-hint" role="status">
          <AlertTriangle size={14} aria-hidden="true" /> Contrato: las cláusulas bloqueadas no se
          editan y un contrato con cláusulas vacías no se publica, no se genera y no se envía.
          {lockedCount > 0 && ` Bloqueadas: ${lockedCount}.`}
        </p>
      )}

      {!readOnly && (
        <div className="panel-actions">
          <label>
            Insertar variable
            <select value={variable} onChange={(e) => setVariable(e.target.value)}>
              <option value="">Elige una variable…</option>
              {VARIABLE_GROUPS.map((group) => (
                <optgroup key={group.grupo} label={group.etiqueta}>
                  {group.variables.map((v) => (
                    <option key={v} value={v}>
                      {v}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </label>
          <button
            type="button"
            className="btn btn-outline-dark"
            disabled={!variable}
            onClick={insertVariable}
          >
            Insertar variable
          </button>
          <button
            type="button"
            className="btn btn-dark"
            onClick={() => onChange([...blocks, EMPTY_BLOCK()])}
          >
            <Plus size={16} aria-hidden="true" /> Agregar bloque
          </button>
        </div>
      )}

      {blocks.length === 0 && <p className="panel-empty">El cuerpo está vacío.</p>}

      {blocks.map((block, index) => {
        const blockIssues = issues.filter((i) => i.blockId === block.id);
        const original = originalBlocks?.find((b) => b.id === block.id);
        const dirty =
          original !== undefined &&
          (original.contenido !== block.contenido ||
            original.locked !== block.locked ||
            original.tipo !== block.tipo);
        return (
          <section className="panel-panel" key={block.id}>
            <h2>
              Bloque {index + 1} · {BLOCK_TYPE_LABELS[block.tipo]}
              {block.locked && ' (bloqueado)'}
            </h2>
            <div className="inner panel-form-grid">
              <label>
                Identificador
                <input value={block.id} readOnly disabled />
              </label>
              <label>
                Tipo
                <select
                  value={block.tipo}
                  disabled={readOnly || block.locked}
                  onChange={(e) => update(block.id, { tipo: e.target.value as BlockType })}
                >
                  <option value="texto">Texto</option>
                  <option value="texto_formato">Texto con formato</option>
                  {isContract && <option value="clausula">Cláusula</option>}
                </select>
                <span className="field-hint">
                  {block.tipo === 'texto'
                    ? 'Texto plano: el HTML se escapa.'
                    : 'Admite párrafos, negrita, cursiva y listas.'}
                </span>
              </label>
              <label>
                Contenido
                <textarea
                  rows={block.tipo === 'texto' ? 4 : 6}
                  value={block.contenido}
                  disabled={readOnly || block.locked}
                  ref={(el) => {
                    if (el) areas.current.set(block.id, el);
                    else areas.current.delete(block.id);
                  }}
                  onFocus={() => setActiveId(block.id)}
                  onChange={(e) => update(block.id, { contenido: e.target.value })}
                />
              </label>

              {block.locked && (
                <p className="field-hint" role="status">
                  <AlertTriangle size={14} aria-hidden="true" /> Cláusula bloqueada: no se edita ni
                  se elimina. Usa «Restaurar bloque» para volver al texto de la plantilla.
                </p>
              )}

              {blockIssues.map((issue) => (
                <p className="panel-error" role="alert" key={issue.message}>
                  {issue.message}
                </p>
              ))}

              {isContract && !readOnly && (
                <label className="panel-filter-check">
                  <input
                    type="checkbox"
                    checked={block.locked}
                    onChange={(e) => update(block.id, { locked: e.target.checked })}
                  />{' '}
                  Bloqueado (cláusula intocable)
                </label>
              )}

              {!readOnly && (
                <div className="panel-actions">
                  {originalBlocks && dirty && (
                    <button
                      type="button"
                      className="btn btn-outline-dark btn-sm"
                      onClick={() => restore(block.id)}
                    >
                      <RotateCcw size={14} aria-hidden="true" /> Restaurar bloque
                    </button>
                  )}
                  {!block.locked && (
                    <button
                      type="button"
                      className="btn btn-outline-dark btn-sm"
                      onClick={() => onChange(blocks.filter((b) => b.id !== block.id))}
                    >
                      <Trash2 size={14} aria-hidden="true" /> Quitar bloque
                    </button>
                  )}
                </div>
              )}
            </div>
          </section>
        );
      })}

      {overflow && (
        <p className="panel-error" role="alert">
          <AlertTriangle size={14} aria-hidden="true" /> El contenido podría no caber en una hoja.
          Acorta los bloques: el PDF de hoja única se rechaza si desborda.
        </p>
      )}
    </div>
  );
}
