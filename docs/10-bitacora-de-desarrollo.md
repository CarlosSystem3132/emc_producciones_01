# Bitácora de desarrollo

## Plataforma Comercial EMC Expo El Alto 2027

Registro cronológico de avances. Fuente de verdad del negocio: `docs/00`–`docs/09`.
Estado y decisiones por fase: `backend/README.md`.

---

## 01-dic-2026 — Fase 1 (núcleo comercial) implementada y validada

**Base:** Fase 0 ya estaba implementada y validada (ver `AGENTS.md`). Se continuó
con la Fase 1 según `docs/09-plan-de-desarrollo.md` §1, sin adelantar otras fases.

### Qué se encontró al revisar la Fase 1

- La capa de servicios existía y era coherente con los documentos (stands con máquina
  de estados y bloqueo atómico, pricing, reservas con venta directa, leads, empresas,
  duplicados, asignación, usuarios, ajustes, cola de envíos, notificaciones) y la
  migración de ajuste ya estaba aplicada.
- Faltaba toda la capa HTTP: `main.py` solo registraba `health`, `auth` e `internal`;
  no existía el módulo `imports` (AF-05) ni las pruebas de los criterios de salida.

### Qué se construyó

1. **Módulo `imports`** (AF-05): carga `.xlsx`/`.csv` (máx. 5 MB) con mapeo de
   columnas, validación y normalización por fila, detección de duplicados contra la
   base y dentro del archivo, vista previa, confirmación (empresas + contactos),
   plantilla descargable y archivo de errores. Asignación por equidad o al elegido;
   la cartera de un ejecutivo queda a su nombre.
2. **Routers de la Fase 1** (`/v1/admin/*`, `/v1/exec/*`) delgados sobre los servicios
   existentes: usuarios, ejecutivos (carga/métricas/perfil/desempeño), asignación,
   ajustes/rubros/evento, zonas/stands (CRUD, transiciones, historial, precio masivo,
   habilitar/inhabilitar), paquetes, empresas y contactos, oportunidades (ficha con
   actividades, primer contacto, etapas, descartar, descuentos), reservas y ventas
   (vender, liberar, cancelar venta, venta directa), importación, duplicados y auditoría.
   - Las acciones de la ficha del lead se definen UNA vez y se montan en ambos
     prefijos (sin duplicar código); la propiedad se valida en el servicio.
   - Paginación por cursor (`core/pagination.py`) para todas las listas.
3. **Pruebas de los criterios de salida** (`tests/`): 10 intentos simultáneos sobre un
   stand dan 1 éxito; permisos negativos entre ejecutivos (leads, reservas, empresas,
   importaciones, rutas admin, presidencia solo lectura); 5 empresas importadas con
   duplicados y filas inválidas; plus máquina de estados, venta directa todo-o-nada,
   regla de precio, normalización de nombres y auditoría. **68 pruebas en verde**
   contra PostgreSQL 16 real (embebido, sin Docker); ruff y mypy limpios.

### Correcciones encontradas sobre el código existente

1. **Guardián de roles invertido** (`core/deps.py`): `require_roles("admin")` aceptaba
   a cualquier rol. Ahora el requisito se cumple por el rol indicado o por `admin`.
2. **Normalización de razón social** (`companies/service.py`): «S.R.L.» se convertía
   en «s r l» y el sufijo nunca se eliminaba; los duplicados no coincidían.
3. **Venta directa** (`reservations/service.py`): el emparejamiento línea↔stand era por
   posición (`zip`) sobre listas con ordenes distintos; ahora es por id de stand.
4. **`duplicates` se importaba como paquete** en `companies/service.py` (error en
   tiempo de ejecución al detectar duplicados); ahora importa su servicio.
5. **Tipado y limpieza**: firmas sin anotar, `rowcount` de SQLAlchemy, `zip` sin
   `strict`, variables ambiguas; `mypy` pasa estricto en `app/`.

### Decisiones tomadas (pendientes de visto bueno)

1. **Duplicados en la importación:** la fila sospechosa crea la empresa en estado
   `sugerida` y su par en `duplicate_candidates` (la tabla requiere ambas empresas);
   el administrador decide. Alternativa: no crear nada y perder la cola de revisión.
2. **Descuentos sobre el tope:** solo el administrador los aplica; el ejecutivo recibe
   error indicando que lo solicite. La entidad `approvals` («solicitud al
   administrador» de `docs/04` §6.4) llega en una fase posterior con su migración.
3. **Motivo obligatorio** en todo cambio manual de estado de stand (`docs/03` §3.10).

### Pendientes / próximos pasos

- **Fase 2**: flujo público (`/v1/public/*`, Turnstile, límite de tasa, formulario con
  bloqueo), constancia PDF, WhatsApp, avisos, paneles y workflows n8n.
- Confirmación del dueño: dataset `docs/data/stands-52.json` (los 6 stands que el sitio
  muestra como reservados se registrarán con venta directa una vez validado).
- Registrar las ventas de los stands `site_reserved` con venta directa al validar el dataset.
