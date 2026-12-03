# Especificación de paneles y sitio público

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.4 · 3 de diciembre de 2026 · Flujos: `05`. Datos y API: `04`. Plantillas: `07`.

`*` = obligatorio. «Confirma» = diálogo de confirmación. Textos en español con claves de traducción.

---

## 0. Reglas de interfaz (sitio y paneles)

1. **Todo es responsive** (móvil, tablet y escritorio).
2. **Ventanas flotantes, no cambio de pantalla.** Al seleccionar una empresa, un stand, un documento o un formulario, se abre una ventana flotante (modal centrado en escritorio; hoja a pantalla completa en móvil) con los detalles y las acciones. Las listas permanecen detrás. Aplica también a los formularios del sitio público.
3. **Listas compactas:** máximo 5–6 columnas visibles, filtros en chips colapsables, paginación por cursor; el resto de datos vive en la ventana flotante.
4. **Sitio público:** no se reconstruye; se reutilizan estructura, estilos y componentes actuales. Plano, precios y paquetes se leen de la API y se administran desde el panel.
5. **Plano gráfico e interactivo** (sitio y paneles): el mismo plano SVG de la página, en tamaño ajustado, con zoom y desplazamiento. Al tocar un stand se abre su descripción flotante.
6. Errores de negocio con mensaje claro y acción sugerida; nunca errores técnicos al público.
7. Acciones destructivas con confirmación y motivo si afectan estados o ventas. Cada ventana de detalle tiene pestaña «Historial» (`audit_log`).

**Estados del stand**

| Estado | Sitio público | Paneles |
|---|---|---|
| Disponible | Disponible (verde) | Disponible (verde) |
| Bloqueado temporal | Reservado | Bloqueado temporal (ámbar, con cuenta regresiva) |
| Reservado | Reservado | Reservado (azul) |
| Vendido | Vendido (rojo) | Vendido (rojo) |
| Inhabilitado | No se muestra | Gris, solo administrador |

---

## 1. Sitio público

### 1.1 Plano y selección

| Elemento | Función |
|---|---|
| Plano | Existente; 3 estados (Disponible, Reservado, Vendido); se actualiza cada 10–15 s |
| Filtros | Zona, tipo, solo disponibles |
| Ventana flotante del stand | Código, zona, tipo, 9 m², precio, beneficios básicos, estado. «Seleccionar» (máximo 3; deshabilitado si no está disponible) |
| Opción de compra (por stand) | «Stand con paquete básico» o uno de los paquetes (Oro, Platino, Diamante) aplicables al tipo. Cada paquete es individual: no exige más stands. El paquete incluye el stand y reemplaza su precio |
| Bandeja de selección | Stands elegidos con su opción y total referencial (sin sumar paquete y stand) |
| Sección de paquetes | Existente; precio y beneficios desde la API |
| «Reservar» | Abre el formulario flotante |

Si un stand cambia de estado mientras se mira, el plano se actualiza y, si estaba seleccionado, avisa «Este stand ya no está disponible» y lo quita.

### 1.2 Formulario flotante (único, corto)

Se abre desde «Reservar», desde el botón flotante de WhatsApp y desde el chat. Solo pide:

| Campo | Validación |
|---|---|
| Nombre de la empresa* | 2–150 caracteres |
| Correo* | Formato válido; minúsculas |
| Rubro* | Rubros activos; incluye «Otro» |
| País* | Bolivia, Perú, Brasil, Argentina, Otro |
| WhatsApp* | E.164 con prefijo de país (`phonenumbers`) |

Más Turnstile y honeypot. Debajo del botón, aviso con enlace al tratamiento de datos. El ejecutivo completa los demás datos al contactar al cliente.

Botón «Enviar» (`POST /v1/public/requests`). Errores: 409 «Uno de los stands ya no está disponible» (vuelve al plano); 429 «Demasiados intentos, vuelve a intentar en unos minutos»; validación por campo.

### 1.3 Confirmación (ventana flotante)

Código de solicitud (EMC-00123) · cuenta regresiva (solo con stands) · datos del ejecutivo (nombre, cargo, WhatsApp, correo) · «Descargar constancia (PDF)» (solo con stands) · «Escribir a mi ejecutivo por WhatsApp» (`wa.me` con mensaje y código) · aviso «Esta solicitud está sujeta a validación y no constituye una venta confirmada.» Sin stands (botón de WhatsApp o chat), se abre WhatsApp automáticamente y queda «Abrir WhatsApp» como respaldo.

### 1.4 Chat flotante

Burbuja que abre y minimiza; bienvenida (asistente virtual); caja de texto (máx. 500 caracteres); sugerencias rápidas («Precios», «Paquetes», «Ver plano», «Hablar con un ejecutivo»); «Dejar mis datos» (abre el formulario flotante); «Nueva conversación»; aviso «Respuestas automáticas; la información final la confirma un ejecutivo».

---

## 2. Acceso (todos los roles)

Iniciar sesión (correo*, contraseña*, «Ingresar», «¿Olvidaste tu contraseña?»; 5 intentos fallidos bloquean 15 min) · Recuperar contraseña (mensaje neutro) · Restablecer contraseña · Cambio obligatorio en el primer ingreso.

Estructura común de paneles: barra superior (logo, búsqueda global por empresa, contacto o código, campana de notificaciones, menú de usuario), menú lateral colapsable.

---

## 3. Panel del Administrador

Menú: Inicio · Empresas · Plano e inventario · Paquetes · Reservas y ventas · Plantillas · Documentos · Envíos · Ejecutivos · Chat y FAQ · Reportes · Configuración · Auditoría.

### 3.1 Inicio

Tarjetas: ocupación por estado sobre 52, avance de meta (reservado + vendido), ventas y anticipos. Embudo de seguimiento, leads nuevos sin primer contacto, carga por ejecutivo, ocupación por zona y tipo. Filtro de fechas y «Exportar resumen» (CSV).
**Alertas** (lista con contador; clic abre la empresa o el recurso): stand por expirar, lead sin primer contacto, oportunidad o reserva sin actividad, duplicados pendientes, sistema (n8n detenido, cuenta de envío con error, proveedor de IA agotado, respaldo antiguo).

### 3.2 Empresas

**Lista:** columnas Empresa · Rubro · Ejecutivo · **Seguimiento** · Última actividad · Contacto (✓/—). Filtros en chips: **seguimiento** (sin seguimiento, invitada, nuevo, contactado, interesado, propuesta enviada, negociación, reservado, vendido, descartado), ejecutivo, rubro, país, origen, con/sin contacto, no contactar. Vista lista y vista tablero por etapa.
Botones: «Nueva empresa», «Importar» (asistente flotante), «Invitar» (selección), «Exportar» (CSV), masivas («Reasignar», «Marcar No contactar»). Pestaña «Duplicados» (cola de pares).

**Ventana flotante de la empresa** (al hacer clic en una fila):

| Pestaña | Contenido y acciones |
|---|---|
| Resumen | Datos editables (razón social, NIT, rubro, país, departamento, ciudad, web, redes, ejecutivo, No contactar con motivo); contactos (agregar, editar, principal, correo inválido); seguimiento actual |
| Seguimiento | Oportunidades con stands, opción de compra, precio y descuento; línea de tiempo; «Registrar actividad» (tipo*, resumen*, próxima acción), «Cambiar etapa» («Descartado» exige motivo), «Reasignar», «Contacté por WhatsApp», «WhatsApp», «Llamar», «Correo» |
| Stands | «Reservar stand», «Registrar venta», «Liberar stand» |
| Documentos | Lista y «Generar documento» (asistente de 3.7.1) |
| Envíos | Invitaciones y correos enviados y su estado |
| Historial | Auditoría |

**Importar** (ventana en 4 pasos): 1 plantilla Excel descargable y carga (`.xlsx` o `.csv`, máx. 5 MB; columnas: empresa, rubro, nombre del contacto, cargo, correo, WhatsApp, teléfono, ciudad, país); 2 mapeo de columnas y «Asignar a» (equitativo, un ejecutivo o sin asignar); 3 vista previa (válidas, con error, posibles duplicados) y «Descargar errores»; 4 resumen. Empresas sin correo, WhatsApp ni teléfono quedan «sin contacto».

**Duplicados:** comparación lado a lado con «Vincular al existente», «Mantener como distintas», «Fusionar» (confirma) y «Dejar en revisión».

### 3.3 Plano e inventario

| Elemento | Función |
|---|---|
| Plano interactivo | Todos los estados de paneles; clic en un stand abre la **ventana flotante del stand** |
| Ventana del stand | Código, zona, tipo, área, precio, beneficios básicos, estado y cuenta regresiva, empresa y ejecutivo, «Editar», «Cambiar estado» (estados permitidos de `04` §2; motivo*; confirma), «Inhabilitar/Habilitar», «Historial» |
| Lista de stands | Código, zona, tipo, precio, estado, empresa; filtros por zona, tipo y estado |
| «Crear stand» | Código*, zona*, tipo*, área* (9), precio por m²*, referencia del plano (`map_ref`)*, notas |
| «Ajustar precio masivo» | Sobre una selección, con vista previa (confirma) |

Todo cambio se refleja en el sitio público.

### 3.4 Paquetes

Lista (nombre, precio, aplica a, activo) y ventana flotante de edición: nombre*, precio* (reemplaza el del stand), beneficios* (viñetas ordenables), aplica a* (interior, exterior o ambos), activo*, orden. Botones «Crear», «Editar», «Activar/Desactivar», «Reordenar». Un paquete con ventas se desactiva, no se elimina. Los cambios se reflejan en el sitio.

### 3.5 Reservas y ventas

Lista: código, empresa, stand, paquete, estado, monto, ejecutivo. Ventana flotante: datos, comprobante y contrato, historial; «Confirmar venta», «Liberar stand» (motivo; lead a Descartado o etapa anterior), «Cancelar venta» (solo administrador; motivo*), «Exportar» (CSV), «Registrar venta directa».

**3.5.1 Venta directa** (solo administrador; stands vendidos fuera del flujo web, sin bloqueo ni reserva):

| Campo | Oblig. |
|---|---|
| Empresa (existente o nueva: razón social*, rubro*, país*; avisa de duplicados) | * |
| Contacto (nombre, cargo, correo, WhatsApp) | — |
| Stand(s) disponibles y opción de compra de cada uno (stand con paquete básico o paquete) | * |
| Ejecutivo que cerró la venta | * |
| Monto total (calculado con `04` §1.8; editable con motivo) | * |
| Anticipo, moneda, fecha, comprobante (PDF o imagen, máx. 10 MB), contrato firmado (PDF), notas | — |

«Registrar venta» (confirma): stand → Vendido; lead creado en Vendido (origen `carga_admin`); reserva `vendido`; auditoría. Si un stand ya no está disponible, no se registra nada y se indica cuál.

### 3.6 Plantillas

Lista: nombre, tipo, versión, predeterminada, estado. Tipos: constancia, invitación por correo, invitación comercial, propuesta, contrato, nutrición.

| Botón | Acción |
|---|---|
| «Nueva plantilla» / «Duplicar» / «Archivar» | Gestión (layout `membrete` o `invitacion` para PDF; `07` §6) |
| «Editar contenido» | Editor por bloques: nombre*, asunto (solo correo), cuerpo*; «Insertar variable» (`07` §5); validador; vista previa que avisa si no cabe en una hoja; en contratos, interruptor «Bloqueado» por cláusula |
| «Vista previa» | Con datos de ejemplo |
| **«Publicar versión»** | **Aprueba la plantilla:** desde ese momento todos los ejecutivos pueden usarla sin pedir aprobación. Un contrato con alguna cláusula vacía no se publica |
| «Restaurar versión» / «Marcar como predeterminada» | Versión anterior / la usada por defecto |

**Tema y marca:** logo, color dorado (`#F5B301`) y oscuro (`#3A3A3A`), textos de encabezado y pie, «Vista previa» y «Publicar tema». Tipografías fijas. El HTML y CSS de los layouts viven en el repositorio.

### 3.7 Documentos

Lista: código, tipo, empresa, creado por, estado (generado, enviado, anulado), fecha; filtros por tipo, estado y ejecutivo. Ventana flotante: vista previa del PDF y datos usados; «Descargar», «Enviar por correo», «Anular», «Nuevo documento».

#### 3.7.1 Asistente «Nuevo documento» (administrador y ejecutivo)

Una sola ventana flotante. El ejecutivo ve solo empresas de su cartera. Se abre también desde la ventana de una empresa con la empresa ya elegida.

| Paso | Qué se elige |
|---|---|
| 1. Empresa | Empresa y contacto destinatario (por defecto el principal) |
| 2. Plantilla | Una plantilla **publicada** (constancia, propuesta, contrato, invitación comercial) |
| 3. Contenido y precio | Editar el texto de cualquier bloque no bloqueado. Si la plantilla lleva precio: stands (de la oportunidad de la empresa o elegidos, máx. 3, sin bloquearlos ni reservarlos), opción de compra por stand, **precio** y **descuento** (agregar o editar). El ejecutivo solo puede llegar al tope `discount.exec_max_pct`; sobre el tope, el sistema lo rechaza y lo aplica solo el administrador. La invitación comercial no pide stands |
| 4. Vista previa y acción | PDF con datos reales; aviso si no cabe en una hoja |

| Botón | Acción |
|---|---|
| «Descargar PDF» | Descarga directa |
| «Enviar por correo» | Habilitado solo si el contacto tiene correo registrado. Muestra destinatario y asunto para confirmar y **envía automáticamente desde el correo de EMC** (n8n), con el PDF adjunto y Reply-To del ejecutivo. No se abre ningún programa de correo. Si no hay correo, el botón indica «Agrega un correo al contacto» y abre su edición |

### 3.8 Envíos

| Pestaña | Contenido |
|---|---|
| Cola | Mensajes con estado, destinatario y fecha; «Cancelar envío» |
| Exclusión | Correos, dominios y teléfonos; «Agregar», «Quitar» (confirma) |
| Cuentas de envío | Correo, estado, tope diario, calentamiento; «Enviar correo de prueba» |
| Invitaciones | **Modo: Automático o Manual** (`invitations.mode`), horas de espera (`invitations.wait_hours`), lote, intervalo, ventana y días |

**Automático:** el sistema invita por correo (texto plano) a toda empresa con correo, en estado Prospecto, sin actividad, sin oportunidad, sin invitación previa y fuera de exclusión, pasadas las horas de espera. **Manual:** el administrador o ejecutivo selecciona empresas y presiona «Invitar». En ambos modos se respetan lote, ventana, tope diario y exclusión. Al enviar, la empresa pasa a seguimiento «invitada».

### 3.9 Ejecutivos

Lista: nombre, correo, WhatsApp, estado, oportunidades abiertas, ventas, última conexión. Ventana flotante con formulario y acciones: «Crear», «Editar», «Bloquear/Desbloquear» (marca sus oportunidades para reasignar; confirma), «Desactivar» (confirma), «Restablecer contraseña» (temporal, visible una vez), «Reasignar cartera» (equitativo o elegido), «Ver desempeño».
Formulario: nombre*, correo de acceso*, contraseña temporal* (se cambia al ingresar), cargo, WhatsApp* (E.164; a él se redirige al cliente), correo público (Reply-To y firma), experiencia, recibe asignaciones*, meta de ventas, estado*.

### 3.10 Chat y FAQ

| Pestaña | Contenido |
|---|---|
| Preguntas frecuentes | Pregunta, respuesta, palabras clave, activa; «Nueva», «Editar», «Probar» |
| Asistente IA | Habilitado, prompt, reglas (tono, temas permitidos y prohibidos, datos que nunca revela), mensaje cuando no hay IA, límites; proveedores (Gemini, Groq, OpenRouter: orden, habilitado, estado, «Probar conexión») |
| Conversaciones | Fecha, intención, derivada; transcripción; «Convertir en lead» |

### 3.11 Reportes

Ocupación (por estado, zona y tipo) · Ventas (monto, anticipos, por paquete, ejecutivo y rubro) · Seguimiento y embudo · Desempeño por ejecutivo (oportunidades, tiempo de primer contacto, ventas, meta) · Origen de leads. Filtros de fecha, ejecutivo, rubro y país; «Exportar CSV».

### 3.12 Configuración

| Sección | Campos |
|---|---|
| Empresa | Razón social*, NIT*, correo de envío*, contacto*, dirección*, teléfono, sitio web, logo, datos legales adicionales (campo y valor) |
| Reservas | Duración del bloqueo (30), máximo de stands por solicitud (3), horas de alerta por lead sin contacto (4), días de alerta por inactividad (7) |
| Precios | Moneda ($us), precio base por m², beneficios básicos del stand, forma de pago, vigencia de propuestas, descuento máximo del ejecutivo (0%) |
| Horario | Zona horaria, días y horas laborales, ventana operativa |
| Evento | Nombre, fecha, lugar, meta de ocupación |
| Rubros | Crear, editar, ordenar, activar |
| Textos legales | Leyenda de la constancia, frase de baja de las invitaciones, aviso de datos |
| Usuarios | Administradores y Presidencia: crear, bloquear, desactivar |
| Respaldos | Último respaldo y estado (solo lectura) |

### 3.13 Auditoría

Fecha, usuario, acción, entidad y detalle; filtros; «Exportar». Solo lectura.

---

## 4. Panel del Ejecutivo

Menú: Inicio · Empresas · Plano · Reservas y ventas · Documentos · Mis reportes · Mi perfil. Optimizado para móvil.

### 4.1 Inicio

Tarjetas (oportunidades activas, nuevas sin contactar, propuestas enviadas, reservas, ventas, monto), progreso frente a la meta, «Hoy» (próximas acciones y vencidas) y alertas (lead sin primer contacto, inactividad, bloqueos por expirar).

### 4.2 Empresas (mi cartera)

Misma lista y filtros de seguimiento que 3.2, solo con empresas propias. Ventana flotante de la empresa con las mismas pestañas, sin campos administrativos. Botones: «Agregar empresa», «Importar» (queda en su cartera), «Invitar» (selección con correo), «Marcar No contactar» (motivo), «Exportar». Con **Completar datos** el ejecutivo agrega los datos faltantes que el cliente no dio en el formulario. Si una empresa ya existe: «Posible duplicado enviado a revisión del administrador».

### 4.3 Plano y reservas

Plano interactivo; clic en un stand abre su ventana flotante (datos del cliente solo en stands propios). «Reservar para un cliente» (stand disponible y oportunidad propia). Lista de reservas y ventas: estado, stand, empresa, monto; «Abrir», «Liberar», «Registrar venta».

**«Registrar venta»** (ventana flotante): stand(s)* de la oportunidad; paquete por stand (opcional); monto total* (precio final de las líneas; editable con motivo); anticipo; moneda*; comprobante* si hay anticipo (PDF o imagen, máx. 10 MB); contrato firmado (PDF, puede subirse después); notas. «Confirmar venta»: Reservado → Vendido.

### 4.4 Documentos

Lista (código, tipo, empresa, estado, fecha) y «Nuevo documento» (asistente de 3.7.1, solo empresas de su cartera y plantillas publicadas). «Descargar PDF» y «Enviar por correo» sin aprobación del administrador.

### 4.5 Mis reportes y perfil

Reportes: ocupación general (lectura), mis oportunidades por etapa, mis ventas y mi progreso; «Exportar CSV». Perfil: nombre, foto, cargo, experiencia, WhatsApp (el cambio lo confirma el administrador), correo público; «Cambiar contraseña».

Notificaciones en la campana: nuevo lead asignado, stand bloqueado, bloqueo por expirar o expirado, reasignación, alerta de seguimiento.

---

## 5. Panel de Presidencia (solo lectura)

Menú: Inicio · Plano · Ejecutivos · Reportes. Ningún botón crea, edita, elimina ni cambia estados.

| Pantalla | Contenido |
|---|---|
| Inicio | Ocupación, avance de meta, ventas, embudo, ranking de ejecutivos, proyección lineal al evento |
| Plano | Interactivo, solo lectura, con ventana flotante del stand |
| Ejecutivos | Oportunidades, actividad, ventas y progreso (ventana flotante por ejecutivo) |
| Reportes | Los del administrador con «Exportar CSV» |

---

## 6. Anexo: plantillas de ejemplo

Variables permitidas: `07` §5. `contacto.saludo` es «Estimado/a {nombre}» o, si no hay nombre, «Estimados señores de {empresa}». Los textos comerciales y legales los carga el administrador.

### 6.1 Invitación (texto plano)

```
Asunto: Invitación a exponer en la Expo Inmobiliaria y Construcción EMC El Alto 2027

{{ contacto.saludo }}:

Nos dirigimos a {{ empresa.razon_social }} por su actividad en el rubro de {{ empresa.rubro }}.

EMC Producciones organiza la {{ evento.nombre }}, que se realizará en {{ evento.lugar }} en {{ evento.fecha }}. Contamos con stands interiores y espacios exteriores, con paquetes de distintos beneficios.

Plano y disponibilidad actual: {{ sitio.url }}

Su ejecutivo de cuentas: {{ ejecutivo.nombre }} · {{ ejecutivo.cargo }}
WhatsApp: {{ ejecutivo.whatsapp }} · Correo: {{ ejecutivo.correo }}

Cordialmente,
{{ remitente.razon_social }}
{{ remitente.direccion }}

Si no desea recibir más información, responda con la palabra NO ENVIAR.
```

### 6.2 Constancia de solicitud (PDF, automática)

```
CONSTANCIA DE SOLICITUD DE RESERVA
Código: {{ documento.codigo }}    Fecha y hora: {{ documento.fecha_emision }}
1. Empresa: {{ empresa.razon_social }} · Correo: {{ contacto.correo }} · WhatsApp: {{ contacto.whatsapp }}
2. Stand(s): [tabla: código | zona | tipo | área m² | paquete | valor referencial]
3. Validez del bloqueo: {{ bloqueo.minutos }} minutos, hasta {{ documento.validez_hasta }}
4. Ejecutivo asignado: {{ ejecutivo.nombre }} · {{ ejecutivo.cargo }} · {{ ejecutivo.whatsapp }} · {{ ejecutivo.correo }}
Esta solicitud está sujeta a validación y confirmación por parte del ejecutivo asignado; no constituye una venta confirmada.
```

### 6.3 Propuesta comercial (PDF)

```
Portada: logo · Propuesta de participación · {{ empresa.razon_social }} · {{ documento.fecha_emision }}
1. El evento: {{ evento.nombre }}, {{ evento.lugar }}, {{ evento.fecha }}
2. Stand(s): {{ stand.codigo }} · zona {{ stand.zona }} · {{ stand.tipo }} · {{ stand.area_m2 }} m²
3. Paquete {{ paquete.nombre }} (o stand con beneficios básicos): [lista de beneficios]
4. Inversión: [tabla: concepto | precio de lista | descuento | precio final] en {{ moneda }}
5. Condiciones: [bloque editable] Vigencia: {{ condiciones.vigencia }} · Forma de pago: {{ condiciones.pago }}
6. Contacto: {{ ejecutivo.nombre }} · {{ ejecutivo.whatsapp }} · {{ ejecutivo.correo }}
```

### 6.4 Contrato (PDF)

```
CONTRATO DE PARTICIPACIÓN COMO EXPOSITOR · {{ documento.codigo }}
[bloque editable «partes»] {{ remitente.razon_social }} (NIT {{ remitente.nit }}; {{ remitente.datos_legales }}) y {{ empresa.razon_social }} (NIT {{ empresa.nit }}); representante: texto que completa quien genera el documento
Objeto: stand(s) {{ stand.codigo }}, paquete {{ paquete.nombre }}, evento {{ evento.nombre }}
Precio y forma de pago: {{ total.final }} {{ moneda }}; {{ condiciones.pago }}
[bloques de cláusulas con locked = true: vigencia, obligaciones, cancelación y devoluciones, jurisdicción]
Firmas: espacios para ambas partes
```

Las cláusulas las carga el administrador en la plantilla; sin ellas no se publica el contrato.

### 6.5 Nutrición N1 (texto plano)

```
Asunto: Su stand fue liberado, ¿desea retomarlo?
{{ contacto.saludo }}: el bloqueo temporal del stand {{ stand.codigo }} venció y el espacio volvió a estar disponible. Si todavía le interesa, puede volver a seleccionarlo en {{ sitio.url }} o escribir a {{ ejecutivo.nombre }} ({{ ejecutivo.whatsapp }}).
```

### 6.6 Correo de confirmación (texto plano, con constancia adjunta)

```
Asunto: Recibimos su solicitud {{ documento.codigo }} — {{ evento.nombre }}
{{ contacto.saludo }}: registramos su solicitud; el detalle está en la constancia adjunta.
El bloqueo es válido por {{ bloqueo.minutos }} minutos. Su ejecutivo es {{ ejecutivo.nombre }} ({{ ejecutivo.whatsapp }}, {{ ejecutivo.correo }}) y se comunicará con usted.
Esta solicitud está sujeta a validación y no constituye una venta confirmada.
{{ remitente.razon_social }}
```

Es el único correo automático con PDF adjunto; las invitaciones nunca llevan adjuntos.

### 6.7 Invitación comercial (PDF de una hoja)

Layout `invitacion`. Paquetes, precios y precio por m² vienen de los datos. Bloques editables: `titulo_antes`, `titulo_despues`, `intro`, `seccion_paquetes`, `seccion_valor`, `valor_1/2/3_titulo` y `_texto`, `cta_titulo`, `cta_texto`; su contenido inicial es el texto de `templates/layouts/expoinco/invitacion.html.j2`.
