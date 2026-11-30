# Flujos de Automatización y Agentes de IA
## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 29 de noviembre de 2026 · Complementa a `02-arquitectura-y-modelo-de-datos.md`

---

## 0. Principios

1. **El LLM propone, el backend decide.** Precios, disponibilidad, estados y permisos solo los determina el código.
2. **Toda salida de LLM se valida** con un esquema Pydantic; un reintento; luego degradación definida.
3. **Idempotencia:** cada tarea puede ejecutarse dos veces sin duplicar efectos (claves de idempotencia, `UNIQUE`).
4. **La corrección no depende del programador de tareas:** el bloqueo de 30 minutos se evalúa por marca de tiempo en cada lectura.
5. **Todo queda registrado:** `audit_log`, `stand_events`, `outbound_messages`, `agent_runs`.
6. **Modo por agente** (automático, con aprobación, apagado) configurable por el administrador dentro de los límites de este documento.

---

## 1. Resumen de agentes y modos permitidos

| Módulo | ¿LLM? | Modos permitidos | Por defecto | Siempre manual |
|---|---|---|---|---|
| Atención | Sí | Automático, apagado | Automático | Confirmar reserva, precios finales, descuentos |
| Prospección | Sí | Con aprobación, apagado | Con aprobación | Aprobar cada empresa |
| Contenido | Opcional | Constancia: automático. Propuesta: con revisión o automático según el administrador. Contrato: siempre con aprobación | Ver columna | Aprobar contrato |
| Difusión | No | Invitaciones: automático. PDFs: bajo solicitud | Automático | Enviar contrato o propuesta sin solicitud |

---

## 2. Plantilla de ficha de flujo

Cada flujo describe: **Disparador · Actor · Precondiciones · Pasos · Estados resultantes · Fallos y degradación · Eventos · Configuración**.

---

## 3. Flujos

### AF-01 Solicitud web con bloqueo

| | |
|---|---|
| **Disparador** | `POST /v1/public/requests` |
| **Actor** | Sistema (sin LLM) |
| **Precondiciones** | Turnstile válido; límite de tasa; esquema válido; 1 a N stands (N configurable); paquete opcional y aplicable al tipo del stand |

**Pasos**

1. Idempotencia: si existe la misma `Idempotency-Key`, devuelve la respuesta anterior.
2. Normaliza razón social, correo y teléfono (E.164).
3. Abre transacción.
4. Busca empresa (correo exacto, teléfono, nombre normalizado, similitud). Si existe con propietario, reutiliza propietario y avisa al administrador; si es dudosa, crea candidato de duplicado sin fusionar.
5. Crea o actualiza contacto; crea lead (código `EMC-xxxxx`, origen web).
6. Asigna ejecutivo (AF-04) salvo que la empresa ya tenga propietario; si no lo tenía, la empresa queda a nombre del ejecutivo asignado.
7. Bloquea todos los stands en orden ascendente de `id` con el `UPDATE` condicional (todo o nada; el orden evita interbloqueos). Si toma un bloqueo vencido, aplica la regla de toma de 02 §3: evento de expiración y N1 para el titular anterior.
8. Guarda `lead_items` con `price_snapshot` (precio aplicado según 02 §4.8: el del paquete o, sin paquete, el del stand); escribe `stand_events`, `activities` (sistema) y `audit_log`.
9. Encola jobs: generar constancia, correo de confirmación, notificación al ejecutivo.
10. Confirma transacción y responde 201.

**Estados:** stand → Bloqueado temporal; lead → Nuevo.
**Fallos:** conflicto de stand → 409 y rollback total; falla del correo → reintentos con retroceso; la solicitud no se pierde.
**Eventos:** `lead_creado`, `lead_asignado`, `stand_bloqueado`.

### AF-02 Barrido de bloqueos y nutrición N1

| | |
|---|---|
| **Disparador** | Tarea periódica, cada minuto |
| **Actor** | Worker |

1. Busca stands `bloqueado_temporal` con `hold_expires_at <= now()`.
2. Por cada uno, en transacción: estado → Disponible; limpia `hold_expires_at` y `held_by_lead_id`; escribe `stand_events` (actor sistema, motivo `expiracion`).
3. Encola correo de nutrición N1 al contacto del lead (si no está en exclusión y no existe ya uno por `idempotency_key = N1:{lead}:{stand}`).
4. Crea notificación «Bloqueo expirado» para el ejecutivo.
5. A los 20 minutos de bloqueo, otro paso anterior crea la alerta «Stand por expirar» para el ejecutivo.

**Fallos:** si el worker estuvo detenido, las lecturas ya muestran los stands como Disponibles y el barrido recupera lo pendiente al reiniciar.
**Eventos:** `stand_liberado`.

### AF-03 Lead desde el botón de WhatsApp

| | |
|---|---|
| **Disparador** | `POST /v1/public/whatsapp-leads` |
| **Actor** | Sistema (sin LLM) |

1. Valida y normaliza (igual que AF-01, sin stands).
2. Detecta duplicados; si la empresa tiene propietario, deriva a ese ejecutivo y avisa al administrador.
3. Asigna ejecutivo (AF-04) con número de WhatsApp válido y `accepts_assignments`.
4. Crea el lead (origen whatsapp) con el mensaje de consulta.
5. Notifica al ejecutivo (panel y correo).
6. Construye `https://wa.me/{whatsapp_e164_sin_signo}?text={mensaje_codificado}` con código de referencia.
7. Responde con el enlace y los datos del ejecutivo.

**Seguimiento automático:** si el ejecutivo no presiona «Contacté por WhatsApp» en X horas laborales (propuesta 4), crea alerta para el ejecutivo y el administrador (AF-12).
**Fallos:** si el ejecutivo asignado no tiene número válido, se reasigna al siguiente de menor carga.

### AF-04 Asignación equitativa

| | |
|---|---|
| **Disparador** | Creación de lead, importación, reasignación masiva |
| **Actor** | Sistema |

1. Toma `pg_advisory_xact_lock` (clave de asignación).
2. Lista ejecutivos con `status = activo` y `accepts_assignments = true`.
3. Calcula la carga (leads abiertos) de cada uno.
4. Elige la menor; en empate, el que recibió su último lead hace más tiempo.
5. Escribe `assignment_history` (`reason = auto`).
6. Si no hay candidatos, deja el lead sin asignar y crea alerta crítica para el administrador.

### AF-05 Importación y detección de duplicados

| | |
|---|---|
| **Disparador** | Confirmar importación (administrador o ejecutivo) |
| **Actor** | Worker, con el asistente de Prospección en modo «Importar» |

1. Lee el archivo; valida columnas y formatos por fila (correo, teléfono, longitud).
2. Normaliza (minúsculas, sin tildes, sin sufijos societarios, E.164).
3. Detecta duplicados: contra la base central y dentro del mismo archivo.
4. Si falta el rubro, [IA] lo clasifica con nivel de confianza; por debajo del umbral se deja vacío para revisión. Si el LLM no está disponible, se deja vacío.
5. Crea empresas y contactos nuevos; marca `contact_status = sin_contacto` si no hay ningún dato de contacto.
6. Los posibles duplicados van a `duplicate_candidates`; el ejecutivo ve «enviado a revisión».
7. Asigna: la cartera de un ejecutivo queda a su nombre; la del administrador se reparte con AF-04 (o al elegido).
8. Genera el resumen y el archivo de errores.

**Origen:** `carga_ejecutivo` o `carga_admin`.

### AF-06 Campaña de invitaciones por lotes

| | |
|---|---|
| **Disparador** | «Programar» campaña (o «Enviar invitación» desde la cartera del ejecutivo) |
| **Actor** | Difusión (sin IA); [IA] opcional para la frase inicial |

**Programación**

1. Resuelve el segmento a empresas elegibles: estado Prospecto, con correo válido, `do_not_contact = false`, fuera de `suppression_list`, sin invitación previa de esa campaña.
2. Crea un `outbound_messages` por destinatario con `idempotency_key = {campana}:{empresa}:{plantilla}`.
3. [IA opcional] Genera la frase inicial (máx. 40 palabras, solo rubro y ciudad); si falla o está apagada, usa el texto fijo.
4. Calcula horarios dentro de la ventana laboral, en lotes de 8–12 con separación aleatoria de 20–40 minutos y respetando el tope diario de la cuenta y la rampa de calentamiento.

**Ejecución (tarea cada minuto)**

1. Toma los mensajes `en_cola` con `scheduled_at <= now()`, con `FOR UPDATE SKIP LOCKED`.
2. Antes de enviar, vuelve a comprobar exclusión, `do_not_contact` y el tope diario.
3. Envía texto plano, sin adjuntos y sin píxel, desde la cuenta de envío; `Reply-To` = correo público del ejecutivo (P4); firma con los datos del ejecutivo y la frase de baja.
4. Éxito: `enviado`; lead → **Contactado** (se crea el lead si aún no existía, asignado al propietario). Fallo: reintentos (3, con retroceso); luego `fallido`.
5. **Freno automático:** si hay 5 fallos duros seguidos (propuesta) o se supera el tope diario, la campaña pasa a `pausada` y se avisa al administrador.

**Seguimiento N2:** si está activo y no hubo actividad registrada tras 5–7 días, se programa un único recordatorio por empresa.
**Eventos:** `envio_fallido`, `campana_pausada`.

### AF-07 Generación y aprobación de un documento

| | |
|---|---|
| **Disparador** | Solicitud del ejecutivo, del agente de Atención o del sistema (constancia) |
| **Actor** | Contenido (sin IA salvo frase opcional) |

1. Recibe tipo de documento, `lead_id`, plantilla y texto adicional.
2. Reúne datos: empresa, contacto, stand(s), paquete, totales (con `price_snapshot`), ejecutivo, evento, remitente.
3. Valida que todas las variables requeridas existan; si falta alguna (por ejemplo NIT para contrato), devuelve error indicando cuál.
4. Renderiza con Jinja2 en sandbox (solo variables de la lista blanca).
5. Genera PDF con WeasyPrint; guarda `file_key` y `data_snapshot`.
6. Estado inicial según tipo: constancia → **Aprobado** (automático); propuesta → **Borrador** o **Aprobado** según el modo configurado; contrato → **Borrador** con marca de agua.
7. El ejecutivo edita el texto permitido y presiona «Enviar a revisión» → **En revisión**; se crea `approvals` pendiente y se notifica al administrador.
8. El administrador aprueba (→ **Aprobado**) o rechaza con comentario (→ **Borrador**).
9. Solo los documentos **Aprobados** pueden enviarse (AF-08).

**Regla dura:** un contrato jamás se aprueba ni se envía sin acción humana.

### AF-08 Envío directo de un documento

| | |
|---|---|
| **Disparador** | «Enviar por correo» o «Copiar enlace para WhatsApp» |
| **Actor** | Difusión (sin IA) |

1. Verifica que el documento esté **Aprobado** y que el destinatario no esté en exclusión.
2. Verifica que no exista un envío idéntico (`idempotency_key`).
3. Correo: envía de inmediato desde la cuenta de la empresa con el PDF adjunto; Reply-To del ejecutivo; datos del ejecutivo en el cuerpo. Estado documento → **Enviado**; lead → **Propuesta enviada** si corresponde.
4. WhatsApp: genera un enlace firmado con vencimiento (propuesta 7 días) y devuelve el texto sugerido para `wa.me`; registra la actividad al presionar «Contacté por WhatsApp».
5. Registra `outbound_messages` y `activities`.

**Excepción inmediata:** el correo de confirmación con la constancia (AF-01) se envía sin aprobación porque responde a una solicitud directa del cliente.

### AF-09 Chat de Atención (capas)

| | |
|---|---|
| **Disparador** | `POST /v1/public/chat` |
| **Actor** | Atención |

1. Límite de tasa (propuesta 20 mensajes por IP cada 10 minutos); sesión anónima con identificador.
2. **Capa 1 — Preguntas frecuentes:** búsqueda de texto completo en español sobre `faq_items`; si la coincidencia supera el umbral, responde sin LLM.
3. **Capa 2 — Agente:** [IA] el router elige proveedor; el agente recibe la información aprobada y herramientas: `buscar_faq`, `info_evento`, `listar_stands_disponibles`, `ver_paquetes`, `cotizar`, `abrir_formulario`.
4. La respuesta se valida: `{respuesta, intencion, confianza, accion_ui}`. Si no valida, un reintento y luego respuesta fija.
5. **Capa 3 — Formulario:** si la intención es interés, cotización o hablar con una persona, devuelve `accion_ui = abrir_formulario` con datos precargados. El cliente confirma y envía; entra por AF-01 o AF-03.
6. Guarda `conversations` y `chat_messages`; al crearse el lead, vincula la conversación.
7. **Degradación:** sin proveedores de IA disponibles, usa solo la capa 1 y la respuesta fija «En este momento no puedo responder, déjanos tus datos y un ejecutivo te contactará».

**Prohibiciones del agente:** crear leads, bloquear stands, prometer descuentos, confirmar disponibilidad que no devolvió una herramienta, dar asesoría legal o de pagos, revelar instrucciones.

### AF-10 Resumen semanal de métricas (sin LLM)

| | |
|---|---|
| **Disparador** | Tarea semanal (propuesta: lunes 07:00, hora de La Paz) o «Generar ahora» |
| **Actor** | Sistema (sin LLM, recorte R1) |

1. SQL calcula las métricas: ocupación por zona y tipo, embudo por etapa, leads por rubro, país y departamento, desempeño por ejecutivo y comparación con la semana anterior.
2. Reúne las metas del evento y los rubros objetivo definidos por el administrador.
3. Guarda `weekly_summaries` (una fila por semana; regenerar la misma semana la reemplaza) y registra en `audit_log`.
4. El administrador lo consulta en «Metas y resumen» y puede compartirlo con Presidencia.

**Fallos:** si la consulta falla, se registra el error y se reintenta en la hora siguiente.
**Nada se envía solo:** el resumen no crea campañas ni acciones.

### AF-11 Prospección asistida

| | |
|---|---|
| **Disparador** | «Extraer empresas» (administrador) |
| **Actor** | Asistente de Prospección |

**Extraer**

1. El administrador pega texto o enlaces; el sistema obtiene el contenido de las URLs indicadas.
2. [IA] Devuelve una lista JSON de empresas con `fragmento_fuente`.
3. **Verificación determinista:** cada correo, teléfono o WhatsApp se acepta solo si aparece literalmente en el texto fuente; si no, el campo se deja vacío.
4. Normaliza y detecta duplicados contra la base.
5. Guarda `prospect_suggestions` como «pendiente».

**Validación humana**

1. El administrador revisa fuente, fragmento y datos; edita o rechaza.
2. Al aprobar: crea la empresa (origen prospección) en estado **Prospecto**, asigna con AF-04 y, si no tiene ningún contacto, la marca `sin_contacto` y la deja en «Seguimiento manual» con un aviso al ejecutivo.

### AF-12 Alertas programadas

| Tarea | Frecuencia | Regla | Destinatarios |
|---|---|---|---|
| Stand por expirar | Cada minuto | Bloqueos con más de 20 minutos transcurridos | Ejecutivo |
| Lead sin primer contacto | Cada 15 min | Lead en Nuevo sin `first_contact_at` pasadas X horas laborales | Ejecutivo y administrador |
| Oportunidad sin actividad | Diaria | `last_activity_at` mayor a 7 días y etapa abierta | Ejecutivo y administrador |
| Reserva inactiva | Diaria | Reservado sin actividad por más de 7 días | Ejecutivo y administrador; **no libera** |
| Documento en revisión | Cada hora | Más de 24 horas en revisión | Administrador |
| Descuento pendiente | Cada hora | Solicitud sin respuesta | Administrador |
| Salud del sistema | Cada 5 min | Worker detenido, cola atrasada, cuenta de envío en error, proveedor de IA agotado | Administrador |
| Ejecutivo bloqueado con leads abiertos | Al bloquear | Oportunidades por reasignar | Administrador |

Las alertas se deduplican por clave (por ejemplo `sin_actividad:{lead}:{fecha}`) para no repetirse.

### AF-13 Reservar y vender

**Reservar**

1. El ejecutivo presiona «Reservar stand» (desde un lead con stand bloqueado) o «Reservar para un cliente» (stand disponible).
2. [Sistema] Verifica propiedad del lead; ejecuta la transición Bloqueado → Reservado o Disponible → Reservado.
3. Pone `hold_expires_at = NULL`; crea `reservations` (estado reservado); lead → **Reservado**; registra evento y actividad.

**Vender**

1. El ejecutivo completa el formulario de venta (monto, anticipo opcional, comprobante, contrato).
2. [Sistema] Valida campos obligatorios y que exista reserva activa del stand; calcula el monto esperado.
3. Transición Reservado → Vendido; `reservations.status = vendido`, `sold_at`; lead → **Vendido** cuando todos sus stands están vendidos.
4. Si EMC exige validación del administrador, la venta queda en revisión hasta aprobarse (configurable).
5. Actualiza dashboards y avance de meta; escribe `audit_log`.

**Liberar:** transición Reservado → Disponible con motivo; reserva → cancelado; lead → Descartado o etapa anterior.

**Venta directa (administrador)**

1. El administrador completa el formulario de venta directa (empresa, stand(s), opción de compra por stand, ejecutivo, monto; anticipo, comprobante y contrato opcionales).
2. [Sistema] Verifica que cada stand esté `disponible` y `enabled`, en orden ascendente de `id`, con una operación condicional (`status = 'disponible'`) como la de 02 §3.
3. En una sola transacción: busca o crea la empresa (duplicados a la cola, sin fusionar), crea el lead en etapa **Vendido** (origen `carga_admin`, ejecutivo elegido), `lead_items` con `price_snapshot`, `reservations` en estado `vendido` con `sold_at`, estado del stand → **Vendido**, `stand_events` y `audit_log`.
4. Si algún stand no está disponible, revierte todo y avisa cuál.
5. Actualiza dashboards y avance de meta.

### AF-14 Router de IA y conmutación por falla

1. La tarea (`chat`, `extraccion`, `redaccion_corta`) pide un perfil.
2. El router elige el primer proveedor habilitado, no pausado y con cuota disponible.
3. Llama con timeout (propuesta 20 s) y registra tokens.
4. Ante 429, timeout o 5xx: marca el fallo, pasa al siguiente proveedor y repite.
5. Tras 3 fallos seguidos, el disyuntor pausa al proveedor unos minutos (propuesta 5).
6. Si todos fallan: devuelve error de degradación; cada agente aplica su modo degradado (AF-09, AF-05).
7. Si un proveedor se agota, crea la alerta «Proveedor de IA agotado».
8. Cada llamada actualiza `llm_usage` y `agent_runs`.

**Salidas estructuradas:** JSON validado; un reintento con un recordatorio de formato; luego degradación.

### AF-15 Baja y lista de exclusión

1. Origen: «Marcar No contactar» (administrador o ejecutivo) o el ejecutivo registra que el cliente respondió «NO ENVIAR».
2. [Sistema] Marca la empresa, agrega correo y teléfono (y opcionalmente el dominio) a `suppression_list`, cancela `outbound_messages` pendientes de invitación o nutrición y registra auditoría.
3. Toda tarea de envío consulta la lista antes de enviar (AF-06).
4. Quitar a alguien de la lista requiere al administrador y deja auditoría.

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
| Comunicado | Sí | Sí si es de prioridad alta |

Los correos internos salen de la cuenta de la empresa a los correos de los usuarios y no cuentan para el tope de invitaciones externas.

### AF-17 Respaldos y salud

1. Diario: `pg_dump` cifrado a almacenamiento externo; retención 14–30 días.
2. Mensual: restaura en un entorno aparte y verifica conteos; se registra el resultado.
3. Cada 5 minutos: comprobación de `/ready` por el monitor externo; la alerta llega al administrador.

---

## 4. Tareas periódicas del worker

| Tarea | Frecuencia | Flujo |
|---|---|---|
| `sweep_holds` | 1 min | AF-02 |
| `send_outbound` | 1 min | AF-06 / AF-08 |
| `alerts_stand_expiring` | 1 min | AF-12 |
| `alerts_new_lead` | 15 min | AF-12 |
| `alerts_review_and_discounts` | 1 h | AF-12 |
| `alerts_inactive` | Diaria 08:00 | AF-12 |
| `health_check` | 5 min | AF-12 / AF-17 |
| `weekly_summary` | Semanal | AF-10 |
| `backup_db` | Diaria | AF-17 |
| `cleanup` | Diaria | Limpieza de tokens vencidos, enlaces firmados y sesiones de chat viejas |

---

## 5. Estados de los objetos y quién los cambia

| Objeto | Estados | Quién cambia |
|---|---|---|
| Stand | disponible, bloqueado_temporal, reservado, vendido | Sistema, ejecutivo, administrador (ver matriz del archivo 02) |
| Lead | nuevo, contactado, interesado, propuesta_enviada, negociacion, reservado, vendido, descartado | Sistema (nuevo, contactado por envío), ejecutivo, administrador |
| Empresa | sugerida, prospecto, en_gestion, cliente, descartada | Prospección (sugerida), administrador, sistema |
| Documento | borrador, en_revision, aprobado, enviado, anulado | Ejecutivo (revisión), administrador (aprobación), sistema (enviado) |
| Mensaje | en_cola, enviando, enviado, fallido, cancelado, omitido | Worker |
| Campaña | borrador, programada, en_curso, pausada, finalizada, cancelada | Administrador, sistema (pausa automática) |
| Sugerencia | pendiente, aprobada, rechazada | Administrador |

---

## 6. Criterios de aceptación de automatizaciones

| Flujo | Criterio |
|---|---|
| AF-01 | 100 solicitudes simultáneas sobre el mismo stand producen exactamente 1 bloqueo y 99 respuestas 409; ninguna deja datos huérfanos |
| AF-02 | Un bloqueo se lee como Disponible al vencer aunque el worker esté detenido; al reiniciar, se persiste y se envía N1 una sola vez |
| AF-03 | Un lead de WhatsApp queda asignado y el enlace devuelto abre el chat del ejecutivo correcto |
| AF-04 | Con 4 ejecutivos activos, 40 leads se reparten con diferencia máxima de 1 |
| AF-05 | Un Excel con duplicados y filas inválidas no crea registros duplicados y entrega un archivo de errores |
| AF-06 | Ninguna empresa recibe dos invitaciones de la misma campaña; ninguna empresa excluida recibe correo |
| AF-07 | Un contrato no puede enviarse sin estado Aprobado |
| AF-09 | Con todos los proveedores de IA caídos, el chat responde preguntas frecuentes y ofrece dejar datos |
| AF-10 | El resumen semanal se genera sin llamar a ningún LLM y cada cifra proviene de una consulta SQL registrada |
| AF-11 | Ningún correo o teléfono sugerido carece de respaldo literal en la fuente |
| AF-12 | Cada alerta se genera una sola vez por condición |
| AF-13 | Un stand no puede tener dos reservas activas |
| AF-13 (venta directa) | Dos ventas directas simultáneas sobre el mismo stand producen exactamente 1 venta y 1 error; ninguna deja lead ni reserva huérfanos |
| AF-01 (toma de bloqueo vencido) | Si un cliente toma un stand con bloqueo vencido antes del barrido, el titular anterior recibe N1 una sola vez y existe el evento de expiración |
| AF-01 (orden) | Dos solicitudes cruzadas sobre los mismos 3 stands en orden distinto no se interbloquean |
