/**
 * Contenedor de datos del formulario de solicitud (AF-01).
 *
 * Carga el catálogo público (stands, paquetes y rubros) una sola vez y monta el
 * formulario con la selección guardada por el plano. Astro lo inserta como isla
 * en `src/pages/solicitud.astro`.
 */

import { useEffect, useMemo, useState } from 'react';
import { ArrowLeft } from 'lucide-react';
import { api, NetworkError } from '../../lib/api';
import type { PublicPackage, PublicRubro, PublicStand } from '../../lib/types';
import {
  emptySelection,
  loadSelection,
  saveSelection,
  selectionFromSearch,
  type Selection,
} from '../../lib/selection';
import RequestForm from './RequestForm';

export default function RequestFormApp() {
  const [stands, setStands] = useState<PublicStand[]>([]);
  const [packages, setPackages] = useState<PublicPackage[]>([]);
  const [rubros, setRubros] = useState<PublicRubro[]>([]);
  const [selection, setSelection] = useState<Selection>(emptySelection);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const [standRows, packageRows, rubroRows] = await Promise.all([
          api.get<PublicStand[]>('/v1/public/stands'),
          api.get<PublicPackage[]>('/v1/public/packages'),
          api.get<PublicRubro[]>('/v1/public/rubros'),
        ]);
        if (cancelled) return;
        setStands(standRows);
        setPackages(packageRows);
        setRubros(rubroRows);
        // La bandeja viene del plano; `?stands=01,02` la rellena si está vacía.
        setSelection(selectionFromSearch(window.location.search, standRows));
      } catch (err) {
        if (cancelled) return;
        setError(
          err instanceof NetworkError
            ? err.message
            : 'No pudimos cargar el formulario. Intenta de nuevo en unos segundos.',
        );
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSelectionChange = (next: Selection) => {
    setSelection(next);
    saveSelection(next);
  };

  const backToPlan = () => {
    window.location.href = '/#plano';
  };

  const content = useMemo(() => {
    if (loading) return <p className="req-loading">Cargando el formulario…</p>;
    if (error) {
      return (
        <div className="form-error-summary" role="alert">
          {error}{' '}
          <button type="button" className="linklike" onClick={() => window.location.reload()}>
            Reintentar
          </button>
        </div>
      );
    }
    return (
      <RequestForm
        stands={stands}
        packages={packages}
        rubros={rubros}
        selection={selection}
        onSelectionChange={handleSelectionChange}
        onBackToPlan={backToPlan}
      />
    );
  }, [loading, error, stands, packages, rubros, selection]);

  return (
    <section className="req-page">
      <div className="wrap">
        <a className="req-back" href="/#plano">
          <ArrowLeft size={16} aria-hidden="true" /> Volver al plano
        </a>
        {content}
      </div>
    </section>
  );
}
