# Objetivos y alcance

## Plataforma Comercial EMC · Expo Inmobiliaria y Construcción EMC El Alto 2027

**Cliente:** EMC Producciones · **Versión:** 1.3 · **Fecha:** 1 de diciembre de 2026
**Validador funcional:** administrador de EMC

---

## 0. Mapa del paquete

| Archivo | Contenido |
|---|---|
| `README.md` | Índice y orden de lectura |
| `AGENTS.md` | Reglas de trabajo para la IA que desarrolla |
| `docs/01-objetivos-y-alcances.md` | Problema, objetivos, alcance y datos de negocio |
| `docs/02-arquitectura.md` | Componentes, reparto API / n8n, secuencia crítica, bloqueo atómico, repositorio |
| `docs/03-especificacion-de-paneles.md` | Pantallas, campos y botones; anexo de plantillas de ejemplo |
| `docs/04-modelo-de-datos.md` | Modelo de datos, estados, permisos, API (incluida la interna de n8n), router de IA, seguridad |
| `docs/05-flujos-por-rol.md` | Qué hace cada rol, paso a paso |
| `docs/06-flujos-de-automatizacion.md` | Flujos AF-xx, workflows de n8n, agentes de IA, criterios de aceptación |
| `docs/07-diseno-de-plantillas.md` | Diseño EXPOINCO, variables, bloques y reglas de render PDF |
| `docs/08-entornos-y-despliegue.md` | Local, Render, Neon, Northflank (n8n), R2, Hostinger, variables |
| `docs/09-plan-de-desarrollo.md` | Stack definitivo y plan por fases |
| `design/`, `templates/` | HTML de diseño original, prueba de render y layouts EXPOINCO |

**Regla de lectura:** nunca inventar un dato de negocio; si falta, se pregunta antes de codificar.

---

## 1. Contexto

EMC Producciones organiza la **Expo Inmobiliaria y Construcción EMC El Alto 2027** (**21, 22 y 23 de abril de 2027**). Vende stands interiores y espacios exteriores a urbanizaciones, desarrolladoras, constructoras, bancos, proveedores, fabricantes y distribuidores de maquinaria pesada, importadoras y emprendedores de Bolivia, Perú, Brasil y Argentina.

**Situación actual**

- Sitio informativo en Astro (https://www.expoinmobiliariayconstruccion.com/, Hostinger) con plano de 52 stands, tarifas, tres paquetes (Oro, Platino, Diamante) y botones de WhatsApp a números fijos.
- Base inicial de 5 empresas en Excel.
- Plantillas de contratos, propuestas, invitaciones y fichas de stands.
- Equipo: 1 administrador, 4 ejecutivos de ventas y Presidencia con visión global.

**No existe:** base de datos central, panel, CRM, control de inventario, reservas, automatización de comunicaciones, chat, reportes ni formulario previo a la reserva.

## 2. Problema

Todo el proceso comercial es manual. Consecuencias: tareas repetitivas, sin trazabilidad, empresas duplicadas entre ejecutivos, riesgo de vender dos veces el mismo stand, consultas sin respuesta fuera de horario y Presidencia sin datos. Con un equipo pequeño y 52 espacios, el proceso manual no garantiza el **100% de ocupación** antes de abril de 2027.

## 3. Objetivos

**General.** Plataforma web de gestión comercial y reservas con automatizaciones (n8n) y agentes de IA acotados, con control humano en todo lo que compromete a EMC.

**Específicos**

1. Centralizar empresas, contactos, oportunidades e historial.
2. Controlar los 52 stands en tiempo real, con bloqueo temporal de 30 minutos y liberación automática.
3. Registrar solicitudes web con formulario obligatorio y asignar ejecutivo de forma equitativa.
4. Generar constancias, propuestas, invitaciones comerciales y contratos (borrador) desde plantillas, con aprobación humana donde corresponda.
5. Enviar invitaciones de texto plano por lotes desde el correo de la empresa, protegiendo su reputación.
6. Derivar al cliente al WhatsApp del ejecutivo asignado (enlaces `wa.me`, sin API de WhatsApp).
7. Atender consultas 24/7 por chat web (preguntas frecuentes + agente de IA acotado).
8. Dar al administrador control total y a Presidencia una vista de solo lectura.

**Indicadores de éxito**

| Indicador | Meta |
|---|---|
| Ocupación (reservado + vendido) | 52 de 52 stands antes del evento |
| Doble reserva de un stand | 0 casos |
| Primer contacto del ejecutivo a un lead nuevo | Dentro de 4 horas laborales |
| Oportunidades sin actividad por más de 7 días | Visibles y con alerta |
| Invitaciones sin bloqueo de la cuenta de correo | 100% |
| Constancias y propuestas generadas sin editar un PDF a mano | 100% |

## 4. Alcance

**Incluido**

- Sitio público conectado a la API: plano con disponibilidad, formulario de solicitud, bloqueo temporal, chat flotante y botón de WhatsApp.
- Paneles de administrador, ejecutivo y Presidencia (solo lectura).
- CRM: empresas, contactos, oportunidades, importación de Excel, duplicados, asignación equitativa.
- Inventario: stands, zonas y paquetes; reservas, ventas y venta directa del administrador.
- Documentos PDF (constancia, propuesta, invitación comercial, contrato borrador) con diseño EXPOINCO.
- Correo (campañas por lotes, transaccional, avisos) enviado por **n8n**; lista de exclusión.
- Agentes de IA con router de tres proveedores: Atención, Prospección (extracción), Contenido y Difusión.
- Reportes con exportación CSV, alertas, comunicados, auditoría y respaldos.

**Excluido**

Facturación electrónica, pasarela de pagos, firma digital, integración contable, publicidad pagada, app móvil nativa, llamadas automáticas con IA, automatización total sin revisión humana, WhatsApp Cloud API, scraping masivo de empresas, plantillas propias de ejecutivos, editor HTML/CSS de layouts, exportación de reportes a PDF, redacción de resúmenes con IA, liberación automática de reservas inactivas.

## 5. Datos de negocio

| Tema | Dato |
|---|---|
| Inventario | 52 stands: 36 interiores y 16 exteriores; todos de 9 m² (3×3 m); zonas Este, Oeste, Norte, Sur |
| Precio base | $us 98 por m² → $us 882 por stand; moneda y precio editables en Configuración |
| Beneficios del stand | Lista estándar editable por el administrador (Configuración) |
| Paquetes | Oro (1 stand), Platino (2 stands), Diamante (4 stands); precio y beneficios propios; válidos para interiores y exteriores. **El precio del paquete no se suma al de los stands: los incluye y reemplaza su precio** (`04` §1.8). Un stand puede venderse sin paquete |
| Estados del stand | Disponible, Bloqueado temporal, Reservado, Vendido |
| Bloqueo | Inicia al confirmar el formulario; 30 minutos (configurable); al pasar a Reservado el conteo se detiene |
| Máximo por solicitud | 4 stands (configurable; nunca menor que la mayor cantidad de stands de un paquete activo) |
| Roles | Administrador (uno o más), Ejecutivo (4), Presidencia (solo lectura); clientes sin cuenta |
| Reparto | Equidad numérica entre ejecutivos activos; el administrador puede reasignar |
| Cartera | Cada ejecutivo ve solo la suya; administrador y Presidencia ven todo |
| Duplicados | Se detectan; decide el administrador; se guarda el origen de cada empresa |
| Datos legales | NIT y datos legales los registra el administrador en Configuración |
| Correo | Todos los envíos salen del buzón SMTP de la empresa que registra el administrador; los datos del ejecutivo van en el cuerpo o en el PDF |
| Invitaciones | Texto plano, sin adjuntos, automáticas por lotes |
| PDF | Constancia (automática), propuesta (con revisión según ajuste), invitación comercial, contrato (siempre con aprobación humana) |
| IA | Gemini, Groq y OpenRouter en planes gratuitos en pruebas; luego motores de pago |
| Constancia | Documento descargable tras el formulario; no es venta confirmada |
| Punto de partida | Evento 21, 22 y 23 de abril de 2027; 5 empresas base; 4 ejecutivos; stands ya vendidos se registran por venta directa |
