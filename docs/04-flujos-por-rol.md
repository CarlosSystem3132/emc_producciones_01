# Flujos por Rol
## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 29 de noviembre de 2026 · Complementa a `03-especificacion-de-paneles.md`

Notación: **[Usuario]** acción de una persona · **[Sistema]** acción automática de la API o el worker · **[IA]** paso con agente de IA · **Estado →** cambio de estado resultante.

---

## 1. Cliente potencial (sin cuenta)

### 1.1 Flujo A — Reservar un stand desde el plano

1. [Usuario] Entra al sitio y explora el plano; puede consultar el chat en cualquier momento.
2. [Usuario] Filtra por zona o tipo y selecciona un stand **Disponible**; ve dimensiones, precio y paquetes.
3. [Usuario] Elige para cada stand «Solo stand» o un paquete (Oro, Platino o Diamante); el paquete incluye el stand y no se suma a su precio (máximo de stands configurable, propuesta 3).
4. [Usuario] Presiona «Reservar este stand» y completa el formulario obligatorio.
5. [Sistema] Valida Turnstile, esquema y límite de tasa.
6. [Sistema] En una sola transacción: busca o crea la empresa (duplicados a la cola, sin fusionar), crea el contacto y el lead (origen web), asigna ejecutivo equitativamente y bloquea los stands. Si alguno ya no está disponible, revierte todo y responde 409.
   Estado stand → **Bloqueado temporal** (30 min). Estado lead → **Nuevo**.
7. [Sistema] Muestra la pantalla de confirmación: código, cuenta regresiva, ejecutivo asignado.
8. [Usuario] Presiona «Descargar constancia (PDF)» (documento de solicitud, no venta).
9. [Sistema] Envía un correo desde la cuenta de la empresa con los datos del stand, paquete y ejecutivo; notifica al ejecutivo por panel y correo.
10. [Usuario] Puede presionar «Escribir a mi ejecutivo por WhatsApp».
11. [Ejecutivo] Contacta, valida y cambia el stand a **Reservado** (el conteo se detiene), o el bloqueo expira (ver 1.4).

**Caminos alternos**

| Situación | Resultado |
|---|---|
| Otro cliente tomó el stand antes | Aviso «Ya no está disponible»; vuelve al plano con el stand actualizado |
| El cliente cierra la página | El bloqueo sigue corriendo; la constancia puede descargarse con el código |
| Correo o WhatsApp mal escritos | La validación lo detecta; si el correo rebota, el ejecutivo lo marca inválido |

### 1.2 Flujo B — Botón de WhatsApp

1. [Usuario] Presiona el botón flotante de WhatsApp.
2. [Usuario] Completa el formulario corto, incluido el mensaje de consulta.
3. [Sistema] Valida; detecta duplicados; si la empresa ya pertenece a un ejecutivo, deriva a él y avisa al administrador; si no, asigna por equidad. Crea el lead (origen whatsapp). Estado lead → **Nuevo**.
4. [Sistema] Notifica al ejecutivo por panel y correo con el mensaje del cliente.
5. [Sistema] Devuelve el enlace `wa.me` del ejecutivo con texto prellenado y código de referencia.
6. [Usuario] El navegador abre WhatsApp en el número del ejecutivo; si se bloquea, usa «Abrir WhatsApp».
7. [Ejecutivo] Continúa la conversación por WhatsApp y presiona «Contacté por WhatsApp» en su panel.

### 1.3 Flujo C — Consulta por chat

1. [Usuario] Abre el chat y pregunta.
2. [Sistema] Busca en las preguntas frecuentes del administrador; si coincide, responde sin IA.
3. [IA] Si no coincide, el agente de Atención responde con la información aprobada y las herramientas (precios, paquetes, disponibilidad).
4. [Sistema] Si todos los proveedores de IA fallan, muestra una respuesta fija y ofrece «Dejar mis datos».
5. [Usuario] Si hay interés, el agente abre el formulario con datos precargados que el cliente confirma.
6. [Sistema] El envío del formulario sigue el Flujo A o B; el chat queda vinculado al lead.
7. [Sistema] Si el cliente pide hablar con una persona, se registra la solicitud y se redirige al WhatsApp del ejecutivo asignado.

### 1.4 Flujo D — Bloqueo expirado

1. [Sistema] El stand `bloqueado_temporal` supera `hold_expires_at`; deja de mostrarse como bloqueado de inmediato.
2. [Sistema] El barrido (cada minuto) lo persiste como **Disponible** y escribe el evento.
3. [Sistema] Envía el correo de nutrición N1 y avisa al ejecutivo «Bloqueo expirado».
4. [Ejecutivo] Decide si recontacta; el lead sigue abierto con su etapa.

---

## 2. Ejecutivo de ventas

### 2.1 Día típico

1. [Ejecutivo] Ingresa; en Inicio ve alertas, comunicados, nuevas oportunidades y acciones de hoy.
2. [Ejecutivo] Atiende primero las **Nuevas sin contactar** (meta: primer contacto en 4 horas laborales).
3. [Ejecutivo] Contacta por WhatsApp, llamada o correo y registra la actividad (un clic para WhatsApp).
4. [Ejecutivo] Revisa «Seguimiento manual» y completa datos de contacto de empresas que los lacen.
5. [Ejecutivo] Consulta el plano antes de ofrecer un stand.
6. [Ejecutivo] Programa la próxima acción en cada oportunidad.
7. [Ejecutivo] Revisa notificaciones y comunicados.

### 2.2 Perfil y cartera

1. [Ejecutivo] Completa su perfil (cargo, experiencia, foto, WhatsApp, correo público).
2. [Ejecutivo] Agrega empresas una a una o importa su Excel (descarga la plantilla, sube, mapea, revisa la vista previa, confirma).
3. [Sistema] Normaliza, detecta duplicados y manda los dudosos al administrador. Las empresas sin ningún dato de contacto quedan en «Seguimiento manual».
4. [Ejecutivo] Selecciona empresas con correo y presiona «Enviar invitación».
5. [Sistema] Pone las invitaciones de texto plano en la cola de Difusión (lotes, horario, tope, exclusión). Estado empresa → **Prospecto**; tras el envío, lead → **Contactado**.

### 2.3 De la oportunidad a la venta

1. [Ejecutivo] Abre la ficha de la oportunidad y revisa lo que pidió el cliente.
2. [Ejecutivo] Contacta y registra la actividad. Etapa → **Contactado** (primer contacto).
3. [Ejecutivo] Si hay interés, cambia la etapa a **Interesado**.
4. [Ejecutivo] Ajusta precio o descuento si corresponde: dentro del tope se aplica; sobre el tope crea una solicitud para el administrador.
5. [Ejecutivo] Presiona «Generar documento» (propuesta). Elige plantilla, agrega texto adicional.
6. [Sistema/Contenido] Genera el PDF con los datos de la empresa, el stand, el paquete y los datos del ejecutivo. Estado documento → **Borrador**.
7. [Ejecutivo] Edita el texto permitido, revisa la vista previa y presiona «Enviar a revisión» (si EMC lo exige para propuestas) o «Enviar».
8. [Administrador] Aprueba si corresponde. Estado documento → **Aprobado**.
9. [Ejecutivo] Envía por correo (desde la cuenta de la empresa) o copia el enlace firmado para WhatsApp. Etapa → **Propuesta enviada**.
10. [Ejecutivo] Hace seguimiento y registra cada actividad. Etapa → **Negociación**.
11. [Ejecutivo] Si el cliente confirma, presiona «Reservar stand». Estado stand → **Reservado**; el conteo de 30 minutos se detiene. Etapa → **Reservado**.
12. [Ejecutivo] Prepara el contrato (borrador), lo envía a revisión; el administrador lo revisa y lo aprueba.
13. [Ejecutivo] Cuando el cliente paga, presiona «Registrar venta»: stand(s), paquete, monto, anticipo (opcional), comprobante y contrato.
14. [Sistema] Estado stand → **Vendido** (rojo); etapa → **Vendido**; actualiza reportes y el avance de meta.

### 2.4 Reserva directa para un cliente en negociación

1. [Ejecutivo] En el plano selecciona un stand **Disponible** y presiona «Reservar para un cliente».
2. [Ejecutivo] Elige una oportunidad propia.
3. [Sistema] Estado stand → **Reservado** (sin bloqueo previo); registra evento y actividad.

### 2.5 Si la negociación no se concreta

1. [Ejecutivo] Presiona «Liberar stand» e indica el motivo.
2. [Sistema] Estado stand → **Disponible**.
3. [Ejecutivo] Elige el destino del lead: **Descartado** (con motivo) o vuelve a una etapa anterior.
4. [Sistema] Registra el evento; si hubo reserva, `reservations.status → cancelado`.

### 2.6 Cliente que no quiere más contacto

1. [Ejecutivo] Presiona «Marcar No contactar» e indica el motivo.
2. [Sistema] Marca la empresa, agrega el correo y teléfono a la lista de exclusión y cancela envíos pendientes.

### 2.7 Alertas que recibe

| Alerta | Cuándo |
|---|---|
| Nuevo lead asignado | Al instante |
| Lead nuevo sin primer contacto | Pasadas X horas laborales (propuesta 4) |
| Stand bloqueado por expirar | A los 20 minutos del bloqueo |
| Bloqueo expirado | Al liberarse |
| Oportunidad sin actividad | Más de 7 días (propuesta) |
| Reserva inactiva | Más de 7 días (propuesta) |
| Documento aprobado o rechazado | Al decidirse |
| Descuento aprobado o rechazado | Al decidirse |
| Reasignación | Cuando el administrador mueve una oportunidad |
| Comunicado | Al publicarse |

---

## 3. Administrador

### 3.1 Puesta en marcha (una sola vez)

1. Registra los datos de la empresa (razón social, NIT y datos legales) y el correo de envío; conecta la cuenta (Gmail o SMTP) y envía un correo de prueba.
2. Verifica SPF, DKIM y DMARC del dominio.
3. Configura evento (fecha, lugar), moneda ($us por defecto), precio base por m², beneficios estándar del stand, duración del bloqueo, tope de stands por solicitud, horario laboral y textos legales.
4. Carga o revisa zonas, los 52 stands y los paquetes (Oro, Platino, Diamante); registra los stands ya vendidos con «Registrar venta directa» (ver 3.8).
5. Crea los rubros y su prioridad.
6. Crea los 4 ejecutivos con su WhatsApp y los usuarios de Presidencia.
7. Ajusta el tema (logo y colores) y las plantillas por defecto y las marca como predeterminadas.
8. Carga las preguntas frecuentes y la información aprobada para el chat.
9. Configura cada agente: modo, prompt y reglas.
10. Importa la base de 5 empresas, resuelve duplicados y las asigna equitativamente.

### 3.2 Semana típica

1. [Lunes] Revisa el resumen semanal de métricas (ocupación, embudo, carga por ejecutivo).
2. Crea y programa campañas (revisa destinatarios, envía prueba, programa).
3. Pega listas o enlaces para extraer empresas y valida las sugerencias del asistente de prospección.
4. Resuelve duplicados.
5. Revisa Alertas y aprobaciones a diario: documentos en revisión, descuentos, oportunidades sin seguimiento, reservas inactivas.
6. Revisa la carga por ejecutivo y reasigna si hace falta.
7. Publica comunicados.
8. Revisa el dashboard y los reportes; los comparte con Presidencia si hace falta.
9. Revisa el estado de los proveedores de IA y de las cuentas de envío.

### 3.3 Aprobar un documento

1. [Ejecutivo] Envía un documento a revisión. Estado → **En revisión**.
2. [Administrador] Abre la vista previa, revisa texto, precios y datos.
3. [Administrador] «Aprobar» → **Aprobado** (habilita el envío), o «Rechazar» con comentario → **Borrador** y se avisa al ejecutivo.
4. Los contratos siempre pasan por este paso.

### 3.4 Gestionar un ejecutivo

| Acción | Efecto |
|---|---|
| Crear | Usuario con contraseña temporal; entra al reparto equitativo |
| Bloquear | No puede ingresar; sus oportunidades abiertas se marcan para reasignación; el administrador recibe alerta |
| Desactivar | Deja de recibir asignaciones y de ingresar |
| Reasignar cartera | Mueve oportunidades abiertas a otros ejecutivos (equitativo o elegido) |
| Restablecer contraseña | Genera una temporal |

### 3.5 Resolver un duplicado

1. Abre el par; compara datos, oportunidades y ejecutivos.
2. Elige «Vincular al existente», «Mantener como distintas», «Fusionar» o «Dejar en revisión».
3. [Sistema] Aplica la decisión, registra auditoría y notifica al ejecutivo afectado.

### 3.6 Cancelar una venta

1. Abre la reserva vendida; presiona «Cancelar venta»; indica el motivo.
2. [Sistema] Estado stand → **Disponible**; reserva → **cancelado**; lead → etapa que el administrador elija; auditoría.

### 3.7 Ajustar a un agente de IA

1. Abre Agentes de IA; elige el módulo.
2. Edita el prompt y las reglas; prueba con la caja de prueba.
3. Guarda; se crea una versión nueva. Si algo sale mal, restaura la versión anterior.
4. Elige el modo (Automático, Con aprobación, Apagado) dentro de lo permitido.
5. Revisa «Ejecuciones» para detectar respuestas defectuosas.

### 3.8 Registrar una venta directa

Para stands que ya se vendieron fuera del flujo web.

1. Abre Reservas y ventas y presiona «Registrar venta directa».
2. Elige o crea la empresa (si hay un posible duplicado, el sistema lo avisa) y, si lo tiene, el contacto.
3. Elige el o los stands disponibles, la opción de compra de cada uno (solo stand o paquete) y el ejecutivo que cerró la venta.
4. Revisa el monto calculado (precio aplicado, sin sumar paquete y stand); si lo cambia, indica el motivo. Agrega anticipo, comprobante y contrato si los tiene.
5. Presiona «Confirmar venta». [Sistema] Estado stand → **Vendido**; lead → **Vendido**; reserva `vendido`; auditoría. Si algún stand dejó de estar disponible, no se registra nada y se indica cuál.

---

## 4. Presidencia (solo lectura)

1. Ingresa y ve el resumen: ocupación, avance hacia el 100%, ventas y embudo.
2. Consulta el plano de solo lectura y la ocupación por zona y tipo.
3. Revisa el desempeño por ejecutivo.
4. Exporta reportes en CSV o PDF.
5. Lee los comunicados.
6. No puede modificar datos, estados ni configuraciones.

---

## 5. Mapa de estados del lead

```
Nuevo → Contactado → Interesado → Propuesta enviada → Negociación → Reservado → Vendido
  │         │            │               │                │             │
  └─────────┴────────────┴───────────────┴────────────────┴─────────────┴──► Descartado (con motivo)
Reservado → (liberar) → Negociación u otra etapa anterior
```

| Estado del lead | Estado del stand asociado |
|---|---|
| Nuevo (desde formulario) | Bloqueado temporal |
| Nuevo/Contactado/Interesado/… | Bloqueado temporal o Disponible (si expiró) |
| Reservado | Reservado |
| Vendido | Vendido |
| Descartado | Disponible (se libera) |

La venta directa del administrador crea el lead directamente en **Vendido**; el stand pasa de Disponible a Vendido sin bloqueo ni reserva previos.

---

## 6. Diagrama de flujo general

```mermaid
flowchart TD
    A[Cliente en el sitio] --> B{¿Cómo contacta?}
    B -->|Plano + formulario| C[POST /requests]
    B -->|Botón WhatsApp| D[POST /whatsapp-leads]
    B -->|Chat| E[Agente de Atención]
    E -->|Interés| C
    C --> F[Crear empresa, contacto y lead]
    D --> F
    F --> G[Asignación equitativa]
    G --> H{¿Hay stand?}
    H -->|Sí| I[Bloqueo 30 min]
    H -->|No| J[Redirección a WhatsApp del ejecutivo]
    I --> K[Constancia + correo + aviso al ejecutivo]
    K --> L{¿Ejecutivo confirma?}
    L -->|Sí| M[Reservado]
    L -->|No, expira| N[Disponible + nutrición N1]
    M --> O[Contrato aprobado + pago]
    O --> P[Vendido]
    M -->|No se concreta| Q[Liberar + Descartado]
```
