# Bitácora de desarrollo

## Plataforma Comercial EMC Expo El Alto 2027

Registro cronológico de avances. Fuente de verdad del negocio: `docs/00`–`docs/09`.
Estado y decisiones por fase: `backend/README.md`.

---

## 01-dic-2026 — Fase 2 (backend): flujo público, comunicación y endpoints internos

**Base:** Fase 1 validada (arriba). El último commit había dejado «la fase 2 para
revisar y continuar»: existían la migración de tablas de comunicación, los
modelos, el servicio de documentos y las utilidades de Turnstile/límite de tasa,
pero faltaba toda la capa HTTP pública, el chat, los avisos y los workflows.

### Qué se construyó

1. **Flujo público (`/v1/public/*`, AF-01/AF-03/AF-09):** plano con ETag y caché
   de 5 s, paquetes y evento; solicitud con Turnstile, honeypot, límite de tasa
   por IP y correo, idempotencia por `Idempotency-Key`, empresa/contacto con
   reglas de duplicados (sin fusionar), asignación, bloqueo atómico todo-o-nada,
   `lead_items` con precio congelado, constancia aprobada, correos en cola
   (confirmación con PDF + aviso al ejecutivo), notificaciones de panel y
   webhooks `hold-created`/`outbound-ready`; descarga de la constancia por URL
   firmada; formulario corto de WhatsApp con enlace `wa.me`; chat con preguntas
   frecuentes (texto completo en español + palabras clave) y degradación
   definida (`accion_ui = abrir_formulario`); alta de lead desde el chat con la
   conversación vinculada.
2. **Comunicados y panel del ejecutivo:** CRUD de comunicados con notificación y
   correo interno si es prioritario, lectura por ejecutivo, notificaciones de
   panel (listar, marcar leída, marcar todas) e inicio con tarjetas, «Hoy» y
   alertas.
3. **FAQ y conversaciones (admin):** CRUD de preguntas frecuentes, «Probar» y
   transcripción de conversaciones.
4. **Endpoints internos (docs/04 §6.6):** `holds/alert`, `holds/expire`,
   `outbound/claim` (con `claim_token`, rechequeo de exclusión y tope diario),
   `outbound/{id}/result` (reintentos 5/15/45 min, `fallido` al 3.º),
   `documents/{id}/pdf` por `claim_token`, `alerts/system`, salud extendida y
   `GET /health/automation`; cada llamada deja latido en `automation_runs`.
5. **Semillas:** layout EXPOINCO, plantilla de la constancia con su versión,
   6 preguntas frecuentes (respuestas derivadas de datos verificables), cuenta de
   envío y `fecha_fin` del evento (21–23 de abril de 2027).
6. **Workflows n8n (Fase 2):** `holds_timer`, `holds_sweep`, `dispatch_outbound`,
   `health_check` y `error_notify` en `n8n/workflows/` (ver `n8n/README.md`).

### Correcciones encontradas sobre el código existente

1. **Dependencias faltantes:** `requirements.txt` no incluía `jinja2`,
   `weasyprint` ni `segno` (el módulo de documentos los importa).
2. **`documents/render.py`:** la raíz del repositorio se resolvía un nivel
   menos y los layouts EXPOINCO no se encontraban.
3. **Asignación equitativa:** el desempate comparaba `datetime.min` sin zona con
   marcas timezone-aware (`TypeError` con ejecutivos sin leads).
4. **Contacto del formulario (AF-01):** ahora los datos del envío actualizan el
   contacto encontrado; antes solo se rellenaban campos vacíos y la constancia
   podía enviarse al correo antiguo.

### 24 pruebas nuevas (92 en verde, ruff y mypy limpios)

AF-01 completo (incluidos 10 solicitudes simultáneas → 1 éxito y 9 × 409 sin
huérfanos, idempotencia, honeypot, límite de tasa), constancia PDF con token
firmado, AF-03, AF-09 (FAQ, degradación, lead desde el chat), despacho de la cola
(claim exclusivo, resultado, reintentos, exclusión rechequeada), PDF interno por
`claim_token`, alertas deduplicadas y latido de automatización, comunicados,
notificaciones, inicio del ejecutivo y FAQ de administración.

### Decisiones pendientes de visto bueno (ver backend/README.md §Decisiones de la Fase 2)

Idempotencia vía `outbound_messages.solicitud:{clave}`; honeypot → 422
`invalid_request`; límites de tasa públicos (5/IP/10 min, 3/correo/día);
`outbound_messages.company_id` nullable para mensajes internos (migración
`f2a1b2c3d4e5`); FAQ con desempate por número de palabras clave.

### Pendientes / próximos pasos

- **Paneles Astro** de la Fase 2 (panel del ejecutivo y administrador básico) y
  luego la salida a producción (criterio de salida de `docs/09` §1).
- Los pendientes del dueño ya señalados: dataset de stands, ventas `site_reserved`,
  nombre del evento, y la definición del flujo «Convertir en lead» de las
  conversaciones.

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
