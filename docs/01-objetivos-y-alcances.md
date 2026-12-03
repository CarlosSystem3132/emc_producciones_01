# Objetivos y alcance

## Plataforma Comercial EMC · Expo Inmobiliaria y Construcción EMC El Alto 2027

**Cliente:** EMC Producciones · **Versión:** 1.4 · **Fecha:** 3 de diciembre de 2026

---

## 0. Mapa del paquete

| Archivo | Contenido |
|---|---|
| `README.md` | Índice |
| `AGENTS.md` | Reglas para la IA que desarrolla |
| `docs/01` | Alcance y datos de negocio |
| `docs/02` | Arquitectura, reparto API / n8n, bloqueo atómico |
| `docs/03` | Pantallas, campos y botones |
| `docs/04` | Modelo de datos, estados, permisos, API |
| `docs/05` | Flujos por rol |
| `docs/06` | Flujos automáticos, n8n, chat con IA |
| `docs/07` | Diseño EXPOINCO, variables y bloques de plantillas |
| `docs/08` | Entornos y despliegue |
| `docs/09` | Stack definitivo y fases |

Si falta un dato de negocio, no se inventa: se pregunta.

---

## 1. Contexto

EMC Producciones organiza la **Expo Inmobiliaria y Construcción EMC El Alto 2027** (**21, 22 y 23 de abril de 2027**) y vende stands a urbanizaciones, inmobiliarias, constructoras, bancos, proveedores, fabricantes y distribuidores de maquinaria pesada, importadoras y emprendedores de Bolivia, Perú, Brasil y Argentina.

**Ya existe:** sitio Astro (Hostinger) con plano de 52 stands (cada uno con precio y beneficios básicos), tres paquetes (Oro, Platino, Diamante) con precio y beneficios, y botón flotante de WhatsApp. Base inicial de 5 empresas en Excel. Equipo: 1 administrador, 4 ejecutivos.

**No existe:** base de datos, panel, CRM, inventario real, reservas, automatización de correo, chat ni reportes.

**Problema:** el proceso es manual, sin trazabilidad, con riesgo de duplicar empresas y de vender dos veces un stand. Meta: **100% de ocupación** antes de abril de 2027.

## 2. Objetivos

1. Centralizar empresas, contactos, seguimiento e historial.
2. Controlar los 52 stands en tiempo real, con bloqueo temporal de 30 minutos.
3. Captar solicitudes web con un formulario corto y asignar ejecutivo de forma equitativa.
4. Generar constancias, propuestas, invitaciones comerciales y contratos desde plantillas aprobadas por el administrador, y enviarlos por el correo de EMC.
5. Enviar invitaciones de texto plano, automáticas o manuales según configuración.
6. Derivar al cliente al WhatsApp del ejecutivo (`wa.me`).
7. Atender consultas 24/7 por chat (preguntas frecuentes + IA).
8. Dar al administrador control total.

| Indicador | Meta |
|---|---|
| Ocupación (reservado + vendido) | 52 de 52 antes del evento |
| Doble reserva de un stand | 0 |
| Primer contacto a un lead nuevo | ≤ 4 horas laborales |
| Oportunidades sin actividad > 7 días | Visibles con alerta |
| Invitaciones sin bloqueo del correo | 100% |

## 3. Alcance

**Incluido**

- Sitio público conectado a la API, **sin reconstruirlo**: plano, paquetes, formulario corto, chat y WhatsApp.
- Paneles de administrador y ejecutivo, **responsive** y con ventanas flotantes.
- Administración de stands y paquetes desde el panel; el sitio los lee de la API.
- CRM: empresas, contactos, seguimiento por etapas, importación de Excel, duplicados, asignación equitativa.
- Reservas, ventas y venta directa del administrador.
- Documentos PDF con diseño EXPOINCO; correo enviado por n8n desde el correo de EMC.
- Chat con preguntas frecuentes y un único agente de IA (Atención).
- Reportes con exportación CSV, alertas, auditoría y respaldos.

**Excluido**

Facturación electrónica, pasarela de pagos, firma digital, integración contable, publicidad pagada, app móvil, llamadas con IA, WhatsApp Cloud API, scraping y prospección asistida por IA, agentes de IA distintos de Atención, campañas segmentadas, seguimiento N2, resumen semanal, comunicados, aprobación documento por documento, envío de documentos por WhatsApp, plantillas propias de ejecutivos, editor HTML/CSS de layouts, reportes en PDF, liberación automática de reservas.

## 4. Datos de negocio

| Tema | Dato |
|---|---|
| Inventario | 52 stands: 36 interiores y 16 exteriores; 9 m² (3×3 m); zonas Este, Oeste, Norte, Sur |
| Precio | Cada stand tiene su precio; base $us 98/m² → $us 882; moneda y precios editables por el administrador |
| Beneficios básicos | Lista estándar que incluye todo stand (editable en Configuración) |
| Paquetes | Oro, Platino, Diamante: **individuales**, uno por stand, sin fusionar stands; cada uno con precio y beneficios propios; interior, exterior o ambos. El paquete incluye el stand y **reemplaza su precio** (nunca se suman) |
| Opciones del cliente | Stand con su paquete básico, o stand con un paquete (Oro, Platino o Diamante) |
| Estados en el sitio | Disponible, Reservado, Vendido |
| Estados en paneles | Disponible, Bloqueado temporal, Reservado, Vendido (+ Inhabilitado) |
| Bloqueo | Inicia al enviar el formulario; 30 minutos (configurable); al pasar a Reservado se detiene |
| Máximo por solicitud | 3 stands (configurable) |
| Formulario web | Empresa, correo, rubro, país y WhatsApp; el ejecutivo completa el resto |
| Roles | Administrador (uno o más), Ejecutivo (4); clientes sin cuenta |
| Reparto | Equidad numérica entre ejecutivos activos; el administrador reasigna |
| Cartera | Cada ejecutivo ve solo la suya; administrador ve todo |
| Plantillas | El administrador las edita y publica; publicada = aprobada y todos los ejecutivos la usan sin aprobación |
| Descuentos | El ejecutivo aplica hasta el tope configurado; sobre el tope, solo el administrador |
| Correo | Todo envío sale del correo de EMC (SMTP de Hostinger) por n8n; nunca se abre el correo del ejecutivo |
| Invitaciones | Texto plano, sin adjuntos; automáticas o manuales según Configuración |
| Datos legales | NIT y datos legales los registra el administrador |
| Evento | 21, 22 y 23 de abril de 2027 |
