# Flujos por rol

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.4 · 3 de diciembre de 2026 · Pantallas: `03`. Flujos técnicos: `06`.

**[Usuario]** persona · **[Sistema]** API o n8n · **[IA]** chat · **Estado →** resultado.

---

## 1. Cliente potencial (sin cuenta)

### 1.1 Reservar stands

1. [Usuario] Explora el plano (3 estados) y abre la ventana flotante de un stand **Disponible**.
2. [Usuario] Elige por stand: stand con paquete básico, o un paquete (Oro, Platino, Diamante). Cada paquete es individual. Máximo 3 stands.
3. [Usuario] Presiona «Reservar» y completa el formulario flotante: empresa, correo, rubro, país y WhatsApp.
4. [Sistema] Valida Turnstile y límite de tasa. En una transacción: busca o crea la empresa, crea contacto y lead, asigna ejecutivo y bloquea los stands; si alguno ya no está disponible, revierte todo y responde 409.
   Stand → **Bloqueado temporal** (publicado como Reservado). Lead → **Nuevo**.
5. [Sistema] Muestra código, cuenta regresiva y ejecutivo.
6. [Usuario] Descarga la constancia y/o escribe al ejecutivo por WhatsApp.
7. [Sistema] n8n envía desde el correo de EMC la confirmación al cliente y el aviso al ejecutivo.
8. [Ejecutivo] Contacta, completa los datos de la empresa y pasa el stand a **Reservado**, o el bloqueo expira (1.4).

| Situación | Resultado |
|---|---|
| Otro cliente tomó el stand | «Ya no está disponible»; vuelve al plano actualizado |
| Cierra la página | El bloqueo sigue; la constancia se descarga con el código |
| El correo rebota | El ejecutivo lo marca inválido |

### 1.2 Botón de WhatsApp

1. [Usuario] Presiona el botón flotante y completa el mismo formulario corto.
2. [Sistema] Detecta duplicados (si la empresa ya tiene ejecutivo, deriva a él y avisa al administrador) o asigna por equidad. Lead → **Nuevo**.
3. [Sistema] Avisa al ejecutivo y abre `wa.me` con su número, texto y código de referencia.
4. [Ejecutivo] Continúa por WhatsApp y presiona «Contacté por WhatsApp».

### 1.3 Chat

1. [Usuario] Pregunta.
2. [Sistema] Responde desde preguntas frecuentes; si no hay coincidencia, [IA] responde con la información aprobada.
3. [Sistema] Sin IA disponible: respuesta fija y «Dejar mis datos».
4. [Usuario] Si hay interés, se abre el formulario corto; el envío sigue 1.1 o 1.2 y vincula el chat al lead. Si pide una persona, se redirige al WhatsApp de su ejecutivo.

### 1.4 Bloqueo expirado

1. [Sistema] El stand supera `hold_expires_at` y se muestra Disponible de inmediato.
2. [Sistema] En la siguiente ejecución de `tick` se persiste Disponible, se escribe el evento, se encola el correo N1 y se avisa al ejecutivo.
3. [Ejecutivo] Decide si recontacta; el lead sigue abierto.

---

## 2. Ejecutivo de ventas

### 2.1 Día típico

1. Entra a Inicio: alertas, acciones de hoy y leads nuevos.
2. Atiende primero las empresas en seguimiento **Nuevo** (primer contacto en ≤ 4 horas laborales) y registra la actividad.
3. En Empresas filtra por seguimiento (chips) y abre la ventana flotante de cada empresa para contactar, completar datos y programar la próxima acción.
4. Consulta el plano antes de ofrecer un stand.

### 2.2 Cartera e invitaciones

1. Agrega empresas o importa su Excel (plantilla, mapeo, vista previa, confirmar).
2. [Sistema] Normaliza, detecta duplicados (los dudosos van al administrador) y marca «sin contacto» las que no tienen ningún dato.
3. Invitación según `invitations.mode`:
   - **Automático:** [Sistema] invita por correo (texto plano) a las empresas con correo, sin seguimiento tras las horas de espera.
   - **Manual:** selecciona empresas y presiona «Invitar».
4. [Sistema] n8n envía por lotes desde el correo de EMC. Seguimiento → **Invitada**.

### 2.3 De la oportunidad a la venta

1. Abre la empresa → Seguimiento. Contacta y registra actividad. Etapa → **Contactado**; luego **Interesado**.
2. «Generar documento» (3.7.1): elige la plantilla publicada, edita contenido, ajusta precio y descuento (hasta el tope).
3. «Descargar PDF» o «Enviar por correo» (automático desde el correo de EMC, si la empresa tiene correo). No requiere aprobación. Etapa → **Propuesta enviada** (si es propuesta); luego **Negociación**.
4. Si el cliente confirma: «Reservar stand» → stand **Reservado**, etapa **Reservado**.
5. Genera el contrato con una plantilla publicada y lo envía.
6. Cuando el cliente paga: «Registrar venta» (stands, paquete, monto, anticipo, comprobante, contrato). Stand → **Vendido**; etapa **Vendido**.

### 2.4 Reserva directa

En el plano, ventana del stand disponible → «Reservar para un cliente» → elige una oportunidad propia. Stand → **Reservado** (sin bloqueo previo).

### 2.5 Si no se concreta

«Liberar stand» con motivo → stand **Disponible**, reserva `cancelado`; el lead pasa a **Descartado** o a una etapa anterior.

### 2.6 No contactar

«Marcar No contactar» con motivo → la empresa y su correo y teléfono entran a la lista de exclusión y se cancelan los envíos pendientes.

### 2.7 Alertas

Nuevo lead asignado (al instante) · lead sin primer contacto (4 h laborales) · stand por expirar (minuto 20) · bloqueo expirado · oportunidad o reserva sin actividad (> 7 días) · reasignación.

---

## 3. Administrador

### 3.1 Puesta en marcha

1. Datos de la empresa (razón social, NIT, datos legales) y cuenta de envío (correo SMTP, tope diario, calentamiento, credencial en n8n); correo de prueba. Verificar SPF, DKIM y DMARC.
2. Configuración: evento, moneda, precio base por m², beneficios básicos, forma de pago, vigencia, bloqueo, máximo de stands, horario, tope de descuento, modo de invitaciones y textos legales.
3. Plano e inventario: revisar los 52 stands (precio, `map_ref`); registrar vendidos con venta directa. Paquetes: Oro, Platino, Diamante.
4. Rubros; 4 ejecutivos con su WhatsApp; usuarios de Presidencia.
5. Plantillas: ajustar tema, cargar cláusulas del contrato y **publicar** las plantillas (constancia, propuesta, contrato, invitación comercial, invitación por correo y N1).
6. Preguntas frecuentes y configuración del asistente IA.
7. Importar la base de 5 empresas, resolver duplicados y asignar.

### 3.2 Semana típica

Revisar Inicio y alertas · filtrar Empresas por seguimiento y reasignar si hace falta · resolver duplicados · revisar Envíos (cola, cuentas, exclusión) · revisar reportes · atender solicitudes de descuento sobre el tope generando el documento.

### 3.3 Publicar una plantilla

1. Edita el contenido por bloques y revisa la vista previa.
2. «Publicar versión»: queda aprobada y todos los ejecutivos la usan sin pedir aprobación.
3. Para cambiarla: nueva versión; «Restaurar versión» si algo sale mal.

### 3.4 Gestionar un ejecutivo

Crear (contraseña temporal; entra al reparto) · Bloquear (no ingresa; oportunidades abiertas marcadas para reasignar) · Desactivar · Reasignar cartera · Restablecer contraseña.

### 3.5 Duplicados

Abre el par → «Vincular», «Mantener como distintas», «Fusionar» o «Dejar en revisión» → [Sistema] aplica, audita y avisa al ejecutivo.

### 3.6 Cancelar una venta

«Cancelar venta» con motivo → stand **Disponible**, reserva `cancelado`, lead a la etapa que elija; auditado.

### 3.7 Venta directa

1. Reservas y ventas → «Registrar venta directa».
2. Elige o crea la empresa (avisa de duplicados), los stands disponibles con su opción de compra y el ejecutivo que cerró.
3. Revisa el monto (sin sumar paquete y stand); anticipo, comprobante y contrato opcionales.
4. «Registrar venta» → stand **Vendido**, lead **Vendido**, reserva `vendido`, auditoría. Si un stand dejó de estar disponible, no se registra nada.

### 3.8 Administrar stands y paquetes

Edita stands (precio, zona, tipo, estado, inhabilitar) y paquetes (precio, beneficios, activo) en el panel; el sitio público se actualiza solo.

---

## 4. Presidencia (solo lectura)

Ve ocupación, avance hacia el 100%, ventas, embudo y ranking; el plano interactivo; el desempeño por ejecutivo; exporta reportes en CSV. No modifica nada.

---

## 5. Etapas de seguimiento

```
Sin seguimiento → Invitada → Nuevo → Contactado → Interesado → Propuesta enviada → Negociación → Reservado → Vendido
                                 └────────────────── cualquier etapa ──────────────────► Descartado (con motivo)
Reservado → (liberar) → Negociación u otra etapa anterior
```

| Seguimiento | Stand asociado |
|---|---|
| Nuevo (desde formulario con stands) | Bloqueado temporal |
| Contactado / Interesado / … | Bloqueado temporal, o Disponible si expiró |
| Reservado | Reservado |
| Vendido | Vendido |
| Descartado | Disponible |

La venta directa crea el lead en **Vendido**; el stand pasa de Disponible a Vendido sin bloqueo ni reserva previos.

## 6. Diagrama general

```mermaid
flowchart TD
    A[Cliente en el sitio] --> B{¿Cómo contacta?}
    B -->|Plano + formulario| C[POST /requests con stands]
    B -->|Botón WhatsApp| D[POST /requests sin stands]
    B -->|Chat| E[FAQ / IA]
    E -->|Interés| D
    C --> F[Empresa, contacto, lead]
    D --> F
    F --> G[Asignación equitativa]
    G --> H{¿Con stands?}
    H -->|Sí| I[Bloqueo 30 min + constancia + correo por n8n]
    H -->|No| J[WhatsApp del ejecutivo]
    I --> K{¿Ejecutivo confirma?}
    K -->|Sí| L[Reservado → Vendido]
    K -->|No, expira| M[Disponible + N1]
```
