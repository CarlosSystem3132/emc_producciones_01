# Especificación de Paneles y Sitio Público
## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 29 de noviembre de 2026 · Complementa a `01-documento-maestro.md` y `02-arquitectura-y-modelo-de-datos.md`

**Convenciones de lectura:** `*` = obligatorio. «Confirma» = abre un diálogo de confirmación. Todos los textos de interfaz se escriben en español con claves de traducción. Los valores por defecto marcados como «propuesta» pueden cambiarse en Configuración.

---

## 0. Elementos comunes

### 0.1 Estados y colores del stand

| Estado | Color | Significado |
|---|---|---|
| Disponible | Verde | Libre; se puede seleccionar |
| Bloqueado temporal | Ámbar | Retenido por una solicitud; muestra cuenta regresiva a quien tenga permiso |
| Reservado | Azul | Un ejecutivo lo reservó; sin plazo automático |
| Vendido | Rojo | Venta registrada |
| Inhabilitado (`enabled = false`) | Gris | Fuera de venta; solo visible para administrador |

### 0.2 Estructura de los paneles

| Elemento | Función |
|---|---|
| Barra superior | Logo, nombre de la sección, búsqueda global (empresa, contacto, código de lead), campana de notificaciones, menú de usuario |
| Menú lateral | Módulos según rol; se colapsa en móvil |
| Campana | Lista las últimas notificaciones; botón «Marcar todas como leídas»; clic en una abre el recurso |
| Menú de usuario | «Mi perfil», «Cambiar contraseña», «Cerrar sesión» |
| Banner de comunicados | Muestra comunicados vigentes de prioridad alta hasta que se lean |
| Tablas | Paginación por cursor, filtros guardables, orden por columna, exportar a CSV donde se indique |
| Formularios | Validación en cliente y servidor, mensajes junto al campo, botón de guardar deshabilitado mientras se envía |
| Acciones destructivas | Siempre con confirmación y motivo cuando afectan estados o ventas |
| Historial | Cada ficha tiene pestaña «Historial» alimentada por `audit_log` |

### 0.3 Mensajes y errores

Los errores de negocio (por ejemplo «El stand ya no está disponible») se muestran en un aviso claro con una acción sugerida. Nunca se muestran errores técnicos al usuario público.

---

## 1. Sitio público (cliente potencial)

### 1.1 Plano interactivo

| Elemento | Función |
|---|---|
| Plano | Componente interactivo existente; cada stand toma el color de su estado; se actualiza cada 10–15 s |
| Filtros | Zona (Este, Oeste, Norte, Sur), tipo (interior, exterior), solo disponibles |
| Leyenda | Colores de estado |
| Panel de detalle del stand | Código, zona, tipo, dimensiones (3×3 m, 9 m²), precio del stand, beneficios estándar, estado |
| Botón «Seleccionar stand» | Agrega el stand a la selección (máximo configurable, propuesta 3); deshabilitado si no está disponible |
| Botón «Quitar» | Saca el stand de la selección |
| Bandeja de selección | Lista de stands elegidos con su opción de compra; total referencial (precio aplicado: el del paquete o el del stand, sin sumarlos) |
| Botón «Ver paquetes» | Muestra Oro, Platino y Diamante con precio y beneficios |
| Opción de compra (por stand) | Radio: «Solo stand (beneficios estándar)» o uno de los paquetes aplicables al tipo de stand. El paquete incluye el stand y reemplaza su precio; no es obligatorio |
| Botón «Reservar este stand» | Abre el formulario de solicitud con los stands y paquetes elegidos |

Si un stand cambia de estado mientras el cliente lo mira, el plano lo actualiza y, si estaba en su selección, avisa «Este stand ya no está disponible» y lo quita.

### 1.2 Formulario de solicitud de reserva

| Campo | Tipo | Oblig. | Validación y descripción |
|---|---|---|---|
| Razón social | Texto | * | 2–150 caracteres |
| NIT | Texto | — | Opcional en el formulario (P5) |
| Rubro | Selección | * | Lista de rubros activos; incluye «Otro» |
| País | Selección | * | Bolivia, Perú, Brasil, Argentina, Otro |
| Departamento o región | Selección/Texto | * | Los 9 departamentos si el país es Bolivia |
| Ciudad | Texto | * | |
| Nombre del contacto | Texto | * | |
| Cargo | Texto | * | |
| Correo | Correo | * | Formato válido; se normaliza a minúsculas |
| WhatsApp | Teléfono con prefijo de país | * | Formato E.164 con `phonenumbers` |
| Teléfono | Teléfono | — | |
| Stands seleccionados | Solo lectura | * | Con la opción de compra de cada stand |
| Comentarios | Texto largo | — | Hasta 500 caracteres |
| Aceptación de tratamiento de datos | Casilla | * | Enlace al texto legal |
| Turnstile | Control | * | Antibots |
| Campo trampa (honeypot) | Oculto | — | Si se llena, se descarta |

| Botón | Acción |
|---|---|
| «Enviar solicitud» | Llama a `POST /v1/public/requests`; si el bloqueo es exitoso muestra la pantalla de confirmación |
| «Volver al plano» | Regresa sin enviar |

**Errores:** 409 «Uno de los stands ya no está disponible» (devuelve al plano con el stand marcado); 429 «Demasiados intentos, vuelve a intentar en unos minutos»; validación por campo.

### 1.3 Pantalla de confirmación

| Elemento | Función |
|---|---|
| Código de solicitud | Referencia del lead (por ejemplo EMC-00123) |
| Cuenta regresiva | Tiempo restante del bloqueo (30:00) |
| Datos del ejecutivo | Nombre, cargo, WhatsApp y correo del ejecutivo asignado |
| Botón «Descargar constancia (PDF)» | Descarga la constancia de solicitud |
| Botón «Escribir a mi ejecutivo por WhatsApp» | Abre `wa.me` con mensaje prellenado y código |
| Aviso | «Enviamos un correo con el detalle. Esta solicitud está sujeta a validación y no constituye una venta confirmada.» |

### 1.4 Botón flotante de WhatsApp

| Elemento | Función |
|---|---|
| Botón flotante | Abre el formulario corto |
| Formulario corto | Razón social*, nombre del contacto*, cargo*, correo*, WhatsApp*, país*, ciudad*, rubro*, mensaje de consulta*, aceptación de datos*, Turnstile |
| Botón «Continuar a WhatsApp» | Registra el lead, asigna ejecutivo y redirige a `wa.me/<número del ejecutivo>?text=...` |
| Botón de respaldo «Abrir WhatsApp» | Aparece si el navegador bloquea la apertura automática |

### 1.5 Chat flotante

| Elemento | Función |
|---|---|
| Burbuja | Abre y minimiza el chat |
| Mensaje de bienvenida | Indica que es un asistente virtual y que un ejecutivo puede continuar |
| Caja de texto y «Enviar» | Envía el mensaje (máximo 500 caracteres) |
| Sugerencias rápidas | «Precios», «Paquetes», «Ver plano», «Hablar con un ejecutivo» |
| Indicador «escribiendo…» | Mientras responde |
| Botón «Dejar mis datos» | Abre el formulario corto dentro del chat |
| Botón «Reservar» (acción de interfaz) | Lleva al plano o abre el formulario con datos precargados |
| Botón «Nueva conversación» | Borra la sesión local |
| Aviso | «Respuestas automáticas; la información final la confirma un ejecutivo» |

---

## 2. Acceso (todos los roles)

| Pantalla | Campos y botones |
|---|---|
| Iniciar sesión | Correo*, Contraseña* (con mostrar/ocultar), botón «Ingresar», enlace «¿Olvidaste tu contraseña?». Tras 5 intentos fallidos la cuenta se bloquea 15 minutos (propuesta) |
| Recuperar contraseña | Correo*, botón «Enviar enlace»; mensaje neutro tanto si existe como si no |
| Restablecer contraseña | Nueva contraseña*, Confirmar*, botón «Guardar»; reglas de complejidad visibles |
| Cambio obligatorio | Se muestra en el primer ingreso: Contraseña actual*, Nueva*, Confirmar* |

---

## 3. Panel del Administrador

Menú lateral: Inicio · Alertas y aprobaciones · Empresas · Importar · Duplicados · Prospección · Oportunidades · Ejecutivos · Asignación · Plano e inventario · Paquetes · Reservas y ventas · Plantillas · Documentos · Campañas · Agentes de IA · Metas y resumen · Chat y FAQ · Comunicados · Reportes · Configuración · Auditoría.

### 3.1 Inicio (dashboard)

| Elemento | Función |
|---|---|
| Tarjeta Ocupación | % y cantidad por estado (disponible, bloqueado, reservado, vendido), sobre 52; clic abre Plano e inventario |
| Tarjeta Avance de meta | Reservado + vendido frente a 52 |
| Tarjeta Ventas | Monto total vendido y anticipos registrados |
| Embudo | Leads por etapa |
| Leads nuevos | Hoy y esta semana; sin primer contacto |
| Carga por ejecutivo | Oportunidades abiertas por ejecutivo (barra) |
| Ocupación por zona y tipo | Gráfico |
| Leads por rubro y por país | Gráficos |
| Alertas | Resumen con contador; clic abre la bandeja |
| Filtro de fechas | Rango; afecta a las tarjetas de períodos |
| Botón «Exportar resumen» | CSV |

### 3.2 Alertas y aprobaciones

Bandeja única con pestañas. Cada fila tiene fecha, tipo, resumen y acciones.

| Pestaña | Contenido | Acciones |
|---|---|---|
| Stands por expirar | Bloqueos que vencen en menos de 10 minutos | «Abrir lead», «Contactar ejecutivo» |
| Sin seguimiento | Leads nuevos sin primer contacto tras X horas, o sin actividad por más de 7 días (propuesta) | «Abrir», «Reasignar», «Enviar recordatorio» |
| Reservas inactivas | Stands reservados sin actividad por más de 7 días (propuesta) | «Abrir», «Liberar», «Posponer 3 días» |
| Documentos en revisión | Propuestas y contratos pendientes | «Revisar», «Aprobar», «Rechazar» |
| Duplicados | Cola de posibles duplicados | «Resolver» |
| Prospección | Sugerencias pendientes | «Revisar» |
| Descuentos | Solicitudes de descuento sobre el tope | «Aprobar», «Rechazar», «Contraoferta» |
| Sistema | Campaña pausada por fallos, proveedor de IA agotado, worker detenido, cuenta de envío con error | «Ver detalle» |

### 3.3 Empresas

**Lista**

| Elemento | Función |
|---|---|
| Búsqueda | Razón social, correo, WhatsApp |
| Filtros | Rubro, país, departamento, ciudad, origen, estado, ejecutivo, con/sin contacto, no contactar |
| Columnas | Razón social, rubro, ciudad, contacto principal, correo, WhatsApp, ejecutivo, estado, origen, última actividad |
| Botón «Nueva empresa» | Abre el formulario |
| Botón «Importar Excel» | Va a Importar |
| Botón «Exportar» | CSV de la selección filtrada |
| Acciones masivas | «Reasignar a…» (ejecutivo o equitativo), «Marcar No contactar» (confirma), «Cambiar estado» |
| Fila → «Ver» | Abre la ficha |

**Formulario de empresa**

| Campo | Oblig. | Descripción |
|---|---|---|
| Razón social | * | |
| NIT | — | |
| Rubro | * | Lista de rubros |
| País, Departamento, Ciudad | * | |
| Sitio web, Redes | — | |
| Estado | * | sugerida, prospecto, en gestión, cliente, descartada |
| Origen | Solo lectura | carga_ejecutivo, carga_admin, web, chat, whatsapp, campaña, prospección |
| Ejecutivo asignado | * | Selección o «Equitativo» |
| No contactar | — | Casilla; pide motivo |

**Ficha de empresa** (pestañas): Datos · Contactos (agregar, editar, marcar principal, marcar correo inválido) · Oportunidades · Actividades · Documentos · Envíos · Historial.

### 3.4 Importar

| Paso | Elemento | Función |
|---|---|---|
| 1 | Botón «Descargar plantilla Excel» | Archivo con las columnas: razón social, rubro, nombre del contacto, cargo, correo, WhatsApp, teléfono, ciudad (más país y departamento opcionales) |
| 1 | Zona de carga | `.xlsx` o `.csv`, máximo propuesta 5 MB |
| 2 | Mapeo de columnas | Asocia cada columna del archivo con un campo; recuerda el mapeo |
| 2 | Asignar a | «Equitativo entre ejecutivos activos», o un ejecutivo, o «Sin asignar» |
| 3 | Vista previa | Filas válidas, con error y posibles duplicados, con motivo por fila |
| 3 | Botón «Descargar errores» | Excel con filas rechazadas y causa |
| 3 | Botón «Confirmar importación» | Crea empresas y contactos; duplicados van a la cola; empresas sin correo ni WhatsApp ni teléfono se marcan «sin contacto» |
| 4 | Resumen | Nuevas, duplicadas, con error, sin contacto; botón «Ver empresas importadas» |

### 3.5 Duplicados

| Elemento | Función |
|---|---|
| Lista de pares | Puntaje, señales (correo igual, nombre similar, teléfono igual) |
| Comparación lado a lado | Datos de ambas empresas y de sus oportunidades y ejecutivos |
| «Vincular al registro existente» | Mantiene la empresa existente y descarta la nueva; opcional asignar el ejecutivo que la cargó |
| «Mantener como distintas» | Marca el par como no duplicado |
| «Fusionar» | Unifica contactos y oportunidades en el registro elegido (confirma) |
| «Dejar en revisión» | Mantiene el par en cola |

### 3.6 Prospección asistida

| Pestaña | Elementos |
|---|---|
| Extraer de texto o enlaces | Caja de texto o lista de URLs, rubro objetivo (opcional), botón «Extraer empresas» |
| Pendientes de validar | Tabla: empresa, rubro, ciudad, contactos hallados, **fuente (enlace) y fragmento**, estado «no verificada» |

Acciones por fila: «Editar», «Aprobar» (pasa a Prospecto y se asigna), «Rechazar». Acciones masivas: «Aprobar seleccionadas», «Rechazar seleccionadas». Los contactos sin respaldo literal en la fuente aparecen vacíos.

### 3.7 Oportunidades

Vista Kanban (columnas por etapa) y vista lista. Filtros: ejecutivo, etapa, origen, rubro, rango de fechas, sin actividad.

| Elemento | Función |
|---|---|
| Tarjeta/fila | Código, empresa, stand(s), paquete, ejecutivo, etapa, última actividad, días sin actividad |
| «Ver» | Ficha de la oportunidad (igual a la del ejecutivo, con todas las acciones del administrador) |
| «Reasignar» | Elige ejecutivo; pide motivo; registra en `assignment_history` |
| «Cambiar etapa» | Con confirmación; «Descartado» exige motivo |

### 3.8 Ejecutivos

**Lista:** nombre, correo, WhatsApp, estado, oportunidades abiertas, ventas, conversión, última conexión.

| Botón | Acción |
|---|---|
| «Crear ejecutivo» | Abre el formulario |
| «Editar» | Abre el formulario |
| «Bloquear» / «Desbloquear» | Impide el ingreso; sus oportunidades abiertas quedan marcadas para reasignación (confirma) |
| «Desactivar» | Baja lógica; deja de recibir asignaciones (confirma) |
| «Restablecer contraseña» | Genera contraseña temporal y la muestra una vez |
| «Reasignar cartera» | Transfiere oportunidades abiertas a otros ejecutivos (equitativo o elegido) |
| «Ver desempeño» | Embudo, actividad, ventas y progreso del ejecutivo |

**Formulario de ejecutivo**

| Campo | Oblig. | Descripción |
|---|---|---|
| Nombre completo | * | |
| Correo de acceso | * | Único |
| Contraseña temporal | * al crear | Obliga a cambiarla en el primer ingreso |
| Cargo | — | Se muestra en documentos y constancia |
| Número de WhatsApp | * | E.164; a este número se redirige al cliente |
| Correo público | — | Se usa en Reply-To y firma |
| Experiencia (breve) | — | |
| Recibe asignaciones | * | Sí/No |
| Meta de ventas | — | Opcional (P19) |
| Estado | * | activo, bloqueado, inactivo |

### 3.9 Asignación

| Elemento | Función |
|---|---|
| Modo vigente | «Equitativa por carga» (única activa en la v1) |
| Tabla de carga | Ejecutivo, oportunidades abiertas, nuevas sin contactar, sin contacto |
| Botón «Reasignar oportunidades» | Selección múltiple y destino |
| Botón «Redistribuir equitativamente» | Reparte las oportunidades marcadas para reasignación (confirma) |
| Historial | Últimas asignaciones y reasignaciones |

### 3.10 Plano e inventario

| Elemento | Función |
|---|---|
| Plano con estados | Mismo plano del sitio, con detalle interno (empresa y ejecutivo de cada reserva) |
| Tabla de stands | Código, zona, tipo, área, precio por m², estado, empresa, ejecutivo, expira en |
| Filtros | Zona, tipo, estado |
| «Crear stand» | Formulario: código*, zona*, tipo*, área* (9 por defecto), precio por m²*, referencia del plano, notas |
| «Editar» | Mismos campos; el precio nuevo no altera lo ya ofrecido (snapshot) |
| «Cambiar estado» | Elige estado destino permitido; motivo* (confirma) |
| «Inhabilitar» / «Habilitar» | Quita o devuelve el stand a la venta; no permitido con reserva activa |
| «Historial» | `stand_events` del stand |
| «Ajustar precio por m² masivo» | Aplica a una selección; muestra vista previa (confirma) |

### 3.11 Paquetes

| Campo | Oblig. | Descripción |
|---|---|---|
| Nombre | * | Oro, Platino, Diamante u otro |
| Precio | * | Precio total del paquete en la moneda de Configuración ($us por defecto); incluye un stand y reemplaza su precio |
| Beneficios | * | Lista ordenable de viñetas |
| Aplica a | * | Interior, exterior o ambos |
| Activo | * | |
| Orden | — | Posición en el sitio |

Botones: «Crear paquete», «Editar», «Activar/Desactivar», «Reordenar». Un paquete con ventas no se elimina; solo se desactiva.

### 3.12 Reservas y ventas

| Elemento | Función |
|---|---|
| Lista | Código, empresa, stand, paquete, estado, monto, anticipo, ejecutivo, fechas |
| Filtros | Estado, ejecutivo, zona, tipo, fechas |
| Ficha | Datos de la reserva, comprobante y contrato (ver/descargar), historial |
| «Confirmar venta» | Abre el formulario de venta (ver 4.6) |
| «Liberar stand» | Reservado → Disponible; pide motivo; lead a Descartado o etapa anterior (confirma) |
| «Cancelar venta» | Vendido → Disponible; solo administrador; motivo* (confirma) |
| «Exportar» | CSV |
| «Registrar venta directa» | Abre el formulario de venta directa (3.12.1) |

#### 3.12.1 Formulario de venta directa (solo administrador)

Sirve para registrar los stands que ya se vendieron fuera del flujo web. No pasa por el bloqueo de 30 minutos ni por la reserva.

| Campo | Oblig. | Descripción |
|---|---|---|
| Empresa | * | Buscar una existente o crear una nueva (razón social*, rubro*, país*, ciudad*, NIT opcional); si hay posible duplicado, se avisa antes de crear |
| Contacto | — | Nombre, cargo, correo, WhatsApp |
| Stand(s) | * | Solo stands disponibles y habilitados |
| Opción de compra | * | Por stand: «Solo stand» o un paquete |
| Ejecutivo que cerró la venta | * | Todo lead tiene un ejecutivo |
| Monto total | * | Calculado con la regla de precio (02 §4.8); editable solo con motivo |
| Anticipo pagado | — | Opcional (P13) |
| Moneda | * | Por defecto la de Configuración |
| Fecha de la venta | — | Por defecto hoy |
| Comprobante de pago | — | PDF o imagen, máximo propuesta 10 MB |
| Contrato firmado | — | PDF |
| Notas | — | |

Botón «Registrar venta» (confirma): stand Disponible → Vendido, lead creado en etapa Vendido (origen `carga_admin`), reserva en estado vendido y auditoría. Si algún stand ya no está disponible, no se registra nada y se indica cuál.

### 3.13 Plantillas

**Lista:** nombre, tipo, canal, versión, predeterminada, estado.

| Botón | Acción |
|---|---|
| «Nueva plantilla» | Elige tipo (constancia, invitación, propuesta, contrato, nutrición) y layout (`membrete` para los PDF; ver `08` §6) |
| «Editar contenido» | Abre el editor |
| «Vista previa» | Genera PDF o correo con datos de ejemplo |
| «Publicar versión» | Crea una versión nueva activa |
| «Restaurar versión» | Vuelve a una versión anterior |
| «Marcar como predeterminada» | Es la que se usa por defecto para ese tipo |
| «Duplicar» | Copia la plantilla |
| «Archivar» | Deja de estar disponible |

**Editor de contenido:** nombre*, asunto (solo correo), cuerpo* con bloques editables; menú «Insertar variable» (lista blanca); validador que marca variables desconocidas; contador de caracteres; vista previa lateral.

**Tema y marca (solo administrador):** logo (subir), color dorado y color oscuro de ondas (por defecto `#F5B301` y `#3A3A3A`), textos del encabezado (`marca.nombre`, `marca.subtitulo`) y del pie (`marca.firma_pie`), botón «Vista previa», botón «Publicar tema». Las tipografías son las del diseño (Montserrat y Fira Sans) y no se cambian. El HTML y CSS de los layouts viven en el repositorio (R8, `08`). Los ejecutivos no ven esta pantalla.

### 3.14 Documentos

| Elemento | Función |
|---|---|
| Bandeja | Código, tipo, empresa, creado por (agente/usuario), estado, fecha |
| Filtros | Estado, tipo, ejecutivo |
| «Abrir» | Vista previa del PDF y datos usados |
| «Aprobar» | En revisión → Aprobado (habilita el envío) |
| «Rechazar» | Pide comentario; vuelve a borrador |
| «Descargar» | PDF; los contratos no aprobados llevan marca de agua BORRADOR |
| «Enviar» | Envía por correo desde la cuenta de la empresa; solo documentos aprobados |
| «Anular» | Marca anulado; no se puede enviar |

### 3.15 Campañas y difusión

| Pestaña | Contenido |
|---|---|
| Campañas | Lista con estado, destinatarios, enviados, fallidos, pendientes |
| Cola de envíos | Mensajes en cola con fecha programada; botón «Cancelar envío» |
| Lista de exclusión | Correos, dominios y teléfonos; «Agregar», «Quitar» (confirma) |
| Cuentas de envío | Estado y tope diario de cada cuenta |

**Formulario de campaña**

| Campo | Oblig. | Descripción |
|---|---|---|
| Nombre | * | |
| Segmento | * | Rubro(s), país, departamento, estado (prospecto), ejecutivo, con correo |
| Plantilla de invitación | * | Versión activa |
| Cuenta de envío | * | |
| Fecha de inicio | * | |
| Ventana horaria y días | * | Propuesta 08:30–18:00, lunes a sábado, hora de La Paz |
| Tamaño de lote | * | Propuesta 8–12 |
| Intervalo entre lotes | * | Propuesta 20–40 minutos con variación aleatoria |
| Tope diario | * | Respeta la rampa de calentamiento |
| Seguimiento único (N2) | — | Activar o no, con días de espera (propuesta 5–7) |

| Botón | Acción |
|---|---|
| «Previsualizar destinatarios» | Lista con exclusiones aplicadas y motivos de omisión |
| «Enviar prueba» | Envía un ejemplo al correo del administrador |
| «Programar» | Crea los mensajes en cola con su horario |
| «Pausar» / «Reanudar» | Detiene o continúa el envío |
| «Cancelar» | Cancela los mensajes pendientes (confirma) |

### 3.16 Agentes de IA

Una tarjeta por módulo (Atención, Prospección, Contenido, Difusión).

| Elemento | Función |
|---|---|
| Interruptor «Habilitado» | Enciende o apaga el módulo |
| Selector «Modo» | Automático · Con aprobación · Apagado. Prospección no permite «Automático»; contratos siempre exigen aprobación |
| Editor de prompt | Texto del sistema; «Guardar» crea una versión; «Restaurar» vuelve a una anterior |
| Reglas | Campos por agente: tono, longitud máxima, temas permitidos, temas prohibidos, datos que nunca revela, límite diario de ejecuciones |
| Perfil de modelo | Qué lista de proveedores usa |
| Botón «Probar» | Caja de prueba (entrada de ejemplo, resultado, proveedor usado, tokens, tiempo) sin efectos reales |
| Pestaña «Ejecuciones» | Fecha, disparador, estado, proveedor, tokens, latencia; clic muestra entrada y salida |
| Pestaña «Versiones» | Historial de prompts y reglas con autor |

**Proveedores de IA**

| Elemento | Función |
|---|---|
| Lista ordenable | Gemini, Groq, OpenRouter; arrastrar cambia la prioridad |
| Interruptor por proveedor | Habilita o deshabilita |
| Estado | Activo, pausado hasta una hora, sin clave, agotado |
| Uso del día | Solicitudes y tokens |
| «Probar conexión» | Envía una consulta mínima |

### 3.17 Metas y resumen semanal

| Elemento | Función |
|---|---|
| Metas del evento | Ocupación objetivo y metas por rubro; guardar |
| Rubros objetivo | Prioridad y activo por rubro |
| Resumen semanal | Métricas calculadas por SQL: ocupación por zona y tipo, embudo, leads por rubro y país, desempeño por ejecutivo y comparación con la semana anterior; sin texto redactado por IA (R1) |
| «Generar ahora» | Calcula el resumen de la semana en curso |
| Historial | Resúmenes anteriores |

### 3.18 Chat y preguntas frecuentes

| Pestaña | Elementos |
|---|---|
| Preguntas frecuentes | Tabla: pregunta, respuesta, palabras clave, idioma, activa. Botones «Nueva», «Editar», «Activar/Desactivar», «Probar» (muestra qué respuesta daría el chat) |
| Información aprobada para el chat | Bloques de texto del evento, precios y reglas que el agente puede usar |
| Conversaciones | Lista con fecha, intención, derivada o no; abrir muestra la transcripción; «Convertir en lead» |
| Límites | Mensajes por IP, mensajes por conversación, mensaje cuando no hay IA disponible |

### 3.19 Comunicados

| Campo | Oblig. | Descripción |
|---|---|---|
| Título | * | |
| Mensaje | * | Texto enriquecido básico |
| Audiencia | * | Todos los ejecutivos o uno específico |
| Prioridad | * | Normal o alta (alta se muestra como banner) |
| Vigencia | — | Desde y hasta |

Botones: «Publicar», «Guardar borrador», «Archivar». Se muestra cuántos ejecutivos lo leyeron.

### 3.20 Reportes

| Reporte | Contenido |
|---|---|
| Ocupación | Por estado, zona y tipo; evolución |
| Ventas | Monto, anticipos, por paquete, por ejecutivo, por rubro |
| Embudo | Conversión entre etapas |
| Desempeño por ejecutivo | Oportunidades, actividades, tiempos de primer contacto, ventas, progreso frente a meta |
| Campañas | Enviados, fallidos, omitidos, respuestas registradas |
| Origen de leads | Web, chat, WhatsApp, carga, campaña, prospección |
| Rubros y países | Cobertura y conversión |
| Actividad | Actividades registradas por ejecutivo y día |

Elementos: filtros de fecha, ejecutivo, rubro, país; «Exportar CSV» (R9). Un ejecutivo solo accede a sus propios reportes.

### 3.21 Configuración

| Sección | Campos y botones |
|---|---|
| Datos de la empresa | Razón social*, NIT*, correo de envío*, contacto*, dirección*, teléfono, sitio web, logo y datos legales adicionales (lista editable de campo y valor, por ejemplo representante legal); se usan en correos, constancias y contratos |
| Cuentas de envío | «Conectar cuenta» (Gmail OAuth o SMTP), tope diario, fecha de inicio de calentamiento, «Enviar correo de prueba», estado |
| Reglas de reserva | Duración del bloqueo en minutos (30), máximo de stands por solicitud (3), días de alerta por reserva inactiva (7), horas de alerta por lead nuevo sin contacto (4) |
| Precios y beneficios | Moneda (por defecto $us); precio base por m²; beneficios estándar del stand (lista editable) |
| Descuentos | Descuento máximo del ejecutivo sin aprobación (0%) |
| Horario | Zona horaria, días y horas laborales |
| Evento | Nombre, fecha, lugar, metas generales |
| Rubros | Crear, editar, ordenar, activar |
| Textos legales | Leyenda de la constancia, frase de baja de las invitaciones, aviso de datos |
| Notificaciones | Canales activos (panel y correo) |
| Administradores | Crear, bloquear y desactivar otros administradores y usuarios de Presidencia |
| Respaldos | Último respaldo y estado (solo lectura) |

### 3.22 Auditoría

Tabla con fecha, usuario, acción, entidad y detalle; filtros por usuario, acción, entidad y fechas; botón «Exportar». Solo lectura.

---

## 4. Panel del Ejecutivo de ventas

Menú lateral: Inicio · Mis oportunidades · Seguimiento manual · Mi cartera · Plano · Reservas y ventas · Documentos · Plantillas · Notificaciones · Comunicados · Mis reportes · Mi perfil. Optimizado para móvil.

### 4.1 Inicio

| Elemento | Función |
|---|---|
| Tarjetas | Oportunidades activas, nuevas sin contactar, propuestas enviadas, reservas, ventas, monto vendido |
| Progreso | % frente a la meta si el administrador la definió |
| «Hoy» | Próximas acciones programadas y vencidas |
| Alertas | Leads nuevos sin primer contacto, reservas sin actividad, bloqueos por expirar |
| Comunicados | Los vigentes dirigidos al ejecutivo |
| Accesos rápidos | «Nueva empresa», «Importar cartera», «Ver plano» |

### 4.2 Mis oportunidades

Pestañas: Nuevas · En seguimiento · Con propuesta · Reservadas · Vendidas · Descartadas.

| Elemento | Función |
|---|---|
| Fila | Código, empresa, contacto, stand(s), paquete, etapa, días sin actividad, próxima acción |
| «Abrir» | Ficha |
| «Contacté por WhatsApp» | Registra primer contacto y actividad en un clic |
| «WhatsApp» | Abre `wa.me` al contacto con texto sugerido |
| «Llamar» | Abre el marcador del teléfono |
| «Correo» | Abre «Nuevo correo» (ver 4.7) |
| «Registrar actividad» | Abre el diálogo rápido |

### 4.3 Seguimiento manual

Empresas asignadas sin correo, WhatsApp ni teléfono. Muestran el mensaje «Seguimiento manual: busca un medio de contacto». Acciones: «Completar datos» (agrega contacto; al guardar pasa a la lista normal), «Registrar actividad», «Descartar» (motivo).

### 4.4 Ficha de la oportunidad

| Bloque | Contenido y acciones |
|---|---|
| Encabezado | Código, empresa, etapa actual, ejecutivo, origen, mensaje del cliente |
| Datos de la empresa y contacto | Editables dentro de lo permitido; «Marcar No contactar» (pide motivo) |
| Stands y paquete | Stand(s), paquete (si lo hay), precio aplicado (el del paquete o, sin paquete, el del stand), descuento, total |
| «Ajustar descuento» | Campos: porcentaje o monto, motivo*. Dentro del tope se aplica; sobre el tope crea una solicitud al administrador |
| Línea de tiempo | Actividades, cambios de etapa, documentos, envíos, avisos del sistema |
| «Registrar actividad» | Tipo*, resumen*, fecha y hora, próxima acción (fecha) |
| «Cambiar etapa» | Selector; «Descartado» exige motivo |
| «Generar documento» | Tipo*, plantilla*, texto adicional; crea borrador (4.7) |
| «Reservar stand» | Cambia el stand a Reservado y detiene el conteo (confirma) |
| «Registrar venta» | Abre el formulario de venta (4.6) |
| «Liberar stand» | Reservado o bloqueado → Disponible; pide motivo y destino del lead (confirma) |
| «Descartar oportunidad» | Pide motivo; libera stands bloqueados o reservados asociados |

### 4.5 Mi cartera

| Elemento | Función |
|---|---|
| Tabla | Solo empresas propias: razón social, rubro, ciudad, contacto, estado, última actividad |
| «Agregar empresa» | Mismo formulario que el administrador, sin campos administrativos |
| «Importar Excel» | Mismo asistente de 3.4; las empresas quedan en la cartera propia |
| «Enviar invitación» (selección) | Pone en cola invitaciones de texto plano para las empresas con correo, sujetas a lote, tope diario y exclusión |
| «Marcar No contactar» | Pide motivo |
| «Exportar» | CSV de su cartera |

Duplicados: si al agregar o importar una empresa ya existe, se muestra «Posible duplicado enviado a revisión del administrador» y no se crea un registro nuevo.

### 4.6 Plano y reservas

**Plano.** Muestra el estado de todos los stands; los ejecutivos ven los datos de clientes solo en sus propios stands. Botón «Reservar para un cliente»: elegir stand disponible y oportunidad propia.

**Formulario «Registrar venta»**

| Campo | Oblig. | Descripción |
|---|---|---|
| Stand(s) | * | De la oportunidad |
| Paquete | — | Por stand; si no hay paquete rige el precio del stand |
| Monto total | * | Calculado (precio aplicado − descuento); editable solo con motivo |
| Anticipo pagado | — | Opcional (P13) |
| Moneda | * | |
| Comprobante de pago | * si hay anticipo | PDF o imagen, máximo propuesta 10 MB |
| Contrato firmado | — | PDF; también puede subirse después |
| Notas | — | |

Botón «Confirmar venta»: Reservado → Vendido, marca el stand en rojo, actualiza la etapa a Vendido y registra la actividad. La venta queda sujeta a validación del administrador si EMC lo exige.

**Lista de reservas y ventas:** estado, stand, empresa, monto, fechas; acciones «Abrir», «Liberar», «Registrar venta».

### 4.7 Documentos

| Elemento | Función |
|---|---|
| Lista | Código, tipo, empresa, estado, fecha |
| «Generar» | Tipo (constancia, propuesta, contrato borrador), plantilla, oportunidad, texto adicional |
| Editor de texto | Edita solo los bloques de texto permitidos; el diseño queda bloqueado |
| «Vista previa» | PDF con datos reales |
| «Enviar a revisión» | Para propuesta y contrato; el administrador aprueba |
| «Descargar PDF» | Descarga directa (los contratos no aprobados llevan marca de agua) |
| «Enviar por correo» | Desde la cuenta de la empresa; solo documentos aprobados o que no requieren aprobación; muestra el destinatario y el asunto para confirmar |
| «Copiar enlace para WhatsApp» | Enlace firmado con vencimiento (propuesta 7 días) y texto sugerido para `wa.me` |

Los contratos nunca se envían sin aprobación humana, aunque el ejecutivo lo solicite.

### 4.8 Plantillas (solo lectura)

Lista de las plantillas del administrador con «Vista previa». Los ejecutivos no crean ni editan plantillas: agregan texto adicional al generar cada documento (R7).

### 4.9 Notificaciones y comunicados

| Elemento | Función |
|---|---|
| Notificaciones | Nuevo lead asignado, stand bloqueado, bloqueo expirado, documento aprobado o rechazado, descuento aprobado o rechazado, reasignación, alerta de seguimiento |
| «Marcar como leída» / «Marcar todas» | |
| Comunicados | Lista de comunicados vigentes y anteriores; «Marcar como leído» |

### 4.10 Mis reportes

Ocupación general (solo lectura), mis oportunidades por etapa, mi actividad, mis ventas y mi progreso. Filtros de fecha; «Exportar CSV».

### 4.11 Mi perfil

| Campo | Editable | Descripción |
|---|---|---|
| Nombre completo | Sí | |
| Foto | Sí | |
| Cargo | Sí | Aparece en documentos |
| Experiencia | Sí | |
| Número de WhatsApp | Sí | Requiere confirmación del administrador si cambia (propuesta) |
| Correo público | Sí | |
| Recibe asignaciones | No | Solo el administrador |
| Estado | No | |

Botón «Guardar» y «Cambiar contraseña».

---

## 5. Panel de Presidencia (solo lectura)

Menú: Inicio · Ocupación · Ventas · Embudo · Ejecutivos · Reportes · Comunicados. Ningún botón crea, edita, elimina ni cambia estados.

| Pantalla | Contenido |
|---|---|
| Inicio | Ocupación, avance de meta, ventas, embudo resumido, leads nuevos, ranking de ejecutivos |
| Ocupación | Plano de solo lectura y tabla por zona y tipo |
| Ventas | Monto vendido, anticipos, por paquete, por rubro, proyección lineal simple al evento |
| Embudo | Conversión por etapa |
| Ejecutivos | Oportunidades, actividad, ventas y progreso por ejecutivo |
| Reportes | Mismos reportes del administrador con «Exportar CSV» |
| Comunicados | Lectura |

---

## 6. Anexo: plantillas de ejemplo

Son estructuras con las variables permitidas, no textos definitivos. Los datos desconocidos (condiciones de pago, cláusulas, datos legales) quedan como marcadores por definir con EMC y su asesor legal.

### 6.1 Variables permitidas (lista blanca)

Diseño visual y contexto de los layouts: `08-diseno-de-plantillas.md`.

| Grupo | Variables |
|---|---|
| Empresa | `empresa.razon_social`, `empresa.nit`, `empresa.rubro`, `empresa.ciudad`, `empresa.pais` |
| Contacto | `contacto.nombre`, `contacto.cargo`, `contacto.correo`, `contacto.whatsapp` |
| Stand | `stand.codigo`, `stand.zona`, `stand.tipo`, `stand.area_m2`, `stand.precio_base`, `stand.precio_m2`, `stand.beneficios_estandar` |
| Paquete | `paquete.nombre`, `paquete.precio`, `paquete.beneficios` |
| Económico | `total.precio_stand`, `total.precio_paquete`, `total.precio_aplicado`, `total.descuento`, `total.final`, `moneda` |
| Ejecutivo | `ejecutivo.nombre`, `ejecutivo.cargo`, `ejecutivo.whatsapp`, `ejecutivo.correo` |
| Evento | `evento.nombre`, `evento.fecha`, `evento.fecha_larga`, `evento.anio`, `evento.lugar` |
| Documento | `documento.codigo`, `documento.fecha_emision`, `documento.fecha_emision_larga`, `documento.validez_hasta` |
| Bloqueo | `bloqueo.minutos` |
| Remitente | `remitente.razon_social`, `remitente.nit`, `remitente.datos_legales`, `remitente.correo`, `remitente.direccion`, `remitente.contacto`, `remitente.area`, `remitente.ciudad`, `remitente.whatsapp`, `remitente.telefono_fijo` |
| Sitio | `sitio.url` |
| Condiciones | `condiciones.vigencia`, `condiciones.pago` |

### 6.2 Invitación (texto plano)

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

### 6.3 Constancia de solicitud de reserva (PDF, automática)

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

### 6.4 Propuesta comercial (PDF, con revisión)

```
Portada: logo · Propuesta de participación · {{ empresa.razon_social }} · {{ documento.fecha_emision }}
1. El evento: {{ evento.nombre }}, {{ evento.lugar }}, {{ evento.fecha }}
2. Stand propuesto: {{ stand.codigo }} · zona {{ stand.zona }} · {{ stand.tipo }} · {{ stand.area_m2 }} m²
3. Paquete {{ paquete.nombre }} (o stand con beneficios estándar): [lista de beneficios: paquete.beneficios o stand.beneficios_estandar]
4. Inversión: [tabla: concepto (paquete o stand) | precio aplicado | descuento | total final] en {{ moneda }}
5. Condiciones comerciales: [bloque editable por el ejecutivo]
   Vigencia de la propuesta: {{ condiciones.vigencia }}
   Forma de pago: {{ condiciones.pago }}   (por definir con EMC)
6. Próximos pasos y contacto: {{ ejecutivo.nombre }} · {{ ejecutivo.whatsapp }} · {{ ejecutivo.correo }}
```

### 6.5 Contrato (borrador, siempre con aprobación humana)

```
MARCA DE AGUA: BORRADOR hasta aprobación
CONTRATO DE PARTICIPACIÓN COMO EXPOSITOR · {{ documento.codigo }}
Partes: {{ remitente.razon_social }} (NIT {{ remitente.nit }}; {{ remitente.datos_legales }}) y {{ empresa.razon_social }} (NIT {{ empresa.nit }}, representante: por definir)
Objeto: stand {{ stand.codigo }}, paquete {{ paquete.nombre }}, evento {{ evento.nombre }}
Precio y forma de pago: {{ total.final }} {{ moneda }}; {{ condiciones.pago }}
Vigencia, obligaciones de cada parte, cancelación y devoluciones, jurisdicción: [texto jurídico a cargo del asesor legal de EMC]
Firmas: [espacios para ambas partes]
```

### 6.6 Nutrición (texto plano)

```
N1. Bloqueo expirado
Asunto: Su stand fue liberado, ¿desea retomarlo?
Estimado/a {{ contacto.nombre }}: el bloqueo temporal del stand {{ stand.codigo }} venció y el espacio volvió a estar disponible. Si todavía le interesa, puede volver a seleccionarlo en {{ sitio.url }} o escribir a {{ ejecutivo.nombre }} ({{ ejecutivo.whatsapp }}).

N2. Seguimiento de invitación sin respuesta (una sola vez, a los 5 a 7 días)
Asunto: Seguimos a su disposición para la {{ evento.nombre }}
Estimado/a {{ contacto.nombre }}: le escribimos nuevamente por la invitación a exponer. Si desea ver el plano y los paquetes, están en {{ sitio.url }}. {{ ejecutivo.nombre }} ({{ ejecutivo.whatsapp }}) puede atenderle.
```

### 6.7 Correo de confirmación al cliente (texto plano, tras el formulario)

```
Asunto: Recibimos su solicitud {{ documento.codigo }} — {{ evento.nombre }}
Estimado/a {{ contacto.nombre }}: registramos su solicitud para el/los stand(s) indicados en la constancia adjunta.
El bloqueo es válido por {{ bloqueo.minutos }} minutos. Su ejecutivo asignado es {{ ejecutivo.nombre }} ({{ ejecutivo.whatsapp }}, {{ ejecutivo.correo }}) y se comunicará con usted.
Esta solicitud está sujeta a validación y no constituye una venta confirmada.
{{ remitente.razon_social }}
```

Nota: este es el único correo transaccional con PDF adjunto que se envía de forma inmediata, porque responde a una solicitud directa del cliente; las invitaciones nunca llevan adjuntos.
