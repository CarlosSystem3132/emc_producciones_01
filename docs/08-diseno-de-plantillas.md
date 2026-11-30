# Diseño de las plantillas (identidad visual EXPOINCO)
## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 30 de noviembre de 2026 · Complementa a `03-especificacion-de-paneles.md` §3.13 y §6

---

## 1. Decisión

Todas las plantillas PDF del proyecto (constancia, propuesta, contrato) usan el diseño del HTML entregado por el dueño: **`design/EXPOINCO_PLANTILLA.html`** (versión 5 «Ondas suaves», con las plantillas «Invitación comercial» y «Membrete corporativo», en Carta y A4). Ese archivo es la **referencia visual inmutable**: no se edita; cualquier cambio de diseño se aprueba y se registra en `06`.

El diseño se implementó como layouts de WeasyPrint en **`templates/layouts/expoinco/`** (decisión C11 en `06`).

## 2. Qué contiene y dónde está

| Ruta | Contenido |
|---|---|
| `design/EXPOINCO_PLANTILLA.html` | HTML original del dueño (referencia; incluye su editor y su barra) |
| `design/render_test.py` | Renderiza los layouts con datos de **ejemplo**, comprueba 1 página en Carta y A4, tamaño, fuentes incrustadas y bloqueo de URLs externas. Es también la referencia de cómo se renderiza |
| `design/samples/` | PDF y PNG de ejemplo generados por esa prueba |
| `templates/layouts/expoinco/layout.html.j2` | Base: encabezado y pie con ondas, logo, contactos |
| `templates/layouts/expoinco/membrete.html.j2` | Membrete corporativo: base de constancia, propuesta y contrato |
| `templates/layouts/expoinco/invitacion.html.j2` | Invitación comercial de una hoja (ver §6, propuesta M-05) |
| `templates/layouts/expoinco/document.css` | Estilos del diseño (del HTML original) + ajustes para WeasyPrint |
| `templates/layouts/expoinco/fonts/`, `logo.jpg`, `_icons.html.j2` | Fuentes, logo e iconos extraídos del HTML original |

## 3. Qué se conserva y qué no pasa al proyecto

| Se conserva | No pasa al proyecto (es del editor del HTML) |
|---|---|
| Ondas de encabezado y pie, colores, tipografías, tarjetas, botones, el subrayado dorado, la proporción y la **hoja única** | Barra de herramientas, edición en pantalla (`contenteditable`), botón PNG, botón Imprimir |
| Dos hojas: Carta (215,9 × 279,4 mm) y A4 (210 × 297 mm), sin márgenes de página | Autoajuste del texto con JavaScript (`data-fit`) |
| Formato de fecha larga del evento (un día, rango en un mes, entre meses, entre años) | QR generado en el navegador (se genera en el servidor con `segno`) |
| Logo, iconos, textos de marca | Los textos comerciales fijos con cifras (ver §8) |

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
| Fuentes | Subconjunto latino de 200 glifos por peso; cubre tildes, ñ, ¿ ¡ « » y signos usados |
| Encabezado / pie | 148 px / 128 px; margen lateral 36 px |

## 5. Contexto de datos de los layouts

El layout recibe campos **ya formateados** que construye el backend; el administrador no los edita. Los bloques de contenido editables siguen usando la lista blanca de `03` §6.1.

| Campo del HTML original (barra) | Campo del layout | Origen |
|---|---|---|
| Empresa | `empresa.razon_social` | Empresa del lead |
| Atención a | `contacto.nombre`, `contacto.cargo` | Contacto |
| Remitente / Área | `remitente.razon_social`, `remitente.area` | Configuración |
| Ejecutivo | `ejecutivo.nombre` | Lead |
| Fecha del evento | `evento.fecha_larga`, `evento.anio` | Evento; formato en `design/render_test.py` (`fecha_larga`) |
| Lugar | `evento.lugar` | Evento (admite salto de línea) |
| Emisión | `documento.fecha_emision_larga` | Documento |
| N.º | `documento.codigo` | Documento |
| Vigencia | `condiciones.vigencia` | Configuración |
| Correo, WhatsApp, Fijo, Sitio, Dirección | `remitente.correo`, `remitente.whatsapp`, `remitente.telefono_fijo`, `sitio.url`, `remitente.direccion` | Configuración |
| (derivados) | `remitente.whatsapp_url` (`wa.me/…`), `remitente.telefono_fijo_tel`, `remitente.mapa_url` | Backend |
| Ciudad de emisión (fija en el HTML) | `remitente.ciudad` | Configuración |
| Cuerpo de la carta | `cuerpo_html`, `asunto` | Plantilla ya renderizada y saneada |
| Hoja Carta o A4 | `pagina` (`letter` o `A4`) | Configuración (por defecto Carta, P27) |
| Logo y textos del encabezado | `marca.nombre`, `marca.subtitulo`, `marca.firma_pie`; logo del tema | Tema (`03` 3.13) |
| Invitación: paquetes y precio por m² | `paquetes[]` (`clave`, `nombre`, `precio_fmt`, `beneficios[]`), `stand.precio_m2_fmt`, `moneda`, `qr_svg` | Paquetes activos y configuración |

Variables nuevas de la lista blanca (`03` §6.1): `evento.fecha_larga`, `evento.anio`, `remitente.area`, `remitente.ciudad`, `remitente.whatsapp`, `remitente.telefono_fijo`, `documento.fecha_emision_larga`, `stand.precio_m2`.

## 6. Qué layout usa cada tipo

| Tipo de plantilla | Layout |
|---|---|
| Constancia, propuesta, contrato | `membrete` |
| Invitación (correo de texto plano) y nutrición | Ninguno: son texto plano |
| «Invitación comercial» de una hoja | `invitacion`, **no conectada** hasta aprobar la propuesta M-05 (`06` §4): hoy el alcance no incluye ese documento |

## 7. Reglas de renderizado (comprobadas en pruebas)

1. WeasyPrint se fija a una versión exacta. Desde la 68 el `url_fetcher` es una **clase** (`URLFetcher`); `design/render_test.py` define `SafeFetcher`, que solo deja leer archivos dentro de `templates/layouts/expoinco/` y bloquea la red.
2. El color de los iconos se pasa explícito (`icon('mail', '#F7C95A')`): en WeasyPrint `currentColor` no hereda el color del CSS.
3. El pie usa una tabla y no `grid`: con `grid` y enlaces flexibles las filas no se dibujaban.
4. Las listas y columnas usan bloques con márgenes en lugar de `flex` con `gap`, para que las alturas sean estables.
5. Debe resultar **una sola página** en Carta y A4. Si el cuerpo es demasiado largo, el documento se rechaza con el error `DocumentoNoCabe` (no se corta ni pasa a una segunda hoja). Se miden las **líneas de texto** (`margen_libre_px` en `design/render_test.py`), porque la hoja comprime los bloques y ocultaría el desborde; la prueba incluye un cuerpo demasiado largo que debe ser rechazado.
6. Las fuentes se incrustan en el PDF; el PDF no necesita internet.

## 8. Diferencias intencionales con el HTML original

- Los paquetes, sus precios y beneficios y el precio por m² vienen **de los datos**, no del texto fijo.
- Se quitó del texto «Puente directo hacia EE. UU.» la frase «(20 % de descuento con el Paquete Diamante)»: el descuento es un beneficio del paquete y se muestra en la lista de beneficios.
- Los beneficios son texto plano; el HTML original resaltaba frases con negrita dentro de los beneficios (no se conserva).
- Los textos de «Propuesta de valor», «Seguridad financiera» y la introducción se copiaron tal cual y son contenido provisional editable por el administrador.

## 9. Datos del HTML que no coinciden con el resto del proyecto

El HTML del dueño, el sitio publicado y las decisiones confirmadas no coinciden. **No se resolvió ninguno: son pendientes (P25 y P26).**

| Dato | HTML EXPOINCO | Sitio publicado | Decisión confirmada |
|---|---|---|---|
| Paquete Diamante | $3.800 USD; incluye stand de 3 × 3 m | $us 7.500; «Isla central de 36 m²» | El paquete incluye el stand y reemplaza su precio |
| Paquete Platino | $2.850 USD; sin stand en la lista | $us 4.500; «Stand de 18 m²» | Ídem |
| Paquete Oro | $1.800 USD; sin stand en la lista | $us 2.500; «Stand de 9 m²» | Ídem |
| Qué incluye el stand de $98/m² | Panelería, energía eléctrica, limpieza, seguridad y cenefa | Otra lista (estructura de aluminio, paneles, cenefa, spot LED, toma eléctrica, acreditaciones, catálogo) | Beneficios estándar editables |
| Contacto | WhatsApp +591 67344408; fijo +591 3 2101468; correo contacto@expoinmobiliariayconstruccion.com; oficina en Santa Cruz | Dos números de WhatsApp distintos y un correo Gmail | El administrador edita los datos |
| Fecha | Mes y año (abril de 2027) o rango | 21, 22 y 23 de abril de 2027 | 21, 22 y 23 de abril de 2027 (P20) |

## 10. Cómo cambiar el diseño

1. Pedir aprobación al dueño y registrar el cambio en `06`.
2. Modificar solo `templates/layouts/expoinco/` (no `design/EXPOINCO_PLANTILLA.html`).
3. Ejecutar `python design/render_test.py`: debe dar 1 página en Carta y A4 para cada layout y bloquear URLs externas.
4. Mirar los PNG de `design/samples/` y comparar con el HTML original.

## 11. Verificación realizada y límites

- `design/render_test.py` generó 4 PDF (membrete e invitación, Carta y A4): 1 página cada uno, tamaño exacto, fuentes incrustadas; un cuerpo demasiado largo fue rechazado y una URL externa fue bloqueada.
- Se compararon los PNG con el diseño del HTML a simple vista: **no se hizo una comparación píxel a píxel con un navegador**, porque no había uno disponible.
- Los datos de las muestras son de ejemplo; los precios usados son los del HTML original solo para comparar el diseño.
