---
name: emc-documents-templates
description: "Generación de PDF comerciales (constancia, propuesta, contrato) con plantillas Jinja2 en sandbox y WeasyPrint y el diseño visual EXPOINCO (layouts en templates/layouts/expoinco): variables permitidas, tema editable, estados y aprobación, seguridad del renderizado. Úsala siempre que crees o cambies plantillas, variables, layouts, el flujo de aprobación, el envío de documentos o cualquier texto legal que se imprima, incluso si solo es una 'constancia' o un 'PDF'."
---

# Documentos y plantillas

Fuente: `08` (diseño visual, contexto de datos y reglas de render); `03` §3.13, §6 (variables y ejemplos); `05` AF-07, AF-08; `02` §4.4, §11; `06` R7 y R8.

## Alcance de la v1

- Tipos: constancia (automática), propuesta, contrato (borrador). Canal: PDF y correo de texto.
- **Solo el administrador** crea y edita plantillas; los ejecutivos agregan texto adicional al generar cada documento (R7).
- Los layouts (HTML y CSS) **viven en el repositorio**, no en la base de datos; el administrador edita el tema: logo, colores, encabezado y pie (R8). Las tipografías no se cambian.

## Diseño obligatorio: EXPOINCO

Todos los PDF usan el diseño de `design/EXPOINCO_PLANTILLA.html`, ya implementado en `templates/layouts/expoinco/` (`layout.html.j2`, `membrete.html.j2`, `invitacion.html.j2`, `document.css`, fuentes, logo e iconos). Constancia, propuesta y contrato usan `membrete`; `invitacion` no se conecta hasta que se apruebe M-05.

1. **No rediseñes.** Colores, tipografías (Montserrat y Fira Sans), ondas, tarjetas y proporciones son los del HTML original. Un cambio de diseño se aprueba y se registra en `06`.
2. **Una sola hoja**, Carta o A4 (`pagina`). Si el cuerpo no cabe, rechaza el documento con `DocumentoNoCabe` (ver `margen_libre_px` en `design/render_test.py`, que mide líneas de texto); no lo recortes ni lo pases a una segunda hoja.
3. **Datos formateados por el backend.** El layout recibe los campos de `08` §5 (fechas largas, `remitente.whatsapp_url`, `paquetes[]`…); el cuerpo editable usa solo la lista blanca de `03` §6.1. Ninguna cifra comercial se escribe a mano en un layout.
4. **Reglas de WeasyPrint comprobadas** (`08` §7): fijar la versión exacta; `url_fetcher` como clase (≥ 68); color de iconos explícito; tablas o bloques en lugar de `grid` o `flex` con `gap` donde la altura importa.
5. **No portes del HTML original** su barra de herramientas, la edición en pantalla, el autoajuste en JavaScript ni el QR del navegador (el QR se genera con `segno`).
6. Antes de entregar cualquier cambio de plantillas o layouts ejecuta `python design/render_test.py`: debe dar 1 página en Carta y A4 y bloquear URLs externas. Mira los PNG de `design/samples/`.
7. Hasta resolver P25 (cifras) y P26 (contacto), nada de eso sale escrito en el código: se lee de los paquetes y de Configuración.

## Renderizado seguro

1. Jinja2 con `SandboxedEnvironment` y `StrictUndefined`: una variable inexistente falla con un error que nombra la variable.
2. **Lista blanca de variables** (`03` §6.1): `empresa.*`, `contacto.*`, `stand.*` (incluye `stand.beneficios_estandar`), `paquete.*`, `total.precio_stand`, `total.precio_paquete`, `total.precio_aplicado`, `total.descuento`, `total.final`, `moneda`, `ejecutivo.*`, `evento.*`, `remitente.*` (incluye `remitente.nit` y `remitente.datos_legales`). Nada fuera de la lista, nunca el objeto completo del modelo.
3. WeasyPrint con un `url_fetcher` restringido (clase `SafeFetcher` de `design/render_test.py`): sin red ni archivos fuera de `templates/layouts/expoinco/`. Un `url()` externo debe fallar.
4. Texto adicional del ejecutivo: se escapa; no admite HTML ni plantillas.

## Datos y precios

Los totales vienen de `price_snapshot` (skill `emc-pricing-packages`). El documento guarda `file_key` y `data_snapshot`; regenerar crea una versión nueva, no sobrescribe.

## Estados y aprobación (AF-07)

| Tipo | Estado inicial | Aprobación |
|---|---|---|
| Constancia | Aprobado (automático) | No |
| Propuesta | Borrador o Aprobado según el modo configurado | Administrador si está en revisión |
| Contrato | Borrador con marca de agua | **Siempre humana** |

Flujo: Borrador → En revisión (crea `approvals`) → Aprobado o Borrador con comentario. Solo los **Aprobados** se envían. Un contrato jamás se aprueba ni se envía sin una acción humana: prueba obligatoria.

## Contenido legal

El texto jurídico del contrato y los avisos los aporta EMC (P14). Si falta, no lo redactes: deja el bloque marcado como pendiente y avisa. El contrato usa `remitente.nit` y `remitente.datos_legales` de Configuración; si falta el NIT del cliente, devuelve un error que lo nombra (P5).

## Pruebas

Render en Carta y A4 de una sola hoja; Variable no permitida → error; variable faltante → error con su nombre; `url()` externo en un layout → falla; contrato sin aprobación → no se puede enviar; regenerar conserva la versión anterior; la constancia aclara que el bloqueo no es una venta y la duración sale de la configuración.
