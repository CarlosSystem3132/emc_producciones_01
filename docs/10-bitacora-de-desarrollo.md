# Bitácora de desarrollo

## Plataforma Comercial EMC Expo El Alto 2027

Registro cronológico de avances. Fuente de verdad del negocio: `docs/00`–`docs/09`.
Estado y decisiones por fase: `backend/README.md`.

---

## 02-dic-2026 — Fase 3 (backend): plantillas, documentos y difusión

**Base:** Fase 2 verificada. Alcance: `docs/09` §1 Fase 3 («Documentos y
difusión») en backend, según `docs/03` §3.13–§3.15, §4.7–§4.8, `docs/07` §5–§6
y los flujos AF-06/07/08/15 de `docs/06`.

### Implementado

1. **Modelo y migración** (`a7c3e5f1b2d4`): tablas `campaigns` y `approvals`;
   `outbound_messages.campaign_id`/`document_id` pasan a claves foráneas.
2. **Bloques** (`documents/blocks.py`): lista blanca de variables (`docs/07`
   §5), saneamiento (`texto` escapa HTML; `texto_formato`/`clausula` solo
   etiquetas permitidas), rechazo de `{% %}` y variables ajenas, `block_locked`
   y `block_unknown`, cláusulas vacías de contrato.
3. **Plantillas** (`templates/`): CRUD, publicar/restaurar versiones,
   predeterminada, duplicar, archivar, vista previa (PDF con datos de muestra o
   correo) y tema editable (`GET/PUT /v1/admin/layouts/theme`).
4. **Documentos** (`documents/`): asistente «Nuevo documento» (AF-07) con
   snapshot de `docs/07` §5, estados `borrador|en_revision|aprobado|enviado|
   anulado`, `approvals` + notificación al «Enviar a revisión», aprobación con
   comentario, envío por correo (AF-08, cola + `outbound-ready`), enlace
   firmado de 7 días para WhatsApp (`/v1/public/shared/{id}`), descarga con
   marca de agua BORRADOR en contratos no aprobados y `preview` sin guardar.
5. **Campañas** (`campaigns/`): CRUD, previsualización de destinatarios con
   motivos de exclusión, programación por lotes (ventana 08:30–18:00 lunes a
   sábado, lotes 8–12, intervalos 20–40 min, tope diario), prueba, pausa/
   reanudación/cancelación, cola de envíos con cancelación, lista de exclusión
   (AF-15) y cuentas de envío con prueba. `POST /v1/internal/campaigns/
   followups` (N2 único por empresa) y workflow n8n `followups_n2`.
6. **Invitación desde cartera** (AF-06): `POST /v1/exec/companies/invite`.
7. **Semillas:** plantillas por defecto de los 6 tipos con las estructuras del
   anexo §6; el contrato nace en Borrador con cláusulas vacías (bloqueadas).

### Correcciones de diseño (misma entrega)

- `invitacion.html.j2` recibe los textos editables como `bloques`
  (`docs/07` §6.7); el contenido inicial vive en
  `templates/layouts/expoinco/invitacion_blocks.json` (fuente única también
  para `design/render_test.py`). El render test sigue en verde: 4 PDF de 1
  página (Carta y A4), desborde y seguridad OK — sin cambios visuales.
- `publish_version` sanea los bloques además de validarlos.

### Verificación

Pruebas funcionales nuevas (bloques, saneamiento, cláusulas, ciclo de estados,
marca de agua, invitación comercial, plantillas, tema, segmentos con
exclusiones, idempotencia de campañas, exclusión, N2 único, cola y cuentas) en
verde junto con las existentes; `ruff` y `mypy` estricto limpios.

### Pendientes

- Frontend de las pantallas §3.13/§3.14/§3.15/§4.7/§4.8 (en curso en esta
  entrega) y prueba de salida con el dueño («invitación a las 5 empresas…
  contrato borrador aprobado»).
- Salida a producción de la Fase 2 (cuentas del dueño).

---

## 02-dic-2026 — Corrección: semillas en Docker (dataset de stands)

**Problema reportado por el dueño:** `docker compose exec api python -m
app.seeds.seed` fallaba y el plano del frontend salía vacío.

**Causa raíz:** `app/seeds/seed.py` resolvía el dataset como
`parents[3]/docs/data/stands-52.json`; dentro del contenedor el código vive en
`/srv/api/app/seeds/`, así que buscaba `/srv/docs/data/stands-52.json`, y el
`Dockerfile` (contexto `./backend`) nunca copiaba `docs/` a la imagen.
`FileNotFoundError` → 0 stands → `GET /v1/public/stands` devolvía `[]`.

**Corrección (misma entrega):**

1. `seed.py` resuelve el dataset por candidatos: `EMC_STANDS_JSON` →
   `data/stands-52.json` horneado en la imagen → `docs/data/` del repositorio,
   con error que lista las rutas probadas.
2. `backend/Dockerfile` hornea `docs/data/stands-52.json` en
   `/srv/api/data/stands-52.json`; el contexto de construcción pasa a la raíz
   del repo (`docker-compose.yml` y `render.yaml` con `dockerContext: .`) y se
   añade `.dockerignore` que aligera el contexto sin excluir el dataset.
3. `docs/11` §2 (flujo de actualización con comandos) y `backend/README.md`
   actualizados.

**Verificación:** suite completa en verde (107 pruebas, incluidas las de
semillas: idempotencia, distribución de 52 stands y no pisado de estado) y
`ruff` limpio. Todos los stands se crean `disponible` y habilitado; una
re-ejecución no toca el estado (lo gobierna la máquina de estados).

---

## 02-dic-2026 — Fase 2 (completado): verificación, panel del administrador y Presidencia

**Base:** el último commit heredado decía «Correcciones al backend y frontend,
pendiente de comprobación». Esta entrega lo verifica contra `AGENTS.md`,
`docs/09` §1 y `docs/03`, y completa los pendientes de la Fase 2 que la bitácora
señalaba: §4.5–§4.11 del ejecutivo, panel administrador básico (§3) y pantalla
de Presidencia (§5). Detalle ampliado: `docs/11-informe-fase-2-y-despliegue-docker.md`.

### Correcciones encontradas al verificar

1. **Pruebas con PostgreSQL embebido** (`tests/embedded_pg.py`): un
   `postmaster.pid` huérfano de una ejecución interrumpida dejaba la suite
   entera en error (`pg_ctl stop/status` fallaban). Ahora `stop()` retira el pid
   muerto y continúa; el resto de errores sigue siendo fatal.
2. **Sincronización de stands** (`app/seeds/seed.py`): `seed_stands` reescribía
   `status`/`enabled` en cada ejecución y habría borrado ventas y reservas
   reales sin `stand_events` ni `audit_log` (regla 8). El estado ahora se fija
   solo al crear el stand (`upsert_by(..., create_only=...)`); la re-ejecución
   sincroniza únicamente el catálogo. Cubierto por
   `test_las_semillas_no_pisan_el_estado_de_los_stands`.
3. **Frontend:** `LoginForm.tsx` usaba `ApiError.userMessage` (inexistente en el
   cliente del panel); `RequestForm.tsx` importaba `Selection` del módulo
   equivocado (rompía el chequeo de tipos); `api.ts` tipaba `companyContacts`
   como `PageOut<unknown>` en vez de `ContactOut[]`; el comentario de cabecera
   de `types.ts` contenía `modules/*/schemas.py` y el `*/` cerraba el bloque de
   comentario (error de parseo para `tsc`).
4. **`panel.css`:** las pantallas usaban clases sin definir (`btn-dark`,
   `btn-sm`, `panel-badge` + `estado-*`, `panel-filters`, `panel-form-grid`,
   `panel-notice`, `panel-notif-list`, `panel-bars`, `panel-charts`,
   `panel-import-rows` + `fila-*`); añadidas, y el menú lateral ahora sí
   colapsa en móvil (`.panel-sidebar.open`).

### Completado de la Fase 2

1. **«Mis reportes» (§4.10):** API `GET /v1/exec/reports?desde&hasta`
   (ocupación general de solo lectura, oportunidades propias por etapa,
   actividad por día, ventas del período y progreso frente a la meta; solo
   cartera propia) y pantalla `/panel/reportes` con filtros de fecha y CSV.
2. **Menú lateral por rol** (§0.2): menús distintos para administrador (§3),
   ejecutivo (§4) y Presidencia (§5); `/panel/oportunidades` y `/panel/plano`
   enrutan por rol sobre los mismos componentes de página.
3. **Presidencia (§5, solo lectura):** Inicio, Ocupación (plano del sitio +
   tablas por estado/zona/tipo), Ventas, Embudo (conversión por etapa),
   Ejecutivos y Comunicados. La API amplió el dashboard con `ventas_detalle`
   (ventas por paquete y por rubro — ambas suman el monto vendido — y
   proyección lineal simple al evento desde la primera venta).
4. **Panel administrador básico (§3)** sobre los endpoints existentes:
   Empresas (§3.3), Importar (§3.4), Duplicados (§3.5), Oportunidades (§3.7),
   Ejecutivos (§3.8), Asignación (§3.9), Plano e inventario (§3.10), Paquetes
   (§3.11), Reservas y ventas con venta directa (§3.12), Chat y FAQ (§3.18),
   Comunicados (§3.19), Configuración (§3.21) y Auditoría (§3.22). No se
   tocaron pantallas de fases posteriores (Plantillas/Documentos = Fase 3,
   Prospección/Agentes = Fase 4, Reportes/Alertas = Fase 5).

### Verificación

- **Backend:** **107 pruebas en verde** contra PostgreSQL 16 real; `ruff` y
  `mypy` estricto limpios.
- **Frontend:** `astro build` → **28 páginas** sin errores (sitio público,
  solicitud, 15 pantallas de panel y 5 de Presidencia); `tsc --noEmit` sobre el
  proyecto **sin errores**.

### Pendientes / próximos pasos

- **Salida a producción** (criterio de salida de `docs/09` §1): despliegue según
  `docs/08` y la guía de `docs/11` §3; cliente de prueba recibe el correo vía
  n8n y el bloqueo se libera solo con n8n detenido. Requiere las cuentas del
  dueño.
- Huecos de contrato detectados en la revisión (mejoras de API, no bloquean el
  uso): `GET /v1/admin/leads` no incluye `items` por fila (el panel hidrata con
  el detalle); `GET /v1/admin/reservations` no expone `stand_code`/`company_name`
  (el ejecutivo sí, vía `_detail_rows`); `bulk-reassign`, `ResolveRequest` y
  `PackagePatch` sin campo `reason`; sin `GET /v1/admin/companies/{id}`; sin
  edición/orden de rubros (solo alta); sin estado «borrador» en comunicados; sin
  `PATCH` de contactos (editar/principal/correo inválido); sin fecha en
  `HistoryRow`; `users.service._profile_dict` descarta `null` (no se puede
  vaciar `public_email`/`sales_goal`); la auditoría de `release`/`cancel_sale`
  no escribe `entity="reservations"` (el Historial de la ficha queda parcial).
- Pendientes del dueño ya señalados: dataset `stands-52.json` y ventas
  `site_reserved`, nombre del evento, decisiones de la Fase 2 y flujo «Convertir
  en lead» de las conversaciones (§3.18, hoy exige datos que el chat no captura).

---

## 02-dic-2026 — Fase 2 (frontend): acceso, panel del ejecutivo y restablecimiento de contraseña

**Base:** el flujo público de la Fase 2 ya estaba conectado (arriba). Siguiente\ entregable de `docs/09` §1: los **paneles Astro**.

### Huecos del backend encontrados al tipar el panel

1. **La ficha no exponía la línea de tiempo** que pide `docs/03` §4.4 («Actividades,
   etapas, documentos, envíos, avisos del sistema»): solo existía
   `POST /leads/{id}/activities`, sin lectura. Se añadió
   **`GET /v1/{admin|exec}/leads/{id}/timeline`** (`leads.service.lead_timeline`)
   que une `activities`, `documents`, `outbound_messages` y `stand_events`, con
   las claves de `TimelineEntryOut` y orden descendente. Se carga por separado
   del detalle para no penalizar el listado.
2. **La fila de «Mis oportunidades» no traía el contacto** que pide §4.2. Se
   amplió `LeadOut` con `contact_name`, `contact_email`, `contact_whatsapp` y
   `contact_phone`, rellenados por lote en el listado y uno a uno en el detalle.
3. **`docs/04` §6.2 especificaba `/password/forgot` y `/password/reset` y no
   existían**: el panel no se puede usar si alguien olvida la contraseña. Se
   implementaron con un **enlace firmado** (`SIGNING_SECRET`, vigencia 1 h), sin
   tabla nueva, siguiendo el patrón de `sign_document_token`. «Olvidé mi
   contraseña» responde siempre con el mismo mensaje (no revela qué correos
   están registrados) y encola el correo en `outbound_messages` para n8n. Ambas
   rutas limitan la tasa por IP. **Es lo único de esta entrega que cambia el
   comportamiento del backend.**

### Qué se construyó en el frontend

1. **Base común de paneles** (`src/lib/panel/`, `src/layouts/PanelLayout.astro`,
   `src/components/panel/PanelShell.tsx`): cliente autenticado con refresh por
   cookie httpOnly (`credentials: 'include'`), reintento único ante 401 y
   redirección al acceso si la sesión murió; barra superior con búsqueda global,
   campana de notificaciones y menú de usuario; menú lateral por rol; banner de
   comunicados vigentes; y aviso de **cambio obligatorio de contraseña** en el
   primer ingreso (docs/03 §0.2 y §2).
2. **Acceso** (`/panel/login`, `/panel/restablecer`, `LoginForm.tsx`): los tres
   estados de `docs/03` §2 en una vista — inicio de sesión con mostrar/ocultar
   contraseña, «¿Olvidaste tu contraseña?» y restablecimiento con el enlace
   firmado del correo.
3. **Inicio** (`/panel`, `ExecHome.tsx`, §4.1): tarjetas (oportunidades activas,
   nuevas sin contactar, propuestas, reservas, ventas, monto vendido), «Hoy»
   con acciones vencidas y próximas, alertas, comunicados vigentes y accesos
   rápidos.
4. **Mis oportunidades** (`/panel/oportunidades`, `ExecLeads.tsx`, §4.2): pestañas
   por etapa, fila con código, empresa, contacto, stands, etapa, días sin
   actividad y próxima acción, y las acciones de un clic de §4.2 («Contacté por
   WhatsApp», «WhatsApp», «Llamar», «Correo», «Registrar actividad»). El
   **seguimiento manual** de §4.3 es un filtro de la misma tabla (oportunidades
   sin correo, WhatsApp ni teléfono).
5. **Ficha de la oportunidad** (`/panel/oportunidad?id=…`, `LeadDetail.tsx`, §4.4):
   encabezado, empresa y contacto, stands con precio aplicado, descuento y total,
   acciones (registrar actividad, cambiar etapa —«Descartado» exige motivo—,
   ajustar descuento, primer contacto, descartar) y la **línea de tiempo**
   unificada. «Generar documento», «Reservar stand», «Registrar venta» y
   «Liberar stand» llegan con la Fase 3 y el módulo de reservas del panel.
6. **`src/styles/panel.css`**: tema claro propio de los paneles, en un módulo
   aparte del sitio público.

### Nota sobre el enrutado

La build es estática (`output: "static"`), así que la ficha usa
`/panel/oportunidad?id=…` en vez de `/panel/oportunidad/[id]`: el id solo existe
en el navegador y se lee al montar (`LeadDetailPage.tsx`).

### Verificación

- **Frontend:** `astro build` → **7 páginas generadas** (`/`, `/solicitud` y las
  cinco del panel) sin errores.
- **Backend:** **95 pruebas en verde** (92 + rubros públicos + línea de tiempo +
  restablecimiento de contraseña), `ruff` y `mypy` limpios.

### Pendientes / próximos pasos

- Terminar el panel del ejecutivo: §4.5 «Mi cartera» (alta, importación,
  invitaciones), §4.6 «Plano y reservas», §4.7 «Documentos» (Fase 3), §4.8
  «Plantillas», §4.9 «Notificaciones» como pantalla, §4.10 «Mis reportes» (la API
  aún no expone `/v1/exec/reports`) y §4.11 «Mi perfil».
- Panel administrador básico (docs/03 §3) y pantalla de presidencia (§5).
- **Salida a producción** (criterio de salida de `docs/09` §1).

---

## 01-dic-2026 — Fase 2 (frontend): flujo público conectado a la API

**Base:** el backend de la Fase 2 ya estaba completo y en verde (arriba), pero el
frontend no consumía la API: `frontend/src` tenía una sola página (`index.astro`),
`InteractivePlano.tsx` llevaba los 52 stands y su disponibilidad **escritos a
mano** y `grep 'fetch(|axios|/v1/'` sobre `frontend/src` no devolvía nada.

### Qué se construyó

1. **Catálogo público y contrato.** `src/lib/` con `types.ts` (los tipos de
   `/v1/public/*`), `api.ts` (cliente tipado que traduce `application/problem+json`
   a `ApiError` con `code` estable), `selection.ts` (bandeja de selección,
   opción de compra y total referencial) y `form.ts` (países, departamentos y
   validación de cliente).
2. **Plano conectado (`InteractivePlano.tsx`, docs/03 §1.1).** Los datos salen de
   `GET /v1/public/stands` y `/v1/public/packages`; refresco cada 12 s; filtros de
   zona, tipo y «solo disponibles»; leyenda con los colores de estado de
   `docs/03` §0.1; ficha con código, zona, tipo, superficie, precio y beneficios
   estándar; selección múltiple (máx. 4) con opción de compra por stand y total
   referencial («el precio del paquete o el del stand, sin sumarlos»); «Ver
   paquetes» y «Reservar» → `/solicitud`. Si un stand de la selección cambia de
   estado, se quita solo y avisa «Este stand ya no está disponible».
3. **Formulario de solicitud (`RequestForm.tsx`, AF-01).** Los 14 campos de
   `docs/03` §1.2 con validación de cliente + servidor, honeypot, Turnstile
   (opcional sin `PUBLIC_TURNSTILE_SITEKEY`), `Idempotency-Key` estable por
   intento, y traducción de errores: 409 → «vuelve al plano» marcando el stand
   (los códigos salen de `errors`), 429 → «demasiados intentos», el resto a la
   acción sugerida por campo.
4. **Confirmación (`ConfirmationPanel.tsx`, docs/03 §1.3).** Código de solicitud,
   cuenta regresiva del bloqueo, ejecutivo asignado, «Descargar constancia (PDF)",
   «Escribir a mi ejecutivo por WhatsApp» y el aviso literal de §1.3.
5. **Formulario corto (`ShortLeadForm.tsx`)** compartido por el botón de WhatsApp
   (AF-03) y «Dejar mis datos» del chat (AF-09), con el `wa.me` del ejecutivo y
   botón «Abrir WhatsApp» si el navegador bloquea la apertura automática.
6. **WhatsApp flotante (`WhatsAppFloat.tsx`)** reutilizando el botón y el tooltip
   que ya tenía `index.astro`, pero abriendo el formulario corto en vez de saltar
   directo a `wa.me`. **Chat flotante (`ChatWidget.tsx`)** con bienvenida, caja de
   500 caracteres, sugerencias rápidas, «escribiendo…", «Dejar mis datos»,
   «Nueva conversación», aviso y degradación `accion_ui`.
7. **Página `/solicitud`** (`src/pages/solicitud.astro` + `RequestFormApp.tsx`) y
   `src/styles/emc-ui.css`: los estilos de la Fase 2 en un módulo aparte para no
   tocar `global.css`, reutilizando los tokens y las clases del plano que ya
   existían (`.venue-frame`, `.stands-filter-group`, `.stand-filter-btn`, …).

### Correcciones y complementos al backend (mismos contratos que consume el frontend)

1. **`GET /v1/public/rubros` (nuevo):** el formulario exige elegir rubro
   (`docs/03` §1.2) pero el catálogo solo existía en `/v1/admin/settings/rubros`,
   con rol `admin`. Expone solo los activos y solo `id` y `name`.
2. **`GET /v1/public/stands` ahora incluye `id`:** sin el UUID no se podía enviar
   `stands[].stand_id`. Se añadió también `map` (`x`, `y`, `tx`, `ty`) y `sector`,
   con lo que el plano se dibuja desde la API y **desaparece la tabla de 52
   coordenadas duplicada** en el frontend (una sola fuente de verdad:
   `docs/data/stands-52.json` → semillas → API → plano).
3. **`GET /v1/public/packages` ahora incluye `id`:** por el mismo motivo, para
   `stands[].package_id`.

### Verificación

- **Frontend:** `astro build` → 2 páginas generadas (`/` y `/solicitud`) sin
  errores. El prerender de Astro obligó a blindar el acceso a `sessionStorage`
  en el chat (no existe en el servidor).
- **Backend:** **93 pruebas en verde** (92 + 1 nueva de rubros públicos), `ruff`
  y `mypy` limpios. La prueba nueva limpia el rubro que crea: la base se
  comparte y `test_seeds.py` cuenta los rubros absolutamente.
- **Contrato en vivo:** API levantada contra PostgreSQL 16 real y recorrido
  completo por HTTP: `GET /stands` (52 filas con `id`/`map`), `/packages` (3),
  `/rubros` (26), `/event`; `POST /requests` → `EMC-00001` con ejecutivo, enlace
  de constancia y `wa.me`; el stand queda `bloqueado_temporal` (51+1);
  `GET …/constancia` → **PDF de 60 959 bytes**; `POST /whatsapp-leads` →
  `EMC-00002` con `wa.me`; `POST /chat` → respuesta FAQ con `session_id`; y
  `POST /requests` sobre el stand ocupado → **409 `stand_conflict`** con
  `errors = { stands: "01" }`.
- **Hallazgo corregido gracias al recorrido en vivo:** el formulario leía las
  **claves** de `errors` para marcar el stand en conflicto, pero la API devuelve
  los códigos en los **valores**. Quedó usando `Object.values`.

### Decisión técnica

El Node del entorno (22.23.1) es anterior al mínimo que exige Astro 7
(`>=22.23.4`), así que el build se ejecutó con un Node 24.23.0 descargado en
`.openclaw/tmp/nodejs` (solo para verificar; `frontend/package.json` no cambió).

### Pendientes / próximos pasos

- **Paneles Astro:** panel del ejecutivo (docs/03 §4) y panel administrador
  básico, más la pantalla de acceso de §2. Sigue faltando la **salida a
  producción** (criterio de salida de `docs/09` §1): despliegue en Render +
  Northflank y el correo real enviado por n8n.
- Los pendientes del dueño ya señalados: dataset de stands, ventas
  `site_reserved`, nombre del evento, y el flujo «Convertir en lead» de las
  conversaciones.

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
