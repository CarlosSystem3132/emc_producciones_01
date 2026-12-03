# Diseño de plantillas (identidad visual EXPOINCO)

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.4 · 3 de diciembre de 2026 · Pantallas de plantillas y documentos: `03` §3.6, §3.7. Flujo de generación: `06` AF-05.

---

## 1. Decisión

Todas las plantillas PDF (constancia, propuesta, invitación comercial, contrato) usan el diseño del HTML entregado por el dueño: **`design/EXPOINCO_PLANTILLA.html`** (versión 5 «Ondas suaves», plantillas «Invitación comercial» y «Membrete corporativo», en Carta y A4). Es la **referencia visual inmutable**: no se edita; cualquier cambio de diseño lo aprueba el dueño.

El diseño está implementado como layouts de WeasyPrint en **`templates/layouts/expoinco/`**.

## 2. Archivos

| Ruta | Contenido |
|---|---|
| `design/EXPOINCO_PLANTILLA.html` | HTML original del dueño (incluye su editor y su barra) |
| `design/render_test.py` | Renderiza los layouts con datos de ejemplo; comprueba 1 página en Carta y A4, tamaño, fuentes incrustadas y bloqueo de URLs externas. Es también la referencia de cómo se renderiza |
| `design/samples/` | PDF y PNG de ejemplo generados por la prueba |
| `templates/layouts/expoinco/layout.html.j2` | Base: encabezado y pie con ondas, logo y contactos |
| `templates/layouts/expoinco/membrete.html.j2` | Membrete corporativo: base de constancia, propuesta y contrato |
| `templates/layouts/expoinco/invitacion.html.j2` | Invitación comercial de una hoja |
| `templates/layouts/expoinco/document.css` | Estilos del diseño más ajustes para WeasyPrint |
| `templates/layouts/expoinco/fonts/`, `logo.jpg`, `_icons.html.j2` | Fuentes, logo e iconos extraídos del HTML original |

## 3. Qué se conserva y qué no

| Se conserva | No pasa al proyecto (es del editor del HTML) |
|---|---|
| Ondas de encabezado y pie, colores, tipografías, tarjetas, botones, subrayado dorado, proporción y **hoja única** | Barra de herramientas, edición en pantalla (`contenteditable`), botón PNG, botón Imprimir |
| Hojas Carta (215,9 × 279,4 mm) y A4 (210 × 297 mm), sin márgenes de página | Autoajuste del texto con JavaScript (`data-fit`) |
| Fecha larga del evento (un día, rango en un mes, entre meses, entre años) | QR generado en el navegador (se genera en el servidor con `segno`) |
| Logo, iconos y textos de marca | Textos comerciales fijos con cifras (§8) |

## 4. Tokens de diseño

| Token | Valor |
|---|---|
| Negro de marca | `#0D0D0D` |
| Dorado de marca | `#F5B301` |
| Gris oscuro de ondas y tarjetas | `#3A3A3A` |
| Texto | `#2B2B2B` (secundario `#5f5f5f`) |
| Dorados de apoyo | `#F7C95A`, `#FBE3A0`, `#FDF3D6`, borde `#E9E1CC`, iconos `#B58300` |
| Títulos | Montserrat 700, 800 y 900 |
| Cuerpo | Fira Sans 400, 500 y 600 |
| Fuentes | Subconjunto latino de 200 glifos por peso (tildes, ñ, ¿ ¡ « » y signos usados) |
| Encabezado / pie | 148 px / 128 px; margen lateral 36 px |

## 5. Contexto de datos y variables permitidas

El layout recibe campos **ya formateados** por el backend; el administrador no los edita.

| Campo del layout | Origen |
|---|---|
| `empresa.razon_social` | Empresa del lead |
| `contacto.nombre`, `contacto.cargo` (pueden estar vacíos), `contacto.saludo` | Contacto; el saludo es «Estimado/a {nombre}» o, sin nombre, «Estimados señores de {empresa}» |
| `remitente.razon_social`, `remitente.area`, `remitente.ciudad`, `remitente.correo`, `remitente.whatsapp`, `remitente.telefono_fijo`, `remitente.direccion`, `sitio.url` | Configuración |
| `remitente.whatsapp_url` (`wa.me/…`), `remitente.telefono_fijo_tel`, `remitente.mapa_url` | Derivados por el backend |
| `ejecutivo.nombre` | Lead |
| `evento.fecha_larga`, `evento.anio`, `evento.lugar` | Evento; formato en `design/render_test.py` (`fecha_larga`); `lugar` admite salto de línea |
| `documento.fecha_emision_larga`, `documento.codigo` | Documento |
| `condiciones.vigencia`, `condiciones.pago` | Configuración (Precios y beneficios) |
| `cuerpo_html`, `asunto` | Plantilla ya renderizada y saneada |
| `pagina` (`letter` o `A4`) | Configuración (por defecto Carta) |
| `marca.nombre`, `marca.subtitulo`, `marca.firma_pie`; logo | Tema (`03` §3.6) |
| `paquetes[]` (`clave`, `nombre`, `precio_fmt`, `beneficios[]`), `stand.precio_m2_fmt`, `moneda`, `qr_svg` | Paquetes activos y configuración (invitación comercial) |

**Lista blanca de variables para los bloques editables**

| Grupo | Variables |
|---|---|
| Empresa | `empresa.razon_social`, `empresa.nit`, `empresa.rubro`, `empresa.ciudad`, `empresa.pais` |
| Contacto | `contacto.nombre`, `contacto.cargo`, `contacto.saludo`, `contacto.correo`, `contacto.whatsapp` |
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

## 6. Layout por tipo y bloques editables

| Tipo de plantilla | Layout |
|---|---|
| Constancia, propuesta, contrato | `membrete` |
| Invitación comercial (PDF de una hoja) | `invitacion` |
| Invitación por correo y nutrición | Ninguno: texto plano |

**Bloques.** El cuerpo de una plantilla PDF es una lista de bloques `{id, tipo, contenido, locked}`:

| Tipo | Contenido | Saneamiento |
|---|---|---|
| `texto` | Texto plano con variables | Se escapa todo el HTML |
| `texto_formato` | Texto con formato básico (párrafos, negrita, cursiva, listas) | Se eliminan etiquetas y atributos fuera de la lista permitida, incluido `<script>` |
| `clausula` | Cláusula legal (solo contratos) con interruptor `locked` | Como `texto_formato` |

**Aprobación.** Publicar una versión de plantilla (`03` §3.6) equivale a aprobarla: desde ese momento todos los ejecutivos la usan sin aprobación por documento. Las plantillas en borrador solo las ve el administrador.

**Reglas de edición** (administrador y ejecutivo al generar un documento):

1. Se puede editar cualquier bloque salvo los `locked`; editar uno bloqueado se rechaza con `block_locked` y un bloque inexistente con `block_unknown`.
2. Las variables son fichas no editables; «Restaurar bloque» vuelve al texto de la plantilla.
3. Se rechaza la sintaxis de plantilla (`{% %}`) y toda variable fuera de la lista blanca.
4. Si el cuerpo no cabe en una hoja, el documento se rechaza con `document_overflow`.
5. El texto de las cláusulas del contrato lo carga el administrador en la plantilla; un contrato con alguna cláusula vacía no se publica ni se genera.

## 7. Reglas de renderizado

1. WeasyPrint se fija a una versión exacta. Desde la 68 el `url_fetcher` es una **clase** (`URLFetcher`); `design/render_test.py` define `SafeFetcher`, que solo permite leer archivos dentro de `templates/layouts/expoinco/` y bloquea la red.
2. El color de los iconos se pasa explícito (`icon('mail', '#F7C95A')`): en WeasyPrint `currentColor` no hereda el color del CSS.
3. El pie usa una tabla, no `grid`: con `grid` y enlaces flexibles las filas no se dibujaban.
4. Listas y columnas usan bloques con márgenes en lugar de `flex` con `gap`, para que las alturas sean estables.
5. Debe resultar **una sola página** en Carta y A4. Si el cuerpo es demasiado largo, se rechaza con `DocumentoNoCabe` (en la API, `document_overflow`); no se corta ni pasa a una segunda hoja. Se miden las **líneas de texto** (`margen_libre_px` en `design/render_test.py`), porque la hoja comprime los bloques y ocultaría el desborde.
6. Las fuentes se incrustan en el PDF; el PDF no necesita internet.
7. Se genera un PDF a la vez por proceso (memoria del contenedor en Render).

## 8. Diferencias con el HTML original

- Los paquetes, sus precios y beneficios, el precio por m², los beneficios estándar del stand y los datos de contacto y legales **vienen de los datos** (Paquetes y Configuración), no del texto del HTML; las cifras y listas del HTML original no se usan.
- Se quitó del texto «Puente directo hacia EE. UU.» la frase «(20 % de descuento con el Paquete Diamante)»: el descuento es un beneficio del paquete y aparece en su lista.
- Los beneficios son texto plano (el HTML original resaltaba frases con negrita).
- Los textos «Propuesta de valor», «Seguridad financiera» e introducción del layout `invitacion` se copiaron tal cual y los edita el administrador como bloques.
- La fecha del evento sale del evento configurado: 21, 22 y 23 de abril de 2027.

## 9. Cómo cambiar el diseño

1. Obtener la aprobación del dueño.
2. Modificar solo `templates/layouts/expoinco/` (nunca `design/EXPOINCO_PLANTILLA.html`).
3. Ejecutar `python design/render_test.py`: debe dar 1 página en Carta y A4 para cada layout y bloquear URLs externas.
4. Revisar los PNG de `design/samples/` y compararlos con el HTML original.

## 10. Verificación realizada

- `design/render_test.py` generó 4 PDF (membrete e invitación, Carta y A4): 1 página cada uno, tamaño exacto, fuentes incrustadas; un cuerpo demasiado largo fue rechazado y una URL externa fue bloqueada.
- Los PNG se compararon con el HTML a simple vista; no se hizo comparación píxel a píxel con un navegador.
- Los datos de las muestras son de ejemplo; los precios usados son los del HTML original, solo para comparar el diseño.
