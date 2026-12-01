# Especificación de paneles y sitio público

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.3 · 1 de diciembre de 2026 · Flujos: `05`. Datos y API: `04`. Plantillas: `07`.

**Convenciones:** `*` = obligatorio. «Confirma» = abre un diálogo de confirmación. Textos de interfaz en español con claves de traducción. Los valores por defecto se cambian en Configuración (§3.21).

---

## 0. Elementos comunes

### 0.1 Estados y colores del stand

| Estado | Color | Significado |
|---|---|---|
| Disponible | Verde | Libre; se puede seleccionar |
| Bloqueado temporal | Ámbar | Retenido por una solicitud; cuenta regresiva para quien tenga permiso |
| Reservado | Azul | Reservado por un ejecutivo; sin plazo automático |
| Vendido | Rojo | Venta registrada |
| Inhabilitado (`enabled = false`) | Gris | Fuera de venta; solo visible para el administrador |

### 0.2 Estructura de los paneles

| Elemento | Función |
|---|---|
| Barra superior | Logo, sección, búsqueda global (empresa, contacto, código de lead), campana, menú de usuario |
| Menú lateral | Módulos según rol; se colapsa en móvil |
| Campana | Últimas notificaciones; «Marcar todas como leídas»; clic abre el recurso |
| Menú de usuario | «Mi perfil», «Cambiar contraseña», «Cerrar sesión» |
| Banner de comunicados | Comunicados vigentes de prioridad alta hasta que se lean |
| Tablas | Paginación por cursor, filtros guardables, orden por columna, exportar CSV donde se indique |
| Formularios | Validación en cliente y servidor, mensajes junto al campo, guardar deshabilitado mientras se envía |
| Acciones destructivas | Siempre con confirmación y motivo si afectan estados o ventas |
| Historial | Cada ficha tiene pestaña «Historial» alimentada por `audit_log` |

Los errores de negocio (por ejemplo «El stand ya no está disponible») se muestran con una acción sugerida; nunca se muestran errores técnicos al usuario público.

---

## 1. Sitio público

### 1.1 Plano interactivo

| Elemento | Función |
|---|---|
| Plano | Componente existente; cada stand toma el color de su estado; se actualiza cada 10–15 s |
| Filtros | Zona, tipo (interior, exterior), solo disponibles |
| Leyenda | Colores de estado |
| Detalle del stand | Código, zona, tipo, dimensiones (3×3 m, 9 m²), precio, beneficios estándar, estado |
| «Seleccionar stand» / «Quitar» | Agrega o saca el stand de la selección (máximo 4); deshabilitado si no está disponible |
| Bandeja de selección | Stands elegidos con su opción de compra y total referencial (precio aplicado: el del paquete o el del stand, sin sumarlos) |
| «Ver paquetes» | Oro (1 stand), Platino (2) y Diamante (4) con precio y beneficios |
| Opción de compra | «Solo stand (beneficios estándar)» o un paquete aplicable al tipo de stand. Elegir un paquete exige seleccionar los `stands_count` stands del paquete, del mismo tipo y zona |
| «Reservar» | Abre el formulario con los stands y paquetes elegidos |

Si un stand cambia de estado mientras el cliente lo mira, el plano lo actualiza y, si estaba en su selección, avisa «Este stand ya no está disponible» y lo quita.

### 1.2 Formulario de solicitud

| Campo | Tipo | Oblig. | Validación |
|---|---|---|---|
| Razón social | Texto | * | 2–150 caracteres |
| NIT | Texto | — | |
| Rubro | Selección | * | Rubros activos; incluye «Otro» |
| País | Selección | * | Bolivia, Perú, Brasil, Argentina, Otro |
| Departamento o región | Selección/Texto | * | Los 9 departamentos si es Bolivia |
| Ciudad | Texto | * | |
| Nombre del contacto | Texto | * | |
| Cargo | Texto | * | |
| Correo | Correo | * | Formato válido; minúsculas |
| WhatsApp | Teléfono con prefijo | * | E.164 con `phonenumbers` |
| Teléfono | Teléfono | — | |
| Stands seleccionados | Solo lectura | * | Con la opción de compra de cada uno |
| Comentarios | Texto largo | — | Hasta 500 caracteres |
| Tratamiento de datos | Casilla | * | Enlace al texto legal |
| Turnstile | Control | * | Antibots |
| Honeypot | Oculto | — | Si se llena, se descarta |

Botones: «Enviar solicitud» (`POST /v1/public/requests`; si el bloqueo es exitoso muestra la confirmación) y «Volver al plano».
Errores: 409 «Uno de los stands ya no está disponible» (vuelve al plano con el stand marcado); 429 «Demasiados intentos, vuelve a intentar en unos minutos»; validación por campo.

### 1.3 Confirmación

| Elemento | Función |
|---|---|
| Código de solicitud | Referencia del lead (EMC-00123) |
| Cuenta regresiva | Tiempo restante del bloqueo (30:00) |
| Datos del ejecutivo | Nombre, cargo, WhatsApp y correo |
| «Descargar constancia (PDF)» | Descarga la constancia |
| «Escribir a mi ejecutivo por WhatsApp» | Abre `wa.me` con mensaje prellenado y código |
| Aviso | «Enviamos un correo con el detalle. Esta solicitud está sujeta a validación y no constituye una venta confirmada.» |

### 1.4 Botón flotante de WhatsApp

Botón flotante → formulario corto: razón social*, nombre del contacto*, cargo*, correo*, WhatsApp*, país*, ciudad*, rubro*, mensaje de consulta*, aceptación de datos*, Turnstile. «Continuar a WhatsApp» registra el lead, asigna ejecutivo y redirige a `wa.me/<número del ejecutivo>?text=...`. «Abrir WhatsApp» aparece si el navegador bloquea la apertura automática.

### 1.5 Chat flotante

| Elemento | Función |
|---|---|
| Burbuja | Abre y minimiza el chat |
| Bienvenida | Indica que es un asistente virtual y que un ejecutivo puede continuar |
| Caja de texto y «Enviar» | Máximo 500 caracteres |
| Sugerencias rápidas | «Precios», «Paquetes», «Ver plano», «Hablar con un ejecutivo» |
| «escribiendo…» | Mientras responde |
| «Dejar mis datos» | Abre el formulario corto dentro del chat |
| «Reservar» | Lleva al plano o abre el formulario con datos precargados |
| «Nueva conversación» | Borra la sesión local |
| Aviso | «Respuestas automáticas; la información final la confirma un ejecutivo» |

---

## 2. Acceso (todos los roles)

| Pantalla | Campos y botones |
|---|---|
| Iniciar sesión | Correo*, contraseña* (mostrar/ocultar), «Ingresar», «¿Olvidaste tu contraseña?». Tras 5 intentos fallidos, bloqueo de 15 minutos |
| Recuperar contraseña | Correo*, «Enviar enlace»; mensaje neutro exista o no |
| Restablecer contraseña | Nueva*, confirmar*, «Guardar»; reglas de complejidad visibles |
| Cambio obligatorio | En el primer ingreso: actual*, nueva*, confirmar* |

---

## 3. Panel del Administrador

Menú: Inicio · Alertas y aprobaciones · Empresas · Importar · Duplicados · Prospección · Oportunidades · Ejecutivos · Asignación · Plano e inventario · Paquetes · Reservas y ventas · Plantillas · Documentos · Campañas · Agentes de IA · Metas y resumen · Chat y FAQ · Comunicados · Reportes · Configuración · Auditoría.

### 3.1 Inicio

| Elemento | Función |
|---|---|
| Ocupación | % y cantidad por estado sobre 52; clic abre Plano e inventario |
| Avance de meta | Reservado + vendido frente a 52 |
| Ventas | Monto vendido y anticipos |
| Embudo | Leads por etapa |
| Leads nuevos | Hoy y esta semana; sin primer contacto |
| Carga por ejecutivo | Oportunidades abiertas por ejecutivo |
| Gráficos | Ocupación por zona y tipo; leads por rubro y por país |
| Alertas | Resumen con contador; abre la bandeja |
| Filtro de fechas | Rango para las tarjetas de períodos |
| «Exportar resumen» | CSV |

### 3.2 Alertas y aprobaciones

| Pestaña | Contenido | Acciones |
|---|---|---|
| Stands por expirar | Bloqueos que vencen en menos de 10 minutos | «Abrir lead», «Contactar ejecutivo» |
| Sin seguimiento | Leads sin primer contacto tras 4 horas laborales o sin actividad por más de 7 días | «Abrir», «Reasignar», «Enviar recordatorio» |
| Reservas inactivas | Reservados sin actividad por más de 7 días | «Abrir», «Liberar», «Posponer 3 días» |
| Documentos en revisión | Propuestas y contratos pendientes | «Revisar», «Aprobar», «Rechazar» |
| Duplicados | Cola de posibles duplicados | «Resolver» |
| Prospección | Sugerencias pendientes | «Revisar» |
| Descuentos | Solicitudes sobre el tope | «Aprobar», «Rechazar», «Contraoferta» |
| Sistema | Campaña pausada, proveedor de IA agotado, n8n detenido, cuenta de envío con error, respaldo antiguo | «Ver detalle» |

### 3.3 Empresas

**Lista:** búsqueda (razón social, correo, WhatsApp); filtros (rubro, país, departamento, ciudad, origen, estado, ejecutivo, con/sin contacto, no contactar); columnas (razón social, rubro, ciudad, contacto principal, correo, WhatsApp, ejecutivo, estado, origen, última actividad). Botones: «Nueva empresa», «Importar Excel», «Exportar» (CSV filtrado), acciones masivas («Reasignar a…», «Marcar No contactar» con confirmación, «Cambiar estado») y «Ver».

**Formulario:** razón social*, NIT, rubro*, país*, departamento*, ciudad*, sitio web, redes, estado* (sugerida, prospecto, en gestión, cliente, descartada), origen (solo lectura), ejecutivo asignado* (o «Equitativo»), No contactar (pide motivo).

**Ficha:** Datos · Contactos (agregar, editar, marcar principal, marcar correo inválido) · Oportunidades · Actividades · Documentos · Envíos · Historial.

### 3.4 Importar

| Paso | Elemento | Función |
|---|---|---|
| 1 | «Descargar plantilla Excel» | Columnas: razón social, rubro, nombre del contacto, cargo, correo, WhatsApp, teléfono, ciudad (país y departamento opcionales) |
| 1 | Zona de carga | `.xlsx` o `.csv`, máximo 5 MB |
| 2 | Mapeo de columnas | Asocia cada columna con un campo; recuerda el mapeo |
| 2 | Asignar a | «Equitativo entre ejecutivos activos», un ejecutivo o «Sin asignar» |
| 3 | Vista previa | Filas válidas, con error y posibles duplicados, con motivo por fila |
| 3 | «Descargar errores» | Excel con filas rechazadas y causa |
| 3 | «Confirmar importación» | Crea empresas y contactos; duplicados a la cola; sin correo, WhatsApp ni teléfono → «sin contacto» |
| 4 | Resumen | Nuevas, duplicadas, con error, sin contacto; «Ver empresas importadas» |

### 3.5 Duplicados

Lista de pares (puntaje y señales) con comparación lado a lado de empresas, oportunidades y ejecutivos. Acciones: «Vincular al registro existente» (opcional: asignar al ejecutivo que la cargó), «Mantener como distintas», «Fusionar» (confirma) y «Dejar en revisión».

### 3.6 Prospección asistida

| Pestaña | Elementos |
|---|---|
| Extraer de texto o enlaces | Caja de texto o URLs, rubro objetivo (opcional), «Extraer empresas» |
| Pendientes de validar | Empresa, rubro, ciudad, contactos hallados, **fuente (enlace) y fragmento**, estado «no verificada» |

Por fila: «Editar», «Aprobar» (pasa a Prospecto y se asigna), «Rechazar». Masivas: «Aprobar seleccionadas», «Rechazar seleccionadas». Los contactos sin respaldo literal en la fuente aparecen vacíos.

### 3.7 Oportunidades

Vista Kanban (columnas por etapa) y lista. Filtros: ejecutivo, etapa, origen, rubro, fechas, sin actividad. Tarjeta/fila: código, empresa, stands, paquete, ejecutivo, etapa, última actividad, días sin actividad. Acciones: «Ver» (ficha del ejecutivo con todas las acciones del administrador), «Reasignar» (ejecutivo y motivo; registra `assignment_history`), «Cambiar etapa» (confirma; «Descartado» exige motivo).

### 3.8 Ejecutivos

**Lista:** nombre, correo, WhatsApp, estado, oportunidades abiertas, ventas, conversión, última conexión.

| Botón | Acción |
|---|---|
| «Crear ejecutivo» / «Editar» | Abre el formulario |
| «Bloquear» / «Desbloquear» | Impide el ingreso; sus oportunidades abiertas quedan marcadas para reasignación (confirma) |
| «Desactivar» | Baja lógica; deja de recibir asignaciones (confirma) |
| «Restablecer contraseña» | Contraseña temporal, visible una vez |
| «Reasignar cartera» | Transfiere oportunidades abiertas (equitativo o elegido) |
| «Ver desempeño» | Embudo, actividad, ventas y progreso |

**Formulario:** nombre completo*, correo de acceso* (único), contraseña temporal* al crear (obliga a cambiarla), cargo, WhatsApp* (E.164; a este número se redirige al cliente), correo público (Reply-To y firma), experiencia, recibe asignaciones*, meta de ventas, estado* (activo, bloqueado, inactivo).

### 3.9 Asignación

Modo vigente «Equitativa por carga»; tabla de carga (ejecutivo, abiertas, nuevas sin contactar, sin contacto); «Reasignar oportunidades» (selección múltiple y destino); «Redistribuir equitativamente» (reparte las marcadas para reasignación; confirma); historial.

### 3.10 Plano e inventario

| Elemento | Función |
|---|---|
| Plano con estados | El del sitio, con detalle interno (empresa y ejecutivo de cada reserva) |
| Tabla de stands | Código, zona, tipo, área, precio por m², estado, empresa, ejecutivo, expira en |
| Filtros | Zona, tipo, estado |
| «Crear stand» | Código*, zona*, tipo*, área* (9), precio por m²*, referencia del plano, notas |
| «Editar» | Mismos campos; el precio nuevo no altera lo ya ofrecido |
| «Cambiar estado» | Estado destino permitido (`04` §2); motivo* (confirma) |
| «Inhabilitar» / «Habilitar» | Saca o devuelve el stand a la venta; no con reserva activa |
| «Historial» | `stand_events` |
| «Ajustar precio por m² masivo» | Sobre una selección, con vista previa (confirma) |

### 3.11 Paquetes

| Campo | Oblig. | Descripción |
|---|---|---|
| Nombre | * | Oro, Platino, Diamante u otro |
| Precio | * | Total del paquete; incluye sus stands y reemplaza su precio |
| Cantidad de stands | * | Oro 1, Platino 2, Diamante 4 |
| Beneficios | * | Lista ordenable de viñetas |
| Aplica a | * | Interior, exterior o ambos |
| Activo | * | |
| Orden | — | Posición en el sitio |

Botones: «Crear paquete», «Editar», «Activar/Desactivar», «Reordenar». Un paquete con ventas no se elimina; se desactiva.

### 3.12 Reservas y ventas

Lista: código, empresa, stands, paquete, estado, monto, anticipo, ejecutivo, fechas; filtros por estado, ejecutivo, zona, tipo y fechas. Ficha: datos, comprobante y contrato (ver/descargar), historial.

| Botón | Acción |
|---|---|
| «Confirmar venta» | Formulario de venta (4.6) |
| «Liberar stand» | Reservado → Disponible; motivo; lead a Descartado o etapa anterior (confirma) |
| «Cancelar venta» | Vendido → Disponible; solo administrador; motivo* (confirma) |
| «Exportar» | CSV |
| «Registrar venta directa» | Formulario de 3.12.1 |

#### 3.12.1 Venta directa (solo administrador)

Registra stands vendidos fuera del flujo web; no pasa por bloqueo ni reserva.

| Campo | Oblig. | Descripción |
|---|---|---|
| Empresa | * | Existente o nueva (razón social*, rubro*, país*, ciudad*, NIT opcional); avisa de posibles duplicados |
| Contacto | — | Nombre, cargo, correo, WhatsApp |
| Stand(s) | * | Solo disponibles y habilitados |
| Opción de compra | * | Por stand: «Solo stand» o paquete |
| Ejecutivo que cerró la venta | * | Todo lead tiene ejecutivo |
| Monto total | * | Calculado con `04` §1.8; editable solo con motivo |
| Anticipo pagado | — | |
| Moneda | * | Por defecto la de Configuración |
| Fecha de la venta | — | Por defecto hoy |
| Comprobante de pago | — | PDF o imagen, máximo 10 MB |
| Contrato firmado | — | PDF |
| Notas | — | |

«Registrar venta» (confirma): stand Disponible → Vendido; lead creado en Vendido (origen `carga_admin`); reserva `vendido`; auditoría. Si algún stand ya no está disponible, no se registra nada y se indica cuál.

### 3.13 Plantillas

**Lista:** nombre, tipo, canal, versión, predeterminada, estado.

| Botón | Acción |
|---|---|
| «Nueva plantilla» | Tipo (constancia, invitación por correo, invitación comercial, propuesta, contrato, nutrición) y layout (`membrete` o `invitacion` para PDF; `07` §6) |
| «Editar contenido» | Abre el editor |
| «Vista previa» | PDF o correo con datos de ejemplo |
| «Publicar versión» | Crea una versión activa nueva |
| «Restaurar versión» | Vuelve a una anterior |
| «Marcar como predeterminada» | La usada por defecto para ese tipo |
| «Duplicar» / «Archivar» | Copia o retira la plantilla |

**Editor:** nombre*, asunto (solo correo), cuerpo* por bloques (texto, texto con formato o cláusula; en contratos, interruptor «Bloqueado»); «Insertar variable» (lista blanca de `07` §5); validador de variables desconocidas; vista previa lateral que avisa si no cabe en una hoja. «Publicar versión» de un contrato se rechaza si alguna cláusula está vacía.

**Tema y marca (solo administrador):** logo, color dorado (`#F5B301`) y oscuro de ondas (`#3A3A3A`), textos del encabezado (`marca.nombre`, `marca.subtitulo`) y del pie (`marca.firma_pie`), «Vista previa» y «Publicar tema». Las tipografías (Montserrat y Fira Sans) no se cambian. El HTML y CSS de los layouts viven en el repositorio.

### 3.14 Documentos

| Elemento | Función |
|---|---|
| Bandeja | Código, tipo, empresa, creado por (agente/usuario), estado, fecha; filtros por estado, tipo y ejecutivo |
| «Abrir» | Vista previa del PDF y datos usados |
| «Aprobar» / «Rechazar» | En revisión → Aprobado; o devuelve a Borrador con comentario |
| «Descargar» | PDF; contratos no aprobados con marca de agua BORRADOR |
| «Enviar» | Por correo (n8n) desde la cuenta de la empresa; solo documentos aprobados |
| «Anular» | Marca anulado; no se puede enviar |
| «Nuevo documento» | Asistente de 3.14.1 (cualquier empresa) |

#### 3.14.1 Asistente «Nuevo documento» (administrador y ejecutivo)

El ejecutivo ve solo las empresas de su cartera. También se abre desde la ficha de una empresa («Generar documento») con la empresa elegida.

| Paso | Qué se elige | Reglas |
|---|---|---|
| 1. Empresa | Empresa y contacto destinatario* | Por defecto el contacto principal |
| 2. Plantilla | Constancia, propuesta, contrato (borrador) o invitación comercial | Disponibles aunque no haya oportunidad |
| 3. Datos comerciales | Constancia, propuesta y contrato: una oportunidad de la empresa o, si no tiene, los **stands** (disponibles y habilitados, máximo 4) con su opción de compra y descuento opcional. Invitación comercial: sin stands; usa los paquetes activos y el precio por m², y una vigencia opcional | Precio con `04` §1.8; descuento sobre el tope pide aprobación. Los stands elegidos así **no se bloquean ni se reservan** |
| 4. Texto | Editor por bloques; se edita cualquier bloque salvo los bloqueados | Variables como fichas no editables; «Restaurar bloque»; aviso si no cabe en una hoja |
| 5. Revisar y enviar | «Vista previa» (PDF con datos reales) y botones | Un documento En revisión o Aprobado que se edita vuelve a Borrador |

| Botón | Acción |
|---|---|
| «Descargar PDF» | Descarga directa; contratos no aprobados con marca de agua |
| «Enviar por correo» | Desde la cuenta de la empresa, con el PDF adjunto y Reply-To del ejecutivo; confirma destinatario y asunto; solo documentos aprobados |
| «Enviar por WhatsApp» | Abre `wa.me/<WhatsApp del contacto>` con texto sugerido (editable) y enlace firmado de 7 días; no adjunta el archivo; sin WhatsApp, «Copiar enlace»; la actividad se registra con «Contacté por WhatsApp» |
| «Enviar a revisión» | Para documentos que exigen aprobación según `documents.approval`; lo creado por el administrador queda aprobado al confirmar (el contrato sigue en Borrador hasta su aprobación expresa) |

Los contratos nunca se envían sin aprobación humana.

### 3.15 Campañas y difusión

| Pestaña | Contenido |
|---|---|
| Campañas | Estado, destinatarios, enviados, fallidos, pendientes |
| Cola de envíos | Mensajes en cola con fecha; «Cancelar envío» |
| Lista de exclusión | Correos, dominios y teléfonos; «Agregar», «Quitar» (confirma) |
| Cuentas de envío | Estado y tope diario de cada cuenta |

**Formulario de campaña:** nombre*, segmento* (rubros, país, departamento, estado prospecto, ejecutivo, con correo), plantilla de invitación* (versión activa), cuenta de envío*, fecha de inicio*, ventana horaria y días* (08:30–18:00, lunes a sábado, hora de La Paz), tamaño de lote* (8–12), intervalo entre lotes* (20–40 min con variación aleatoria), tope diario* (respeta el calentamiento), seguimiento único N2 (activar y días de espera, 5–7).

Botones: «Previsualizar destinatarios» (con exclusiones y motivos), «Enviar prueba» (al correo del administrador), «Programar», «Pausar» / «Reanudar», «Cancelar» (confirma).

### 3.16 Agentes de IA

Una tarjeta por módulo (Atención, Prospección, Contenido, Difusión).

| Elemento | Función |
|---|---|
| «Habilitado» | Enciende o apaga el módulo |
| «Modo» | Automático · Con aprobación · Apagado (`06` §1) |
| Editor de prompt | «Guardar» crea versión; «Restaurar» vuelve a una anterior |
| Reglas | Tono, longitud máxima, temas permitidos y prohibidos, datos que nunca revela, límite diario de ejecuciones |
| Perfil de modelo | Lista de proveedores que usa |
| «Probar» | Entrada de ejemplo, resultado, proveedor, tokens y tiempo; sin efectos reales |
| «Ejecuciones» | Fecha, disparador, estado, proveedor, tokens, latencia; clic muestra entrada y salida |
| «Versiones» | Historial de prompts y reglas con autor |

**Proveedores de IA:** lista ordenable (Gemini, Groq, OpenRouter; arrastrar cambia la prioridad), interruptor por proveedor, estado (activo, pausado hasta una hora, sin clave, agotado), uso del día y «Probar conexión».

### 3.17 Metas y resumen semanal

Metas del evento (ocupación objetivo y metas por rubro); rubros objetivo (prioridad y activo); resumen semanal calculado por SQL (ocupación por zona y tipo, embudo, leads por rubro y país, desempeño por ejecutivo y comparación con la semana anterior; sin texto de IA); «Generar ahora»; historial.

### 3.18 Chat y preguntas frecuentes

| Pestaña | Elementos |
|---|---|
| Preguntas frecuentes | Pregunta, respuesta, palabras clave, idioma, activa; «Nueva», «Editar», «Activar/Desactivar», «Probar» |
| Información aprobada | Bloques de texto del evento, precios y reglas que el agente puede usar |
| Conversaciones | Fecha, intención, derivada o no; transcripción; «Convertir en lead» |
| Límites | Mensajes por IP y por conversación; mensaje cuando no hay IA |

### 3.19 Comunicados

Campos: título*, mensaje* (texto enriquecido básico), audiencia* (todos los ejecutivos o uno), prioridad* (normal o alta; alta se muestra como banner), vigencia (desde y hasta). Botones: «Publicar», «Guardar borrador», «Archivar». Muestra cuántos ejecutivos lo leyeron.

### 3.20 Reportes

| Reporte | Contenido |
|---|---|
| Ocupación | Por estado, zona y tipo; evolución |
| Ventas | Monto, anticipos, por paquete, ejecutivo y rubro |
| Embudo | Conversión entre etapas |
| Desempeño por ejecutivo | Oportunidades, actividades, tiempos de primer contacto, ventas, progreso frente a meta |
| Campañas | Enviados, fallidos, omitidos, respuestas registradas |
| Origen de leads | Web, chat, WhatsApp, carga, campaña, prospección |
| Rubros y países | Cobertura y conversión |
| Actividad | Actividades por ejecutivo y día |

Filtros de fecha, ejecutivo, rubro y país; «Exportar CSV». Un ejecutivo solo accede a sus reportes.

### 3.21 Configuración

| Sección | Campos y botones |
|---|---|
| Datos de la empresa | Razón social*, NIT*, correo de envío*, contacto*, dirección*, teléfono, sitio web, logo y datos legales adicionales (campo y valor, por ejemplo representante legal); se usan en correos, constancias y contratos |
| Cuentas de envío | «Registrar cuenta» (correo del buzón SMTP, nombre de su credencial en n8n), tope diario, inicio de calentamiento, «Enviar correo de prueba», estado. La contraseña SMTP se guarda solo en n8n |
| Reglas de reserva | Duración del bloqueo (30 min), máximo de stands por solicitud (4), días de alerta por reserva inactiva (7), horas de alerta por lead sin contacto (4) |
| Precios y beneficios | Moneda ($us), precio base por m², beneficios estándar del stand, forma de pago, vigencia de propuestas |
| Descuentos | Descuento máximo del ejecutivo sin aprobación (0%) |
| Documentos | Aprobación por tipo: propuesta (sí) e invitación comercial (no) editables; constancia (no) y contrato (siempre) fijos |
| Horario y automatización | Zona horaria, días y horas laborales, ventana operativa de n8n |
| Evento | Nombre, fecha, lugar, metas generales |
| Rubros | Crear, editar, ordenar, activar |
| Textos legales | Leyenda de la constancia, frase de baja de las invitaciones, aviso de datos |
| Notificaciones | Canales activos (panel y correo) |
| Administradores | Crear, bloquear y desactivar administradores y usuarios de Presidencia |
| Respaldos | Último respaldo y estado (solo lectura) |

### 3.22 Auditoría

Fecha, usuario, acción, entidad y detalle; filtros por usuario, acción, entidad y fechas; «Exportar». Solo lectura.

---

## 4. Panel del Ejecutivo

Menú: Inicio · Mis oportunidades · Seguimiento manual · Mi cartera · Plano · Reservas y ventas · Documentos · Plantillas · Notificaciones · Comunicados · Mis reportes · Mi perfil. Optimizado para móvil.

### 4.1 Inicio

Tarjetas (oportunidades activas, nuevas sin contactar, propuestas enviadas, reservas, ventas, monto vendido); progreso frente a la meta si existe; «Hoy» (próximas acciones y vencidas); alertas (leads sin primer contacto, reservas sin actividad, bloqueos por expirar); comunicados vigentes; accesos rápidos («Nueva empresa», «Importar cartera», «Ver plano»).

### 4.2 Mis oportunidades

Pestañas: Nuevas · En seguimiento · Con propuesta · Reservadas · Vendidas · Descartadas. Fila: código, empresa, contacto, stands, paquete, etapa, días sin actividad, próxima acción.

| Botón | Función |
|---|---|
| «Abrir» | Ficha |
| «Contacté por WhatsApp» | Registra primer contacto y actividad en un clic |
| «WhatsApp» | Abre `wa.me` al contacto con texto sugerido |
| «Llamar» | Abre el marcador |
| «Correo» | Abre «Nuevo correo» (documento o mensaje; sale por n8n) |
| «Registrar actividad» | Diálogo rápido |

### 4.3 Seguimiento manual

Empresas asignadas sin correo, WhatsApp ni teléfono («Seguimiento manual: busca un medio de contacto»). Acciones: «Completar datos» (al guardar pasa a la lista normal), «Registrar actividad», «Descartar» (motivo).

### 4.4 Ficha de la oportunidad

| Bloque | Contenido y acciones |
|---|---|
| Encabezado | Código, empresa, etapa, ejecutivo, origen, mensaje del cliente |
| Empresa y contacto | Editables dentro de lo permitido; «Marcar No contactar» (motivo) |
| Stands y paquete | Stands, paquete, precio aplicado, descuento, total |
| «Ajustar descuento» | Porcentaje o monto, motivo*; dentro del tope se aplica; sobre el tope crea solicitud al administrador |
| Línea de tiempo | Actividades, etapas, documentos, envíos, avisos del sistema |
| «Registrar actividad» | Tipo*, resumen*, fecha y hora, próxima acción |
| «Cambiar etapa» | «Descartado» exige motivo |
| «Generar documento» | Asistente de 3.14.1 con la empresa elegida |
| «Reservar stand» | Stand → Reservado; detiene el conteo (confirma) |
| «Registrar venta» | Formulario de 4.6 |
| «Liberar stand» | Reservado o bloqueado → Disponible; motivo y destino del lead (confirma) |
| «Descartar oportunidad» | Motivo; libera stands bloqueados o reservados |

### 4.5 Mi cartera

Tabla de empresas propias (razón social, rubro, ciudad, contacto, estado, última actividad). Botones: «Agregar empresa» (sin campos administrativos), «Importar Excel» (asistente de 3.4; quedan en su cartera), «Enviar invitación» (selección; encola invitaciones de texto plano para empresas con correo, sujetas a lote, tope y exclusión), «Marcar No contactar» (motivo), «Exportar» (CSV). Si una empresa ya existe: «Posible duplicado enviado a revisión del administrador» y no se crea un registro nuevo.

### 4.6 Plano y reservas

**Plano:** estado de todos los stands; datos de clientes solo en sus propios stands. «Reservar para un cliente»: stand disponible y oportunidad propia.

**Formulario «Registrar venta»**

| Campo | Oblig. | Descripción |
|---|---|---|
| Stand(s) | * | De la oportunidad |
| Paquete | — | Por stand; sin paquete rige el precio del stand |
| Monto total | * | Calculado (precio aplicado − descuento); editable solo con motivo |
| Anticipo pagado | — | |
| Moneda | * | |
| Comprobante de pago | * si hay anticipo | PDF o imagen, máximo 10 MB |
| Contrato firmado | — | PDF; puede subirse después |
| Notas | — | |

«Confirmar venta»: Reservado → Vendido (rojo), etapa Vendido y actividad registrada. Lista de reservas y ventas: estado, stand, empresa, monto, fechas; acciones «Abrir», «Liberar», «Registrar venta».

### 4.7 Documentos

Lista (código, tipo, empresa, estado, fecha). «Nuevo documento»: asistente de 3.14.1 limitado a su cartera, con «Descargar PDF», «Enviar por correo» y «Enviar por WhatsApp». «Enviar a revisión» para documentos que exigen aprobación. Edita todo el texto salvo las cláusulas bloqueadas; los contratos nunca se envían sin aprobación humana.

### 4.8 Plantillas (solo lectura)

Lista de plantillas del administrador con «Vista previa». Los ejecutivos no crean ni editan plantillas.

### 4.9 Notificaciones y comunicados

Notificaciones: nuevo lead asignado, stand bloqueado, bloqueo expirado, documento aprobado o rechazado, descuento decidido, reasignación, alerta de seguimiento; «Marcar como leída» / «Marcar todas». Comunicados vigentes y anteriores; «Marcar como leído».

### 4.10 Mis reportes

Ocupación general (solo lectura), mis oportunidades por etapa, mi actividad, mis ventas y mi progreso. Filtros de fecha; «Exportar CSV».

### 4.11 Mi perfil

Editables: nombre completo, foto, cargo (aparece en documentos), experiencia, WhatsApp (el cambio requiere confirmación del administrador), correo público. No editables: recibe asignaciones y estado. Botones «Guardar» y «Cambiar contraseña».

---

## 5. Panel de Presidencia (solo lectura)

Menú: Inicio · Ocupación · Ventas · Embudo · Ejecutivos · Reportes · Comunicados. Ningún botón crea, edita, elimina ni cambia estados.

| Pantalla | Contenido |
|---|---|
| Inicio | Ocupación, avance de meta, ventas, embudo resumido, leads nuevos, ranking de ejecutivos |
| Ocupación | Plano de solo lectura y tabla por zona y tipo |
| Ventas | Monto vendido, anticipos, por paquete y rubro, proyección lineal simple al evento |
| Embudo | Conversión por etapa |
| Ejecutivos | Oportunidades, actividad, ventas y progreso por ejecutivo |
| Reportes | Los del administrador con «Exportar CSV» |
| Comunicados | Lectura |

---

## 6. Anexo: plantillas de ejemplo

Estructuras con las variables permitidas (`07` §5). Los textos comerciales y legales los carga el administrador en Plantillas.

### 6.1 Invitación (texto plano)

```
Asunto: Invitación a exponer en la Expo Inmobiliaria y Construcción EMC El Alto 2027

Estimado/a {{ contacto.nombre }}:

{% if frase_personalizada %}{{ frase_personalizada }}{% else %}Nos dirigimos a {{ empresa.razon_social }} por su actividad en el rubro de {{ empresa.rubro }}.{% endif %}

EMC Producciones organiza la {{ evento.nombre }}, que se realizará en {{ evento.lugar }} en {{ evento.fecha }}. Contamos con stands interiores y espacios exteriores en cuatro zonas, con paquetes de participación de distintos beneficios.

Puede ver el plano y la disponibilidad actual en {{ sitio.url }}.

Su ejecutivo de cuentas asignado:
{{ ejecutivo.nombre }} · {{ ejecutivo.cargo }}
WhatsApp: {{ ejecutivo.whatsapp }} · Correo: {{ ejecutivo.correo }}

Cordialmente,
{{ remitente.razon_social }}
{{ remitente.direccion }}

Si no desea recibir más información, responda con la palabra NO ENVIAR.
```

### 6.2 Constancia de solicitud de reserva (PDF, automática)

```
CONSTANCIA DE SOLICITUD DE RESERVA
Código: {{ documento.codigo }}    Fecha y hora: {{ documento.fecha_emision }}

1. Datos de la empresa
Razón social: {{ empresa.razon_social }}    NIT: {{ empresa.nit }}
Contacto: {{ contacto.nombre }} ({{ contacto.cargo }})
Correo: {{ contacto.correo }}    WhatsApp: {{ contacto.whatsapp }}

2. Stand(s) solicitado(s)
[tabla: código | zona | tipo | área m² | paquete | valor referencial]

3. Plazo de validez del bloqueo
{{ bloqueo.minutos }} minutos, hasta {{ documento.validez_hasta }}.

4. Ejecutivo asignado
{{ ejecutivo.nombre }} · {{ ejecutivo.cargo }} · {{ ejecutivo.whatsapp }} · {{ ejecutivo.correo }}

Esta solicitud está sujeta a validación y confirmación por parte del ejecutivo asignado; no constituye una venta confirmada.
```

### 6.3 Propuesta comercial (PDF)

```
Portada: logo · Propuesta de participación · {{ empresa.razon_social }} · {{ documento.fecha_emision }}
1. El evento: {{ evento.nombre }}, {{ evento.lugar }}, {{ evento.fecha }}
2. Stand(s) propuesto(s): {{ stand.codigo }} · zona {{ stand.zona }} · {{ stand.tipo }} · {{ stand.area_m2 }} m²
3. Paquete {{ paquete.nombre }} (o stand con beneficios estándar): [lista: paquete.beneficios o stand.beneficios_estandar]
4. Inversión: [tabla: concepto | precio aplicado | descuento | total final] en {{ moneda }}
5. Condiciones comerciales: [bloque editable por el ejecutivo]
   Vigencia: {{ condiciones.vigencia }}    Forma de pago: {{ condiciones.pago }}
6. Próximos pasos y contacto: {{ ejecutivo.nombre }} · {{ ejecutivo.whatsapp }} · {{ ejecutivo.correo }}
```

### 6.4 Contrato (borrador, siempre con aprobación humana)

```
MARCA DE AGUA: BORRADOR hasta aprobación
CONTRATO DE PARTICIPACIÓN COMO EXPOSITOR · {{ documento.codigo }}
[bloque editable «partes»] {{ remitente.razon_social }} (NIT {{ remitente.nit }}; {{ remitente.datos_legales }}) y {{ empresa.razon_social }} (NIT {{ empresa.nit }}); representante: texto que completa quien genera el documento
Objeto: stand(s) {{ stand.codigo }}, paquete {{ paquete.nombre }}, evento {{ evento.nombre }}
Precio y forma de pago: {{ total.final }} {{ moneda }}; {{ condiciones.pago }}
[bloques de cláusulas con locked = true: vigencia, obligaciones de cada parte, cancelación y devoluciones, jurisdicción]
Firmas: espacios para ambas partes
```

Las cláusulas las carga el administrador en la plantilla de contrato; sin ellas el sistema no genera ni envía contratos.

### 6.5 Nutrición (texto plano)

```
N1. Bloqueo expirado
Asunto: Su stand fue liberado, ¿desea retomarlo?
Estimado/a {{ contacto.nombre }}: el bloqueo temporal del stand {{ stand.codigo }} venció y el espacio volvió a estar disponible. Si todavía le interesa, puede volver a seleccionarlo en {{ sitio.url }} o escribir a {{ ejecutivo.nombre }} ({{ ejecutivo.whatsapp }}).

N2. Seguimiento de invitación sin respuesta (una sola vez, a los 5–7 días)
Asunto: Seguimos a su disposición para la {{ evento.nombre }}
Estimado/a {{ contacto.nombre }}: le escribimos nuevamente por la invitación a exponer. Si desea ver el plano y los paquetes, están en {{ sitio.url }}. {{ ejecutivo.nombre }} ({{ ejecutivo.whatsapp }}) puede atenderle.
```

### 6.6 Correo de confirmación al cliente (texto plano)

```
Asunto: Recibimos su solicitud {{ documento.codigo }} — {{ evento.nombre }}
Estimado/a {{ contacto.nombre }}: registramos su solicitud para el/los stand(s) indicados en la constancia adjunta.
El bloqueo es válido por {{ bloqueo.minutos }} minutos. Su ejecutivo asignado es {{ ejecutivo.nombre }} ({{ ejecutivo.whatsapp }}, {{ ejecutivo.correo }}) y se comunicará con usted.
Esta solicitud está sujeta a validación y no constituye una venta confirmada.
{{ remitente.razon_social }}
```

Es el único correo transaccional con PDF adjunto que sale sin aprobación; las invitaciones nunca llevan adjuntos.

### 6.7 Invitación comercial (PDF de una hoja)

Layout `invitacion`. Los paquetes, sus precios y el precio por m² vienen de los datos y no se editan en el texto. Bloques editables: `titulo_antes`, `titulo_despues`, `intro`, `seccion_paquetes`, `seccion_valor`, `valor_1_titulo`/`valor_1_texto`, `valor_2_titulo`/`valor_2_texto`, `valor_3_titulo`/`valor_3_texto`, `cta_titulo`/`cta_texto`. Su contenido inicial es el texto del layout `templates/layouts/expoinco/invitacion.html.j2`.
