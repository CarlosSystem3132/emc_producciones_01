# Flujos por rol

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.3 · 1 de diciembre de 2026 · Pantallas: `03`. Flujos técnicos: `06`.

Notación: **[Usuario]** acción de una persona · **[Sistema]** acción automática de la API o de n8n · **[IA]** paso con agente de IA · **Estado →** cambio resultante.

---

## 1. Cliente potencial (sin cuenta)

### 1.1 Flujo A — Reservar stands desde el plano

1. [Usuario] Explora el plano y puede consultar el chat en cualquier momento.
2. [Usuario] Filtra por zona o tipo y selecciona stands **Disponibles**; ve dimensiones, precio y paquetes.
3. [Usuario] Elige «Solo stand» para cada stand o un paquete: Oro (1 stand), Platino (2) o Diamante (4). El paquete incluye sus stands y no se suma a su precio. Máximo 4 stands por solicitud.
4. [Usuario] Presiona «Reservar» y completa el formulario obligatorio.
5. [Sistema] Valida Turnstile, esquema y límite de tasa.
6. [Sistema] En una transacción: busca o crea la empresa (duplicados a la cola, sin fusionar), crea contacto y lead (origen web), asigna ejecutivo equitativamente y bloquea los stands. Si alguno ya no está disponible, revierte todo y responde 409.
   Stand → **Bloqueado temporal** (30 min). Lead → **Nuevo**.
7. [Sistema] Muestra la confirmación: código, cuenta regresiva y ejecutivo asignado.
8. [Usuario] Presiona «Descargar constancia (PDF)» (solicitud, no venta).
9. [Sistema] n8n envía el correo de confirmación desde la cuenta de la empresa con los datos de stands, paquete y ejecutivo, y el aviso al ejecutivo (panel y correo).
10. [Usuario] Puede presionar «Escribir a mi ejecutivo por WhatsApp».
11. [Ejecutivo] Contacta, valida y pasa el stand a **Reservado** (el conteo se detiene), o el bloqueo expira (1.4).

| Situación | Resultado |
|---|---|
| Otro cliente tomó el stand antes | «Ya no está disponible»; vuelve al plano actualizado |
| El cliente cierra la página | El bloqueo sigue; la constancia se descarga con el código |
| Correo o WhatsApp mal escritos | La validación lo detecta; si el correo rebota, el ejecutivo lo marca inválido |

### 1.2 Flujo B — Botón de WhatsApp

1. [Usuario] Presiona el botón flotante y completa el formulario corto, incluida la consulta.
2. [Sistema] Valida y detecta duplicados; si la empresa ya pertenece a un ejecutivo, deriva a él y avisa al administrador; si no, asigna por equidad. Crea el lead (origen whatsapp). Lead → **Nuevo**.
3. [Sistema] Notifica al ejecutivo (panel y correo) con el mensaje del cliente.
4. [Sistema] Devuelve el enlace `wa.me` del ejecutivo con texto prellenado y código de referencia.
5. [Usuario] El navegador abre WhatsApp; si se bloquea, usa «Abrir WhatsApp».
6. [Ejecutivo] Continúa por WhatsApp y presiona «Contacté por WhatsApp».

### 1.3 Flujo C — Consulta por chat

1. [Usuario] Abre el chat y pregunta.
2. [Sistema] Busca en las preguntas frecuentes; si coincide, responde sin IA.
3. [IA] Si no coincide, el agente de Atención responde con la información aprobada y sus herramientas (precios, paquetes, disponibilidad).
4. [Sistema] Si todos los proveedores de IA fallan, muestra una respuesta fija y ofrece «Dejar mis datos».
5. [Usuario] Si hay interés, el agente abre el formulario con datos precargados que el cliente confirma; el envío sigue el Flujo A o B y el chat queda vinculado al lead.
6. [Sistema] Si el cliente pide hablar con una persona, registra la solicitud y redirige al WhatsApp del ejecutivo asignado.

### 1.4 Flujo D — Bloqueo expirado

1. [Sistema] El stand supera `hold_expires_at` y deja de mostrarse como bloqueado de inmediato.
2. [Sistema] n8n (`holds_timer`, con `holds_sweep` de respaldo) llama a la API, que lo persiste como **Disponible** y escribe el evento.
3. [Sistema] La API deja en cola el correo de nutrición N1 (lo envía n8n) y avisa al ejecutivo «Bloqueo expirado».
4. [Ejecutivo] Decide si recontacta; el lead sigue abierto con su etapa.

---

## 2. Ejecutivo de ventas

### 2.1 Día típico

1. Ingresa; en Inicio ve alertas, comunicados, oportunidades nuevas y acciones de hoy.
2. Atiende primero las **Nuevas sin contactar** (meta: primer contacto en 4 horas laborales).
3. Contacta por WhatsApp, llamada o correo y registra la actividad (un clic para WhatsApp).
4. Revisa «Seguimiento manual» y completa datos de contacto de las empresas que los necesitan.
5. Consulta el plano antes de ofrecer un stand.
6. Programa la próxima acción en cada oportunidad.
7. Revisa notificaciones y comunicados.

### 2.2 Perfil y cartera

1. Completa su perfil (cargo, experiencia, foto, WhatsApp, correo público).
2. Agrega empresas una a una o importa su Excel (descarga la plantilla, sube, mapea, revisa la vista previa, confirma).
3. [Sistema] Normaliza, detecta duplicados y manda los dudosos al administrador. Las empresas sin ningún dato de contacto quedan en «Seguimiento manual».
4. Selecciona empresas con correo y presiona «Enviar invitación».
5. [Sistema] Pone las invitaciones de texto plano en la cola de Difusión (lotes, horario, tope, exclusión); n8n las envía. Empresa → **Prospecto**; tras el envío, lead → **Contactado**.

### 2.3 De la oportunidad a la venta

1. Abre la ficha y revisa lo que pidió el cliente.
2. Contacta y registra la actividad. Etapa → **Contactado**.
3. Si hay interés: **Interesado**.
4. Ajusta precio o descuento: dentro del tope se aplica; sobre el tope crea una solicitud al administrador.
5. Presiona «Generar documento» (propuesta), elige plantilla y, si quiere, edita el cuerpo (todo salvo bloques bloqueados).
6. [Sistema] Genera el PDF con empresa, stands, paquete y datos del ejecutivo. Documento → **Borrador**.
7. Revisa la vista previa y presiona «Enviar a revisión» (si el ajuste lo exige para propuestas) o «Enviar».
8. [Administrador] Aprueba. Documento → **Aprobado**.
9. Envía por correo (n8n, desde la cuenta de la empresa), por WhatsApp con enlace firmado o descarga el PDF. Etapa → **Propuesta enviada**.
10. Hace seguimiento y registra cada actividad. Etapa → **Negociación**.
11. Si el cliente confirma, presiona «Reservar stand». Stand → **Reservado**; el conteo se detiene. Etapa → **Reservado**.
12. Prepara el contrato (borrador) y lo envía a revisión; el administrador lo aprueba.
13. Cuando el cliente paga, presiona «Registrar venta»: stands, paquete, monto, anticipo (opcional), comprobante y contrato.
14. [Sistema] Stand → **Vendido** (rojo); etapa → **Vendido**; actualiza reportes y avance de meta.

### 2.4 Reserva directa para un cliente en negociación

1. En el plano selecciona un stand **Disponible** y presiona «Reservar para un cliente».
2. Elige una oportunidad propia.
3. [Sistema] Stand → **Reservado** (sin bloqueo previo); registra evento y actividad.

### 2.5 Si la negociación no se concreta

1. Presiona «Liberar stand» e indica el motivo.
2. [Sistema] Stand → **Disponible**; si había reserva, pasa a `cancelado`.
3. Elige el destino del lead: **Descartado** (con motivo) o una etapa anterior.

### 2.6 Cliente que no quiere más contacto

1. Presiona «Marcar No contactar» e indica el motivo.
2. [Sistema] Marca la empresa, agrega correo y teléfono a la lista de exclusión y cancela los envíos pendientes.

### 2.7 Alertas que recibe

| Alerta | Cuándo |
|---|---|
| Nuevo lead asignado | Al instante |
| Lead nuevo sin primer contacto | Pasadas 4 horas laborales |
| Stand bloqueado por expirar | Al minuto 20 del bloqueo |
| Bloqueo expirado | Al liberarse |
| Oportunidad sin actividad | Más de 7 días |
| Reserva inactiva | Más de 7 días |
| Documento aprobado o rechazado | Al decidirse |
| Descuento aprobado o rechazado | Al decidirse |
| Reasignación | Cuando el administrador mueve una oportunidad |
| Comunicado | Al publicarse |

---

## 3. Administrador

### 3.1 Puesta en marcha (una sola vez)

1. Registra los datos de la empresa (razón social, NIT y datos legales) y la cuenta de envío (correo del buzón SMTP, tope diario, inicio de calentamiento y nombre de su credencial en n8n); envía un correo de prueba.
2. Verifica SPF, DKIM y DMARC del dominio.
3. Configura evento (fecha, lugar), moneda ($us), precio base por m², beneficios estándar, forma de pago, vigencia de propuestas, duración del bloqueo, máximo de stands por solicitud, horario laboral, aprobación por tipo de documento y textos legales.
4. Revisa zonas, los 52 stands y los paquetes (Oro, Platino, Diamante); registra los stands ya vendidos con «Registrar venta directa» (3.8).
5. Crea los rubros y su prioridad.
6. Crea los 4 ejecutivos con su WhatsApp y los usuarios de Presidencia.
7. Ajusta el tema (logo y colores), carga el texto de las cláusulas del contrato y marca las plantillas predeterminadas.
8. Carga las preguntas frecuentes y la información aprobada para el chat.
9. Configura cada agente: modo, prompt y reglas.
10. Importa la base de 5 empresas, resuelve duplicados y las asigna equitativamente.

### 3.2 Semana típica

1. [Lunes] Revisa el resumen semanal (ocupación, embudo, carga por ejecutivo).
2. Crea y programa campañas (revisa destinatarios, envía prueba, programa).
3. Pega listas o enlaces para extraer empresas y valida las sugerencias de prospección.
4. Resuelve duplicados.
5. Revisa a diario Alertas y aprobaciones: documentos en revisión, descuentos, oportunidades sin seguimiento, reservas inactivas.
6. Revisa la carga por ejecutivo y reasigna si hace falta.
7. Publica comunicados.
8. Revisa dashboard y reportes.
9. Revisa el estado de los proveedores de IA, las cuentas de envío y n8n.

### 3.3 Aprobar un documento

1. [Ejecutivo] Envía el documento a revisión. Estado → **En revisión**.
2. [Administrador] Revisa la vista previa (texto, precios, datos).
3. «Aprobar» → **Aprobado** (habilita el envío), o «Rechazar» con comentario → **Borrador** y se avisa al ejecutivo.
4. Los contratos siempre pasan por este paso.

### 3.4 Gestionar un ejecutivo

| Acción | Efecto |
|---|---|
| Crear | Usuario con contraseña temporal; entra al reparto equitativo |
| Bloquear | No puede ingresar; sus oportunidades abiertas se marcan para reasignación y el administrador recibe alerta |
| Desactivar | Deja de recibir asignaciones y de ingresar |
| Reasignar cartera | Mueve oportunidades abiertas a otros ejecutivos (equitativo o elegido) |
| Restablecer contraseña | Genera una temporal |

### 3.5 Resolver un duplicado

1. Abre el par y compara datos, oportunidades y ejecutivos.
2. Elige «Vincular al existente», «Mantener como distintas», «Fusionar» o «Dejar en revisión».
3. [Sistema] Aplica la decisión, audita y notifica al ejecutivo afectado.

### 3.6 Cancelar una venta

1. Abre la reserva vendida, presiona «Cancelar venta» e indica el motivo.
2. [Sistema] Stand → **Disponible**; reserva → `cancelado`; lead → la etapa que elija el administrador; auditoría.

### 3.7 Ajustar un agente de IA

1. Abre Agentes de IA y elige el módulo.
2. Edita prompt y reglas; prueba con la caja de prueba.
3. Guarda (crea una versión nueva; se puede restaurar la anterior).
4. Elige el modo (Automático, Con aprobación, Apagado) dentro de lo permitido.
5. Revisa «Ejecuciones» para detectar respuestas defectuosas.

### 3.8 Registrar una venta directa

Para stands vendidos fuera del flujo web.

1. En Reservas y ventas presiona «Registrar venta directa».
2. Elige o crea la empresa (el sistema avisa de posibles duplicados) y, si lo tiene, el contacto.
3. Elige los stands disponibles, la opción de compra de cada uno (solo stand o paquete) y el ejecutivo que cerró la venta.
4. Revisa el monto calculado (sin sumar paquete y stand); si lo cambia, indica el motivo. Agrega anticipo, comprobante y contrato si los tiene.
5. Presiona «Registrar venta». [Sistema] Stand → **Vendido**; lead → **Vendido**; reserva `vendido`; auditoría. Si algún stand dejó de estar disponible, no se registra nada y se indica cuál.

### 3.9 Generar y enviar un documento (administrador y ejecutivo)

El ejecutivo solo ve su cartera; el administrador, todas las empresas.

1. Elige la empresa (o presiona «Generar documento» en su ficha) y el contacto destinatario.
2. Elige la plantilla: constancia, propuesta, contrato (borrador) o invitación comercial.
3. Si la plantilla lleva precio y la empresa no tiene oportunidad, elige los stands y, para cada uno, «Solo stand» o paquete (con descuento si corresponde). La invitación comercial no pide stands.
4. Edita el cuerpo: todos los bloques menos los bloqueados (cláusulas legales del contrato). Las variables no se editan en el texto.
5. Revisa la vista previa; si el texto no cabe en una hoja, el sistema lo indica.
6. Presiona **Descargar PDF**, **Enviar por correo** o **Enviar por WhatsApp**:
   - Correo: sale por n8n desde la cuenta de la empresa con el PDF adjunto.
   - WhatsApp: se abre el chat del contacto con el texto y un enlace firmado; el envío lo confirma la persona.
   - Si el documento exige aprobación, primero «Enviar a revisión».

---

## 4. Presidencia (solo lectura)

1. Ingresa y ve el resumen: ocupación, avance hacia el 100%, ventas y embudo.
2. Consulta el plano de solo lectura y la ocupación por zona y tipo.
3. Revisa el desempeño por ejecutivo.
4. Exporta reportes en CSV.
5. Lee los comunicados.
6. No puede modificar datos, estados ni configuraciones.

---

## 5. Estados del lead

```
Nuevo → Contactado → Interesado → Propuesta enviada → Negociación → Reservado → Vendido
  │         │            │               │                │             │
  └─────────┴────────────┴───────────────┴────────────────┴─────────────┴──► Descartado (con motivo)
Reservado → (liberar) → Negociación u otra etapa anterior
```

| Estado del lead | Estado del stand asociado |
|---|---|
| Nuevo (desde formulario) | Bloqueado temporal |
| Contactado / Interesado / … | Bloqueado temporal, o Disponible si expiró |
| Reservado | Reservado |
| Vendido | Vendido |
| Descartado | Disponible (se libera) |

La venta directa crea el lead directamente en **Vendido**; el stand pasa de Disponible a Vendido sin bloqueo ni reserva previos.

## 6. Diagrama general

```mermaid
flowchart TD
    A[Cliente en el sitio] --> B{¿Cómo contacta?}
    B -->|Plano + formulario| C[POST /requests]
    B -->|Botón WhatsApp| D[POST /whatsapp-leads]
    B -->|Chat| E[Agente de Atención]
    E -->|Interés| C
    C --> F[Empresa, contacto y lead]
    D --> F
    F --> G[Asignación equitativa]
    G --> H{¿Hay stand?}
    H -->|Sí| I[Bloqueo 30 min]
    H -->|No| J[WhatsApp del ejecutivo]
    I --> K[Constancia + correo por n8n + aviso al ejecutivo]
    K --> L{¿Ejecutivo confirma?}
    L -->|Sí| M[Reservado]
    L -->|No, expira| N[Disponible + N1]
    M --> O[Contrato aprobado + pago]
    O --> P[Vendido]
    M -->|No se concreta| Q[Liberar + Descartado]
```
