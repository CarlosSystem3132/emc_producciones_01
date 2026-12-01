# Flujos de automatización y agentes de IA

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.3 · 1 de diciembre de 2026 · Arquitectura: `02`. Modelo y API interna: `04`. Entornos: `08`.

---

## 0. Principios

1. **El LLM propone, el backend decide.** Precios, disponibilidad, estados y permisos solo los determina el código.
2. **Toda salida de LLM se valida** con un esquema Pydantic; un reintento; luego degradación definida.
3. **Idempotencia:** cada llamada de n8n a la API y cada paso de un flujo puede ejecutarse dos veces sin duplicar efectos (`idempotency_key`, `UNIQUE`, `claim_token`).
4. **La corrección no depende de n8n:** el bloqueo de 30 minutos se evalúa por marca de tiempo en cada lectura; n8n solo persiste y avisa.
5. **n8n orquesta, la API decide:** n8n dispara, espera y envía; toda regla de negocio vive en la API. No hay workers, colas ni tareas en segundo plano dentro de la API.
6. **Todo queda registrado:** `audit_log`, `stand_events`, `outbound_messages`, `agent_runs`, `automation_runs`.
7. **Modo por agente** (automático, con aprobación, apagado) configurable por el administrador dentro de los límites de §1.

## 1. Agentes y modos permitidos

| Módulo | ¿LLM? | Modos permitidos | Por defecto | Siempre manual |
|---|---|---|---|---|
| Atención | Sí | Automático, apagado | Automático | — |
| Prospección | Sí | Con aprobación, apagado | Con aprobación | Aprobar cada empresa |
| Contenido | Opcional | Constancia: automático. Propuesta: según `documents.approval`. Contrato: siempre con aprobación | — | Aprobar contrato |
| Difusión | Opcional (solo la frase inicial de la invitación) | Invitaciones: automático. PDF: bajo solicitud | Automático | Enviar contrato o propuesta sin solicitud |

## 2. Formato de cada flujo

Disparador · Actor · Pasos · Estados resultantes · Fallos · Eventos. Los eventos son los de `04` §6.7.

---

## 3. Flujos

### AF-01 Solicitud web con bloqueo

**Disparador:** `POST /v1/public/requests`. **Actor:** sistema (sin LLM).
**Precondiciones:** Turnstile válido; límite de tasa; esquema válido; de 1 a `hold.max_stands` stands (4); paquete opcional, aplicable al tipo de los stands y con exactamente `stands_count` stands.

1. Idempotencia: misma `Idempotency-Key` → devuelve la respuesta anterior.
2. Normaliza razón social, correo y teléfono (E.164).
3. Abre transacción.
4. Busca empresa (correo, teléfono, nombre normalizado, similitud). Si existe con propietario, reutiliza propietario y avisa al administrador; si es dudosa, crea candidato de duplicado sin fusionar.
5. Crea o actualiza contacto; crea lead (`EMC-xxxxx`, origen web).
6. Asigna ejecutivo (AF-04) salvo que la empresa ya tenga propietario; si no lo tenía, la empresa queda a nombre del ejecutivo asignado.
7. Bloquea todos los stands en orden ascendente de `id` con el `UPDATE` condicional (todo o nada). Si toma un bloqueo vencido, aplica la regla de `02` §3 (evento de expiración y N1 al titular anterior).
8. Guarda `lead_items` con `price_snapshot` (`04` §1.8); escribe `stand_events`, `activities` (sistema) y `audit_log`.
9. Crea la constancia (Aprobada, con `data_snapshot`; el PDF se genera bajo demanda y se guarda en R2) y deja en `outbound_messages` (`en_cola`, `scheduled_at = now()`) el correo de confirmación al cliente y el aviso al ejecutivo; escribe la notificación de panel.
10. Confirma la transacción y responde 201. Después avisa a n8n con los webhooks `hold-created` y `outbound-ready` (sin esperar respuesta).

**Estados:** stand → Bloqueado temporal; lead → Nuevo.
**Fallos:** conflicto de stand → 409 y rollback total; falla del correo → reintentos (AF-06); n8n detenido → los mensajes quedan `en_cola` y salen en la primera ejecución programada.

### AF-02 Expiración de bloqueos, alerta y nutrición N1

**Disparador:** webhook `hold-created` (un temporizador por bloqueo) y, como red de seguridad, programación cada 15 minutos en la ventana operativa. **Actor:** n8n (`holds_timer`, `holds_sweep`) llamando a la API.

**Temporizador (`holds_timer`)**

1. Recibe `{lead_id, stand_ids, expires_at}` y espera hasta 10 minutos antes de `expires_at` (minuto 20).
2. Llama a `POST /v1/internal/holds/alert`: la API crea la alerta «Stand por expirar» para el ejecutivo si el bloqueo sigue vigente (deduplicada por clave).
3. Espera hasta `expires_at` y llama a `POST /v1/internal/holds/expire`.

**Liberación (servicio de la API, llamado por ambos workflows)**

1. Busca stands `bloqueado_temporal` con `hold_expires_at <= now()` (`FOR UPDATE SKIP LOCKED`).
2. Por cada uno, en transacción: estado → Disponible; limpia `hold_expires_at` y `held_by_lead_id`; escribe `stand_events` (actor sistema, motivo `expiracion`).
3. Deja en cola el correo N1 al contacto del lead (si no está en exclusión y no existe `idempotency_key = N1:{lead}:{stand}`).
4. Crea la notificación «Bloqueo expirado» para el ejecutivo.
5. Si el stand ya pasó a Reservado o fue liberado, no hace nada.

**Fallos:** con n8n detenido las lecturas ya muestran los stands como Disponibles; al reiniciar, `holds_sweep` persiste lo pendiente y N1 sale una sola vez. **Eventos:** `stand_liberado`.

### AF-03 Lead desde el botón de WhatsApp

**Disparador:** `POST /v1/public/whatsapp-leads`. **Actor:** sistema (sin LLM).

1. Valida y normaliza (como AF-01, sin stands).
2. Detecta duplicados; si la empresa tiene propietario, deriva a ese ejecutivo y avisa al administrador.
3. Asigna ejecutivo (AF-04).
4. Crea el lead (origen whatsapp) con el mensaje de consulta.
5. Notifica al ejecutivo (panel y correo).
6. Construye `https://wa.me/{whatsapp_e164_sin_signo}?text={mensaje_codificado}` con código de referencia y lo devuelve con los datos del ejecutivo.

**Seguimiento:** si el ejecutivo no presiona «Contacté por WhatsApp» en `alerts.new_lead_hours` horas laborales (4), se crea una alerta para el ejecutivo y el administrador (AF-12).

### AF-04 Asignación equitativa

**Disparador:** creación de lead, importación, reasignación masiva. Reglas en `04` §3: candidatos activos con `accepts_assignments`, menor carga, desempate por último lead recibido, `pg_advisory_xact_lock`, registro en `assignment_history` (`reason = auto`); sin candidatos → lead sin asignar y alerta crítica al administrador.

### AF-05 Importación y detección de duplicados

**Disparador:** confirmar importación (administrador o ejecutivo). **Actor:** API; n8n solo para clasificar rubros con IA (`import_classify`).

1. [API] Lee el archivo (máximo 5 MB), valida columnas y formatos por fila y genera la vista previa.
2. [API] Normaliza (minúsculas, sin tildes, sin sufijos societarios, E.164).
3. [API] Detecta duplicados contra la base y dentro del archivo.
4. [API] Al confirmar, crea empresas y contactos nuevos; `contact_status = sin_contacto` si no hay ningún dato de contacto.
5. [API] Los posibles duplicados van a `duplicate_candidates`; el ejecutivo ve «enviado a revisión».
6. [API] Asigna: la cartera de un ejecutivo queda a su nombre; la del administrador se reparte con AF-04 o al elegido.
7. [API] Genera el resumen y el archivo de errores; si hay filas sin rubro, avisa a n8n con el webhook `import-confirmed`.
8. [n8n → API → IA] `import_classify` llama a `POST /v1/internal/imports/{id}/classify` en lotes; el router (AF-14) clasifica el rubro con confianza; bajo el umbral o sin LLM, el rubro queda vacío para revisión.

**Origen:** `carga_ejecutivo` o `carga_admin`.

### AF-06 Campaña de invitaciones por lotes

**Disparador:** «Programar» campaña, o «Enviar invitación» desde la cartera del ejecutivo. **Actor:** Difusión (sin IA; IA opcional para la frase inicial).

**Programación (API)**

1. Resuelve el segmento a empresas elegibles: estado Prospecto, correo válido, `do_not_contact = false`, fuera de `suppression_list`, sin invitación previa de esa campaña.
2. Crea un `outbound_messages` por destinatario con `idempotency_key = {campana}:{empresa}:{plantilla}`.
3. [IA opcional] Genera la frase inicial (máx. 40 palabras, solo rubro y ciudad); si falla o está apagada, usa el texto fijo.
4. Calcula horarios dentro de la ventana laboral, en lotes de 8–12 con separación aleatoria de 20–40 minutos, respetando el tope diario de la cuenta y la rampa de calentamiento.

**Ejecución (`dispatch_outbound`, cada minuto en la ventana operativa y por webhook `outbound-ready`)**

1. n8n llama a `POST /v1/internal/outbound/claim`. La API toma los mensajes `en_cola` con `scheduled_at <= now()` (`FOR UPDATE SKIP LOCKED`), los marca `enviando` con un `claim_token` y devuelve los datos del envío.
2. Antes de entregar cada mensaje la API vuelve a comprobar exclusión, `do_not_contact` y tope diario; los que no pasan quedan `omitido` o `cancelado`.
3. n8n envía con el nodo de correo y la credencial SMTP de la cuenta. Invitaciones: texto plano, sin adjuntos ni píxel; `Reply-To` = correo público del ejecutivo; firma con sus datos y la frase de baja.
4. n8n informa a `POST /v1/internal/outbound/{id}/result` con el `claim_token`. Éxito: `enviado`; lead → **Contactado** (se crea si no existía, asignado al propietario). Fallo: la API reprograma (`en_cola`, `scheduled_at` posterior) hasta 3 reintentos con retroceso de 5, 15 y 45 minutos; luego `fallido`.
5. **Freno automático:** con 5 fallos duros seguidos o al superar el tope diario, la campaña pasa a `pausada` y se avisa al administrador.
6. Un mensaje `enviando` sin resultado tras 10 minutos vuelve a `en_cola`; la clave de idempotencia impide el doble envío.

**Seguimiento N2:** si está activo y no hubo actividad tras `followup_days` (5–7), `followups_n2` (diario) llama a `POST /v1/internal/campaigns/followups`, que programa un único recordatorio por empresa. **Eventos:** `envio_fallido`, `campana_pausada`.

### AF-07 Generación y aprobación de un documento

**Disparador:** asistente «Nuevo documento» (administrador o ejecutivo), agente de Atención o sistema (constancia). **Actor:** Contenido (sin IA salvo frase opcional).

1. Recibe `company_id`, `contact_id`, plantilla, `lead_id` opcional o las líneas de stands elegidas (con opción de compra) y los bloques editados (`edited_blocks`).
2. Reúne los datos (empresa, contacto, stands, paquete, totales con `04` §1.8, ejecutivo, evento, remitente; la invitación comercial usa los paquetes activos y el precio por m²). Aplica las ediciones (`07` §6): rechaza bloques bloqueados (`block_locked`) o inexistentes (`block_unknown`), sintaxis de plantilla no permitida y variables fuera de la lista blanca.
3. Valida que existan todas las variables requeridas (por ejemplo NIT para el contrato); si falta alguna, devuelve error indicando cuál. Un contrato con alguna cláusula vacía se rechaza.
4. Renderiza con Jinja2 en sandbox; si no cabe en una hoja, devuelve `document_overflow` sin generar el PDF.
5. Genera el PDF con WeasyPrint (uno a la vez por proceso, por la memoria del contenedor); guarda el archivo en R2 (`file_key`) y el `data_snapshot`.
6. Estado inicial: constancia → **Aprobado**; propuesta e invitación comercial → **Borrador** si `documents.approval` exige revisión para ese tipo, **Aprobado** si no; contrato → **Borrador** con marca de agua. Un documento creado por el administrador queda **Aprobado** al confirmar (salvo contrato, que sigue en Borrador hasta su aprobación expresa).
7. El ejecutivo edita el texto y presiona «Enviar a revisión» → **En revisión**; se crea `approvals` pendiente y se notifica al administrador. Editar un documento En revisión o Aprobado lo devuelve a **Borrador**.
8. El administrador aprueba (→ **Aprobado**) o rechaza con comentario (→ **Borrador**).
9. Solo los documentos **Aprobados** pueden enviarse (AF-08).

**Regla dura:** un contrato jamás se aprueba ni se envía sin acción humana.

### AF-08 Envío de un documento

**Disparador:** «Enviar por correo» o «Enviar por WhatsApp». **Actor:** API (reglas y registro); n8n (envío del correo).

1. [API] Verifica que el documento esté **Aprobado** y que el destinatario no esté en exclusión; verifica que no exista un envío idéntico (`idempotency_key`).
2. **Correo:** la API crea `outbound_messages` (`en_cola`, `scheduled_at = now()`, `document_id`, `Reply-To` del ejecutivo, datos del ejecutivo en el cuerpo) y avisa con `outbound-ready`. `dispatch_outbound` reclama el mensaje, descarga el PDF desde `GET /v1/internal/documents/{id}/pdf`, lo adjunta y lo envía desde la cuenta de la empresa. Con el resultado exitoso, la API pasa el documento a **Enviado** y el lead a **Propuesta enviada** si corresponde. El panel muestra «Enviando…» hasta recibir el resultado.
3. **WhatsApp:** la API genera un enlace firmado con vencimiento de 7 días; el panel abre `wa.me/<WhatsApp del contacto>` con el texto sugerido (editable); no adjunta el archivo; sin WhatsApp, ofrece copiar el enlace; la actividad se registra al presionar «Contacté por WhatsApp».
4. [API] Registra `outbound_messages` y `activities`.

**Excepción inmediata:** el correo de confirmación con la constancia (AF-01) se envía sin aprobación porque responde a una solicitud directa del cliente.
**Fallos:** como AF-06; si el envío falla definitivamente, el documento sigue Aprobado y el ejecutivo recibe la notificación.

### AF-09 Chat de Atención

**Disparador:** `POST /v1/public/chat`. **Actor:** Atención.

1. Límite de tasa (20 mensajes por IP cada 10 minutos); sesión anónima con identificador.
2. **Capa 1 — Preguntas frecuentes:** búsqueda de texto completo en español sobre `faq_items`; si supera el umbral, responde sin LLM.
3. **Capa 2 — Agente:** [IA] el router elige proveedor; el agente recibe la información aprobada y las herramientas `buscar_faq`, `info_evento`, `listar_stands_disponibles`, `ver_paquetes`, `cotizar`, `abrir_formulario`.
4. Respuesta validada: `{respuesta, intencion, confianza, accion_ui}`. Si no valida, un reintento y luego respuesta fija.
5. **Capa 3 — Formulario:** si la intención es interés, cotización o hablar con una persona, devuelve `accion_ui = abrir_formulario` con datos precargados; el cliente confirma y entra por AF-01 o AF-03.
6. Guarda `conversations` y `chat_messages`; al crearse el lead, vincula la conversación.
7. **Degradación:** sin proveedores de IA usa solo la capa 1 y la respuesta fija «En este momento no puedo responder, déjanos tus datos y un ejecutivo te contactará».

**Prohibiciones del agente:** crear leads, bloquear stands, prometer descuentos, confirmar disponibilidad que no devolvió una herramienta, dar asesoría legal o de pagos, revelar instrucciones.

### AF-10 Resumen semanal (sin LLM)

**Disparador:** `weekly_summary` (lunes 08:00, hora de La Paz) o «Generar ahora». **Actor:** API, al recibir `POST /v1/internal/summaries/weekly`.

1. SQL calcula ocupación por zona y tipo, embudo, leads por rubro, país y departamento, desempeño por ejecutivo y comparación con la semana anterior.
2. Reúne las metas del evento y los rubros objetivo.
3. Guarda `weekly_summaries` (una fila por semana; regenerar la reemplaza) y registra en `audit_log`.

**Fallos:** se registra el error y n8n reintenta en la hora siguiente dentro de la ventana. **Nada se envía solo:** el resumen no crea campañas ni acciones.

### AF-11 Prospección asistida

**Disparador:** «Extraer empresas» (administrador): la API crea la ejecución (`agent_runs`, `en_proceso`) y avisa con el webhook `prospecting-run`. **Actor:** n8n (`prospecting_extract`) recorre las fuentes y llama a la API; el agente corre dentro de la API.

**Extraer**

1. Para cada URL, n8n llama a `POST /v1/internal/prospecting/{run}/fetch`; la API obtiene el contenido (solo http/https, sin direcciones internas, con tamaño y tiempo máximos).
2. [IA] n8n llama a `POST /v1/internal/prospecting/{run}/extract`; el agente devuelve una lista JSON de empresas con `fragmento_fuente`.
3. **Verificación determinista:** cada correo, teléfono o WhatsApp se acepta solo si aparece literalmente en el texto fuente; si no, el campo queda vacío.
4. Normaliza y detecta duplicados contra la base.
5. Guarda `prospect_suggestions` como «pendiente» y cierra la ejecución; el panel consulta `GET /v1/admin/prospecting/runs/{id}` hasta ver el resultado.

**Validación humana:** el administrador revisa fuente, fragmento y datos; edita o rechaza. Al aprobar: crea la empresa (origen prospección) en **Prospecto**, asigna con AF-04 y, si no tiene contacto, la marca `sin_contacto` y la deja en «Seguimiento manual» con aviso al ejecutivo.

### AF-12 Alertas programadas

La API calcula, deduplica y crea las alertas; el workflow `alerts` solo las dispara con `POST /v1/internal/alerts/run` indicando el tipo.

| Alerta | Disparo | Regla | Destinatarios |
|---|---|---|---|
| Stand por expirar | Minuto 20 del bloqueo (`holds_timer`) y respaldo cada 15 min (`holds_sweep`) | Bloqueo con más de 20 min transcurridos | Ejecutivo |
| Lead sin primer contacto | Cada 15 min en la ventana | Lead Nuevo sin `first_contact_at` tras `alerts.new_lead_hours` horas laborales | Ejecutivo y administrador |
| Oportunidad sin actividad | Diaria 08:00 | `last_activity_at` > 7 días y etapa abierta | Ejecutivo y administrador |
| Reserva inactiva | Diaria 08:00 | Reservado sin actividad > `alerts.reserved_inactive_days` (7); **no libera la reserva** | Ejecutivo y administrador |
| Documento en revisión | Cada hora en la ventana | Más de 24 h en revisión | Administrador |
| Descuento pendiente | Cada hora en la ventana | Solicitud sin respuesta | Administrador |
| Salud del sistema | Cada 5 min en la ventana (`health_check`) | n8n sin latido, mensajes atrasados, cuenta de envío en error, proveedor de IA agotado o respaldo antiguo | Administrador |
| Ejecutivo bloqueado con leads abiertos | Al bloquear al ejecutivo | Oportunidades por reasignar | Administrador |

Clave de deduplicación única por condición, por ejemplo `sin_actividad:{lead}:{fecha}` (`notifications.dedup_key`); la API la garantiza aunque dos ejecuciones de n8n pidan la misma alerta a la vez.

### AF-13 Reservar y vender

**Reservar**

1. El ejecutivo presiona «Reservar stand» desde un lead con stand bloqueado, o «Reservar para un cliente» desde un stand disponible.
2. La API verifica propiedad y autorización; ejecuta `bloqueado_temporal → reservado` o `disponible → reservado`.
3. Pone `hold_expires_at = NULL`, crea `reservations` (`reservado`), lead → **Reservado**, y registra evento, actividad y auditoría.
4. Todo en una transacción; un stand no puede tener dos reservas activas.

**Vender**

1. El ejecutivo completa el formulario de venta (monto, anticipo opcional, comprobante, contrato).
2. La API valida los campos, verifica la reserva activa y calcula el monto esperado.
3. Ejecuta `reservado → vendido`, `reservations.status = vendido` con `sold_at`, y lead → **Vendido** cuando todos sus stands estén vendidos.
4. Actualiza dashboards y avance de metas; registra en `audit_log`.

**Liberar:** `reservado → disponible` con motivo obligatorio; la reserva pasa a `cancelado`; lead → **Descartado** o etapa anterior; registra evento y auditoría.

**Venta directa (administrador)**

1. Completa el formulario: empresa, stands, opción de compra por stand, ejecutivo y monto; anticipo, comprobante y contrato opcionales.
2. La API verifica que cada stand esté `disponible` y `enabled`, y los procesa en orden ascendente de `id` con una operación condicional equivalente a `UPDATE ... WHERE status = 'disponible'`.
3. En una sola transacción: busca o crea la empresa (duplicados a revisión, sin fusionar); crea el lead en **Vendido** (origen `carga_admin`) con el ejecutivo elegido; crea `lead_items` con `price_snapshot`; crea `reservations` en `vendido` con `sold_at`; pone cada stand en **Vendido**; registra `stand_events` y `audit_log`.
4. Si algún stand no está disponible, revierte todo e indica cuál; no quedan registros huérfanos.

### AF-14 Router de IA y conmutación por falla

1. La tarea (`chat`, `extraccion`, `redaccion_corta`) solicita un perfil.
2. El router elige el primer proveedor habilitado, no pausado y con cuota (`04` §7).
3. Llama con timeout de 20 s y registra tokens.
4. Ante 429, timeout o 5xx registra el fallo y prueba el siguiente.
5. Tras 3 fallos seguidos, el disyuntor pausa al proveedor 5 minutos.
6. Si todos fallan, devuelve error de degradación y cada agente aplica su modo degradado (AF-09, AF-05).
7. Si un proveedor agota su cuota, crea la alerta «Proveedor de IA agotado».
8. Cada llamada actualiza `llm_usage` y `agent_runs`. Salida JSON validada con un reintento que recuerda el formato.

### AF-15 Baja y lista de exclusión

1. Origen: «Marcar No contactar» (administrador o ejecutivo) o el registro de que el cliente respondió «NO ENVIAR».
2. La API marca la empresa, agrega correo y teléfono (y opcionalmente el dominio) a `suppression_list`, cancela los `outbound_messages` pendientes de invitación o nutrición y audita.
3. Todo envío consulta `suppression_list` al reclamar el mensaje (AF-06) y otra vez justo antes de entregarlo a n8n.
4. Quitar a alguien de la lista requiere al administrador y queda auditado.

### AF-16 Notificaciones al ejecutivo

| Evento | Panel | Correo |
|---|---|---|
| Lead asignado | Sí | Sí |
| Stand bloqueado | Sí | Sí |
| Bloqueo por expirar | Sí | No |
| Bloqueo expirado | Sí | No |
| Documento aprobado/rechazado | Sí | No |
| Descuento decidido | Sí | No |
| Reasignación | Sí | Sí |
| Comunicado | Sí | Sí, si es de prioridad alta |

Los correos internos se crean como `outbound_messages` de tipo `interno`; n8n los envía desde la cuenta de la empresa y no cuentan para el tope de invitaciones externas.

### AF-17 Respaldos y salud

1. **Respaldo diario:** GitHub Actions ejecuta `pg_dump`, cifra y sube a R2; retención 14–30 días. n8n no ejecuta `pg_dump`.
2. **Verificación diaria:** `backup_check` consulta `GET /v1/internal/backups/status`; con un respaldo de más de 26 horas, la API crea una alerta de sistema.
3. **Restauración mensual:** se restaura el último respaldo en una rama temporal de Neon, se verifican conteos, se registra el resultado y se elimina la rama.
4. **Salud:** en la ventana operativa, `health_check` consulta `GET /v1/internal/health` cada 5 minutos. Fuera de ella, cron-job.org consulta `GET /health/automation` y envía correo al administrador si responde error.

---

## 4. Workflows de n8n

Cada workflow es un JSON versionado en `n8n/workflows/`, con zona horaria `America/La_Paz`.

### 4.1 Reglas comunes

1. **Solo HTTP hacia la API.** Sin conexión a la base de la aplicación ni reglas de negocio; todas las llamadas van a `/v1/internal/` (`04` §6.6).
2. **Ventana operativa** (`automation.window`): lunes a sábado, 08:00–20:00 (La Paz). Las programaciones que consultan la base solo corren en ella. Fuera de la ventana solo actúan los temporizadores de bloqueo. Motivo: el nivel gratuito de Neon tiene 100 horas de cómputo al mes y suspende la base tras 5 minutos de inactividad.
3. **API dormida.** Render puede suspender la API tras 15 minutos sin tráfico y tardar hasta un minuto en despertarla. Todo nodo HTTP hacia la API usa timeout de 90 s y 3 intentos con 30 s de pausa.
4. **Sin cruces.** Las ejecuciones pueden solaparse; la seguridad la dan `FOR UPDATE SKIP LOCKED`, `claim_token` e `idempotency_key`. Tiempo máximo por ejecución: 5 minutos.
5. **Errores.** El workflow `error_notify` (Error Trigger) llama a `POST /v1/internal/alerts/system` con el nombre del workflow y el mensaje.
6. **Latido.** Cada llamada interna registra una fila en `automation_runs`; la API detecta con ella que n8n se detuvo.
7. **Limpieza.** `EXECUTIONS_DATA_PRUNE=true` y `EXECUTIONS_DATA_MAX_AGE=168` (7 días).

### 4.2 Catálogo

| Workflow | Disparador | Llamadas a la API | Flujo | Fase |
|---|---|---|---|---|
| `holds_timer` | Webhook `hold-created`; espera al minuto 20 y al vencimiento | `holds/alert`, `holds/expire` | AF-02 | 2 |
| `holds_sweep` | Cada 15 min en la ventana | `holds/expire` | AF-02 | 2 |
| `dispatch_outbound` | Webhook `outbound-ready` y cada minuto en la ventana | `outbound/claim`, `documents/{id}/pdf`, `outbound/{id}/result` | AF-01, 06, 08, 16 | 2 |
| `health_check` | Cada 5 min en la ventana | `health` | AF-12, 17 | 2 |
| `error_notify` | Error Trigger | `alerts/system` | AF-12 | 2 |
| `followups_n2` | Diaria 09:00, lunes a sábado | `campaigns/followups` | AF-06 | 3 |
| `import_classify` | Webhook `import-confirmed` | `imports/{id}/classify` | AF-05 | 4 |
| `prospecting_extract` | Webhook `prospecting-run` | `prospecting/{run}/fetch`, `prospecting/{run}/extract` | AF-11 | 4 |
| `alerts` | Cada 15 min (lead nuevo), cada hora (revisiones y descuentos), diaria 08:00 (inactividad) | `alerts/run` | AF-12 | 5 |
| `weekly_summary` | Lunes 08:00 | `summaries/weekly` | AF-10 | 5 |
| `backup_check` | Diaria 09:00 | `backups/status` | AF-17 | 5 |
| `cleanup` | Diaria 08:00 | `cleanup` (tokens vencidos, enlaces firmados, sesiones de chat antiguas) | — | 5 |

Todas las rutas están bajo `/v1/internal`. Los correos de prueba de las cuentas de envío y de las campañas son mensajes `interno` que despacha `dispatch_outbound`.

---

## 5. Estados de los objetos

| Objeto | Estados | Quién cambia |
|---|---|---|
| Stand | `disponible`, `bloqueado_temporal`, `reservado`, `vendido` | Sistema, ejecutivo y administrador (`04` §2) |
| Lead | `nuevo`, `contactado`, `interesado`, `propuesta_enviada`, `negociacion`, `reservado`, `vendido`, `descartado` | Sistema (nuevo, contactado), ejecutivo y administrador |
| Empresa | `sugerida`, `prospecto`, `en_gestion`, `cliente`, `descartada` | Prospección (sugerida), administrador y sistema |
| Documento | `borrador`, `en_revision`, `aprobado`, `enviado`, `anulado` | Ejecutivo (a revisión), administrador (aprobación) y sistema (enviado) |
| Mensaje | `en_cola`, `enviando`, `enviado`, `fallido`, `cancelado`, `omitido` | API, según el resultado que informa n8n |
| Campaña | `borrador`, `programada`, `en_curso`, `pausada`, `finalizada`, `cancelada` | Administrador y sistema (pausa automática) |
| Sugerencia | `pendiente`, `aprobada`, `rechazada` | Administrador |

---

## 6. Criterios de aceptación

| Flujo | Criterio |
|---|---|
| AF-01 | 100 solicitudes simultáneas sobre el mismo stand producen 1 bloqueo y 99 respuestas 409; ninguna deja datos huérfanos |
| AF-01 (vencido) | Si un cliente toma un stand con bloqueo vencido antes del barrido, el titular anterior recibe N1 una sola vez y existe el evento de expiración |
| AF-01 (orden) | Dos solicitudes cruzadas sobre los mismos 3 stands en orden distinto no se interbloquean |
| AF-02 | Un bloqueo se lee como Disponible al vencer aunque n8n esté detenido; al reiniciar, `holds_sweep` lo persiste y N1 sale una sola vez |
| AF-02 (temporizador) | Con n8n activo, un bloqueo se libera dentro del minuto siguiente a su vencimiento y la alerta «Stand por expirar» se crea una sola vez |
| AF-03 | Un lead de WhatsApp queda asignado y el enlace abre el chat del ejecutivo correcto |
| AF-04 | Con 4 ejecutivos activos, 40 leads se reparten con diferencia máxima de 1 |
| AF-05 | Un Excel con duplicados y filas inválidas no crea duplicados y entrega un archivo de errores |
| AF-06 | Ninguna empresa recibe dos invitaciones de la misma campaña; ninguna empresa excluida recibe correo |
| n8n (concurrencia) | Dos ejecuciones simultáneas de `dispatch_outbound` no envían el mismo mensaje dos veces |
| n8n (recuperación) | Con n8n detenido 10 minutos, al volver se envían los pendientes sin duplicar; un webhook perdido no pierde el mensaje |
| n8n (seguridad) | Toda ruta `/v1/internal/*` responde 401 sin la clave; la API nunca abre una conexión SMTP |
| AF-07 | Un contrato no puede enviarse sin estado Aprobado |
| AF-07 (bloques) | Editar una cláusula bloqueada se rechaza con `block_locked`; un bloque inexistente, con `block_unknown` |
| AF-07 (saneamiento) | Un `<script>` en un bloque de texto se escapa; en uno con formato se elimina; `{% %}` o una variable fuera de la lista blanca se rechazan |
| AF-07 (hoja) | Un cuerpo que no cabe en una hoja se rechaza con `document_overflow` |
| AF-07 (origen) | Se genera un documento desde una empresa sin oportunidad, eligiendo stands, sin crear oportunidad ni bloquear stands |
| AF-09 | Con todos los proveedores de IA caídos, el chat responde preguntas frecuentes y ofrece dejar datos |
| AF-10 | El resumen semanal se genera sin LLM y cada cifra proviene de una consulta SQL registrada |
| AF-11 | Ningún correo o teléfono sugerido carece de respaldo literal en la fuente |
| AF-12 | Cada alerta se genera una sola vez por condición, incluso con ejecuciones concurrentes |
| AF-13 | Un stand no puede tener dos reservas activas |
| AF-13 (venta directa) | Dos ventas directas simultáneas sobre el mismo stand producen 1 venta y 1 error; ninguna deja lead ni reserva huérfanos |
