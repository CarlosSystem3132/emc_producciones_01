---
name: emc-astro-panels-and-plano
description: "Frontend de la plataforma EMC: conexión del sitio Astro existente y de su plano interactivo (InteractivePlano.tsx) con la API, formulario de solicitud, chat flotante y los paneles de administrador, ejecutivo y Presidencia. Úsala siempre que escribas o cambies código de Astro, islas React o Preact, el plano de stands, formularios, tablas de los paneles, estados visuales de stands o el cliente de la API, incluso si solo es un cambio de estilo del plano."
---

# Sitio Astro, plano y paneles

Fuente: `03` completo (cada pantalla, campo y botón), `04` (flujos), `02` §9 (rutas); `01` §7 (stack); `07` §4 (mismo origen en pruebas).

## Primero, leer el código existente

El sitio ya existe (Astro estático en Hostinger) con un plano de 52 stands en `src/components/InteractivePlano.tsx`. **Antes de escribir nada, lee ese archivo y los datos de los stands.** Si no los tienes (P17, P23), detente y pídelos; no recrees el plano de memoria. El sitio actual muestra estados Disponible, Seleccionado y Reservado y reserva por WhatsApp a números fijos: la integración reemplaza el origen de datos y el flujo de reserva, conservando el aspecto actual.

## Conexión del plano

1. El estado de cada stand viene de `GET /v1/public/stands` (con ETag). Consulta cada 10–15 s con ETag (`02` §1) y al volver a enfocar la pestaña; usa `If-None-Match` para no descargar sin cambios. Ante un 409 se refresca el plano y se avisa.
2. Estados visibles y su significado en `03` §0.1 (disponible, bloqueado, reservado, vendido, inhabilitado). El cliente solo ve el estado básico, nunca datos de clientes.
3. La selección es local hasta enviar el formulario; hasta entonces **no hay bloqueo**. El tope de stands por solicitud viene de la configuración (propuesta 3).
4. Al enviar (`POST /v1/public/requests`) si la API responde 409, muestra qué stands ya no están disponibles y deja elegir otros sin perder lo escrito.
5. La opción de compra por stand es «Solo stand» o un paquete; el precio mostrado es el que devuelve la API (`emc-pricing-packages`). El frontend no calcula precios.
6. Tras el éxito muestra código, vencimiento del bloqueo, ejecutivo y el enlace `wa.me` con el código; la constancia es una URL firmada.
7. Los botones de WhatsApp de stands y paquetes del sitio actual apuntan a números fijos; cuando se conecte el flujo, deben usar el formulario (1.2) o el formulario corto (1.4), que asignan ejecutivo y redirigen a `wa.me/<número del ejecutivo>`.

## Formulario y chat público

Formulario, confirmación, botón flotante de WhatsApp y chat en `03` §1.2–1.5. Turnstile y campo trampa (honeypot) obligatorios. Los errores del servidor se traducen a mensajes claros, sin detalles técnicos. El chat usa `POST /v1/public/chat`; solo ejecuta la `accion_ui` que devuelve la API.

## Paneles

- Un único proyecto Astro con islas por pantalla, bajo `panel.dominio`; rutas y menús exactamente como `03` §2, §3, §4 y §5.
- **Cliente de la API generado desde el OpenAPI** del backend; no escribas URLs ni tipos a mano.
- Autenticación: token de acceso corto en memoria y refresh en cookie httpOnly; cambio de contraseña obligatorio en el primer ingreso. En pruebas, panel y API bajo el mismo origen (`07` §4).
- El panel de ejecutivo es **móvil primero** (se usa en el teléfono); administrador y Presidencia, escritorio.
- Presidencia: ninguna acción de escritura en la interfaz ni en el cliente.
- Textos con claves de traducción (P15); español por defecto; fechas en hora de La Paz.
- Accesibilidad básica: etiquetas, foco visible, contraste, teclado en el plano.

## Fuera de alcance

Editor de layouts, plantillas propias del ejecutivo, exportación PDF de reportes, push y Telegram, reglas de asignación por rubro (`06` R3, R6–R9).

## Pruebas

Pruebas de componentes de las islas críticas (plano, formulario, bandeja de selección); prueba extremo a extremo del camino «elegir stand → enviar → constancia» y del conflicto 409; comprobación de que ningún precio se calcula en el cliente.
