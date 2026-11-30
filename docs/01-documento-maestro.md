# Documento Maestro — Plataforma Comercial Inteligente
## Expo Inmobiliaria y Construcción EMC El Alto 2027

**Cliente:** EMC Producciones · **Versión:** 1.1 · **Fecha:** 29 de noviembre de 2026
**Responsable técnico:** desarrollador responsable (implementación delegada mayormente a una IA, con revisión y validación humana) · **Validador funcional:** administrador de EMC

---

## 0. Cómo usar este paquete

| Archivo | Contenido | Quién lo usa |
|---|---|---|
| `README.md` | Índice y orden de lectura | Todos |
| `00-analisis-de-viabilidad.md` | Veredicto, problemas, soluciones y mejoras propuestas | Dueño del proyecto |
| `01-documento-maestro.md` | Problema, objetivos, alcance, solución, plan, riesgos, pendientes | Todos |
| `02-arquitectura-y-modelo-de-datos.md` | Arquitectura, modelo de datos, API, seguridad, despliegue, datos iniciales | Desarrollador / IA |
| `03-especificacion-de-paneles.md` | Cada pantalla, campo y botón de los paneles y del sitio público | Desarrollador / IA / validador |
| `04-flujos-por-rol.md` | Qué hace cada rol paso a paso | Validador / capacitación / IA |
| `05-flujos-de-automatizacion.md` | Trabajos automáticos, agentes de IA, reglas y fallos | Desarrollador / IA |
| `06-registro-de-decisiones.md` | Decisiones confirmadas, recortes (detalle y razón), correcciones y propuestas | Dueño del proyecto / IA |
| `07-entornos-de-prueba-gratuitos.md` | Alternativas gratuitas para probar el backend | Desarrollador |
| `08-diseno-de-plantillas.md` | Diseño visual EXPOINCO de las plantillas PDF, contexto de datos y reglas de render | Desarrollador / IA |
| `design/` y `templates/` | HTML de diseño original, prueba de render con muestras, y layouts listos (`templates/layouts/expoinco/`) | Desarrollador / IA |
| `skills/` | `AGENTS.md` y skills para delegar el desarrollo a una IA | Desarrollador / IA |

**Regla de lectura para una IA que desarrolle:** leer primero `skills/AGENTS.md` y `skills/emc-delegation-playbook/SKILL.md`. Nunca inventar un dato de negocio: si falta, está listado en la sección 15 o se pregunta.

---

## 1. Contexto

EMC Producciones organiza la **Expo Inmobiliaria y Construcción EMC El Alto 2027** (**20 de abril de 2027** según EMC; el sitio publicado indica los días 21, 22 y 23 de abril, pendiente P20). Se venden stands interiores y espacios exteriores a urbanizaciones, desarrolladoras inmobiliarias, constructoras, bancos, proveedores, fabricantes y distribuidores de maquinaria pesada, importadoras y emprendedores, con interés en el eje troncal de Bolivia y en el mercado de Perú, Brasil y Argentina.

**Situación actual**

- Sitio web informativo estático en Astro (https://www.expoinmobiliariayconstruccion.com/, alojado en Hostinger; el desarrollador tiene el código y el acceso al dominio), con plano interactivo de 52 stands, tarifas, tres paquetes (Oro, Platino, Diamante) y botones de WhatsApp que apuntan a números fijos, no a un ejecutivo asignado.
- Base inicial de 5 empresas en Excel (razón social, rubro, nombre del contacto, cargo, correo, WhatsApp, teléfono, ciudad).
- Plantillas de contratos, propuestas, invitaciones y fichas de stands.
- Equipo: 1 administrador y 4 ejecutivos de ventas; Presidencia con visión global.
- Infraestructura: solo Hostinger (plan actual del sitio, hosting estático; ver P10). No hay servidor para el backend; las alternativas gratuitas de prueba están en `07-entornos-de-prueba-gratuitos.md`.

**No existe:** base de datos central, panel administrativo, CRM, control real de inventario, sistema de reservas, automatización de comunicaciones, chat inteligente, reportes, gestión de ejecutivos, carga de cartera por ejecutivo, ni formulario de registro previo a la reserva.

---

## 2. Problema

Todo el proceso comercial es manual y depende de personas:

- El administrador investiga empresas, las registra en Excel, define stands, precios y paquetes, reparte la base, responde consultas y deriva clientes a los ejecutivos.
- Los ejecutivos preparan a mano invitaciones, propuestas en PDF y contratos personalizados, envían correos y WhatsApp, hacen seguimiento y registran ventas.

**Consecuencias**

| Consecuencia | Efecto en la meta |
|---|---|
| Pérdida de tiempo en tareas repetitivas | Menos empresas contactadas por semana |
| Sin trazabilidad (quién contactó, cuándo, qué se ofreció) | Seguimiento perdido, reclamos internos |
| Duplicidad de empresas y de contactos | Dos ejecutivos escribiendo a la misma empresa |
| Sin inventario real | Riesgo de vender dos veces el mismo stand |
| Cliente sin respuesta fuera de horario | Oportunidades que se enfrían |
| Sin visión global para Presidencia | Decisiones sin datos |

**Problema central:** con un equipo pequeño y un inventario de 52 espacios, el proceso manual no garantiza llegar al **100% de ocupación** antes de abril de 2027.

---

## 3. Objetivos

**General.** Implementar una plataforma web de gestión comercial y reservas, integrada con agentes de IA asistidos, que automatice la captación, atención, seguimiento, reserva y venta de stands, con control humano en todo lo que compromete a EMC.

**Específicos**

1. Centralizar empresas, contactos, oportunidades e historial en una base única.
2. Controlar el inventario de 52 stands en tiempo real, con bloqueo temporal de 30 minutos y liberación automática.
3. Registrar solicitudes web con formulario obligatorio y asignar ejecutivo de forma equitativa.
4. Generar constancias, propuestas y contratos (borrador) desde plantillas, con aprobación humana donde corresponda.
5. Enviar invitaciones de texto plano por lotes desde el correo de la empresa, protegiendo su reputación.
6. Derivar al cliente al WhatsApp del ejecutivo asignado, sin API de WhatsApp.
7. Atender consultas 24/7 por chat web con preguntas frecuentes y un agente de IA acotado.
8. Dar al administrador control de ejecutivos, reglas, plantillas y agentes; y a Presidencia una vista de solo lectura.
9. Reducir duplicidad, pérdida de seguimiento y sobreventa.

**Indicadores de éxito** (metas propuestas; el administrador las confirma)

| Indicador | Meta propuesta |
|---|---|
| Ocupación (reservado + vendido) | 52 de 52 stands antes del evento |
| Doble reserva de un stand | 0 casos |
| Lead nuevo con primer contacto del ejecutivo | Dentro de 4 horas laborales |
| Oportunidades sin actividad por más de 7 días | Visibles y con alerta; objetivo de cero ignoradas |
| Invitaciones enviadas sin bloqueo de la cuenta de correo | 100% |
| Documentos generados sin editar un PDF a mano | Constancia y propuesta |

---

## 4. Alcance

**Incluido:** sitio público existente conectado a la API; plano interactivo con disponibilidad; formulario de solicitud; bloqueo temporal; chat flotante; panel de administrador; panel de ejecutivo; panel de Presidencia (solo lectura); base de datos central; CRM; gestión de empresas, contactos, stands, zonas y paquetes; registro de ventas desde el panel del administrador (incluida la venta directa de stands ya vendidos); importación de Excel; duplicados; asignación equitativa; plantillas y documentos PDF; envío por correo; enlaces de WhatsApp (wa.me); agentes de IA con router de tres proveedores (Atención, Prospección por extracción, Contenido y Difusión); reportes con exportación CSV; alertas; comunicados; auditoría; respaldos.

**Excluido inicialmente:** facturación electrónica, pasarela de pagos, firma digital, integración contable, publicidad pagada, aplicación móvil nativa, llamadas automáticas con IA, automatización total sin revisión humana, WhatsApp Cloud API, búsqueda automática masiva de empresas (scraping), medición de aperturas de correo, plan estratégico redactado por IA (el resumen semanal se calcula por SQL), búsqueda de empresas con IA y fuentes web, notificaciones push web y Telegram, lectura de rebotes, reportes programados por correo, integraciones n8n y webhooks, plantillas propias de ejecutivos, editor HTML/CSS de layouts y exportación de reportes a PDF. El detalle y el motivo de cada recorte están en `06-registro-de-decisiones.md`.

---

## 5. Datos de negocio confirmados

| Tema | Dato |
|---|---|
| Inventario | 52 stands: 36 interiores y 16 exteriores; todos de 9 m² (3×3 m); zonas Este, Oeste, Norte, Sur |
| Precio base del stand | $us 98 por m² → $us 882 por stand de 9 m²; moneda: dólares ($us), modificable por el administrador en Configuración |
| Beneficios del stand | Todo stand incluye beneficios estándar (lista editable por el administrador; contenido inicial publicado en `02`, anexo A) |
| Paquetes | Oro, Platino y Diamante; cada uno con precio y beneficios propios. **El precio del paquete no se suma al del stand**: el paquete incluye el stand elegido más los beneficios del paquete y reemplaza el precio del stand. Un stand puede venderse sin paquete (beneficios estándar). Válidos para interiores y exteriores |
| Diseño de documentos | Todas las plantillas PDF usan el diseño del HTML EXPOINCO entregado por el dueño (`08`; referencia `design/EXPOINCO_PLANTILLA.html`) |
| Datos legales | La empresa cuenta con todos sus registros legales; el NIT y demás datos legales los registra y modifica el administrador en Configuración |
| Punto de partida | Evento el 20 de abril de 2027 (según EMC; conciliar con el sitio, P20); base inicial de 5 empresas; 4 ejecutivos activos; los stands ya vendidos los registra el administrador desde el panel (venta directa) |
| Exteriores | Se venden también (maquinaria pesada) y admiten paquetes |
| Estados del stand | Disponible, Bloqueado temporal, Reservado, Vendido |
| Bloqueo | Se activa al confirmar el formulario; dura 30 minutos (configurable); al pasar a Reservado el conteo se detiene |
| Roles | Administrador (uno o más), Ejecutivo (4), Presidencia (solo lectura). Clientes sin cuenta |
| Reparto | Equidad numérica entre ejecutivos activos; el administrador puede reasignar |
| Propiedad de cartera | Cada ejecutivo ve solo la suya; el administrador y Presidencia ven todo |
| Duplicados | Se detectan; decide el administrador; se guarda el origen de cada empresa |
| Mercado | Bolivia (9 departamentos), Perú, Brasil, Argentina; español, inglés después |
| Rubros base | Constructoras, inmobiliarias, bancos, proveedores, fabricantes y distribuidores de maquinaria pesada, importadoras, emprendedores |
| Correo | Todos los envíos desde el correo que el administrador registra; datos del ejecutivo dentro del cuerpo o del PDF |
| Invitaciones | Texto plano, sin adjuntos, automáticas por lotes |
| PDF (constancia, propuesta, contrato) | Por solicitud o interés; contratos siempre con aprobación humana |
| IA en pruebas | Gemini, Groq y OpenRouter en planes gratuitos; luego motores de pago |
| Constancia de solicitud | Documento descargable tras el formulario; no es venta confirmada |

---

## 6. Solución

### 6.1 Visión

Una **API central** (FastAPI + PostgreSQL) que concentra reglas, datos y agentes, con tres paneles (Administrador, Ejecutivo, Presidencia) y el sitio público actual conectado a ella. Un **worker** ejecuta tareas programadas (barrido de bloqueos, lotes de invitaciones, alertas). Un **router de IA** reparte las consultas entre Gemini, Groq y OpenRouter con respaldo en cascada.

### 6.2 Principios de diseño

1. **El LLM propone y el backend decide.** Precios, disponibilidad, estados y permisos solo los determina el código.
2. **Humano en lo que compromete a EMC.** Contratos siempre aprobados; propuestas con revisión; invitaciones automáticas porque son de bajo riesgo (texto plano, sin adjuntos).
3. **Correctitud antes que automatización.** El bloqueo de 30 minutos se calcula con una marca de tiempo, no con un cron.
4. **Degradación elegante.** Si la IA o un proveedor falla, el sistema sigue funcionando con reglas y preguntas frecuentes.
5. **Trazabilidad total.** Toda acción importante queda en auditoría y toda ejecución de IA en un registro.
6. **Menos piezas.** Un solo backend, una sola base de datos, sin Redis ni n8n.

### 6.3 Cambios respecto de la solicitud original (todos recomendados y aceptados)

| Solicitud original | Solución adoptada | Motivo |
|---|---|---|
| 5 agentes de IA | 2 agentes con LLM (Atención y Asistente de Prospección) + Contenido (plantillas, IA opcional) + Difusión (sin IA); la Estrategia pasa a un resumen semanal calculado por SQL (recorte R1) | Usar IA solo donde aporta |
| Agente que busca empresas en web, Maps y redes | Asistente que importa y extrae empresas de textos o enlaces que pega el administrador, con verificación literal de la fuente; «Sugerir con fuentes» se retiró (R2) | Sin presupuesto; el scraping se bloquea y viola términos |
| n8n como orquestador | Worker propio con cola en PostgreSQL; n8n retirado de la v1 (R5) | Una pieza menos, depuración en un lugar |
| WhatsApp Cloud API | Formulario previo y redirección a `wa.me` del ejecutivo asignado | Sin verificación de Meta ni plantillas aprobadas |
| Registrar aperturas de correo | Eliminado | Texto plano sin píxel; coherencia anti-spam |
| Asignación por rubro/zona | Solo equidad en la v1; las reglas por rubro o zona quedan fuera (R6) | Se eligió equidad |
| Aviso por WhatsApp al ejecutivo | Panel + correo | Requería la API descartada; push web y Telegram retirados (R3) |

### 6.4 Agentes y módulos (resumen; detalle en el archivo 05)

| Módulo | Naturaleza | ¿LLM? | Modo por defecto |
|---|---|---|---|
| Atención (chat web) | Agente conversacional con herramientas | Sí | Automático |
| Asistente de Prospección | Importar y extraer de texto o enlaces | Sí | Con aprobación (siempre) |
| Contenido | Motor de plantillas y PDF | Opcional (una frase) | Constancia automática; propuesta con revisión; contrato siempre con aprobación |
| Difusión | Planificador de envíos | No | Invitaciones automáticas; PDFs bajo solicitud |

### 6.5 Reglas de negocio críticas (detalle técnico en el archivo 02)

- **Estados del stand:** Disponible → Bloqueado temporal → Reservado → Vendido, con las transiciones permitidas definidas y auditadas.
- **Bloqueo atómico:** una sola sentencia condicional evita que dos clientes tomen el mismo stand.
- **Asignación equitativa:** al ejecutivo activo con menos oportunidades abiertas.
- **Duplicados:** nunca se fusionan solos; los dudosos van a una cola del administrador.
- **Permisos:** el ejecutivo nunca ve clientes, leads, reservas, ventas ni reportes de otro ejecutivo.
- **Reservado sin plazo automático:** solo alerta de inactividad; la liberación es manual.
- **Precio y paquete:** el stand tiene precio propio (área × precio por m²) y beneficios estándar; el paquete tiene precio y beneficios propios, incluye el stand elegido y **reemplaza** su precio (no se suman). Regla completa en `02` §4.8.
- **Venta directa:** solo el administrador puede pasar un stand de Disponible a Vendido (stands ya vendidos fuera del flujo web); crea empresa o la reutiliza, lead en etapa Vendido y reserva vendida, con auditoría.

---

## 7. Stack tecnológico

| Capa | Elección |
|---|---|
| Sitio y paneles | Astro + TypeScript + Tailwind; islas Preact o React |
| Backend | Python 3.12, FastAPI, Pydantic v2 |
| Datos | PostgreSQL 16, SQLAlchemy 2.0 async, Alembic; extensiones `pg_trgm`, `unaccent` |
| Autenticación | JWT corto + refresh rotativo en cookie httpOnly; Argon2id |
| Tareas | Cola en PostgreSQL (procrastinate o tabla `jobs`) + planificador periódico |
| IA | Router propio o LiteLLM sobre Gemini, Groq y OpenRouter |
| PDF y plantillas | Jinja2 (sandbox) + WeasyPrint |
| Correo | Gmail API o SMTP; Mailpit en local |
| Teléfonos | `phonenumbers` |
| Protección pública | Cloudflare Turnstile, honeypot, límite de tasa |
| Archivos | Almacenamiento compatible S3 (Cloudflare R2, Backblaze B2 o MinIO) |
| Calidad | pytest, httpx, Ruff, mypy, pre-commit, GitHub Actions |
| Observabilidad | structlog JSON, Sentry, monitoreo de uptime |
| Contenedores | Docker y Docker Compose |

---

## 8. Correo, WhatsApp y documentos (resumen)

**Correo.** En producción: Google Workspace con el dominio de EMC y un buzón dedicado a envíos (por ejemplo `invitaciones@dominio`), con SPF, DKIM y DMARC. En pruebas: una cuenta Gmail gratuita. Rampa de calentamiento propuesta: 15/día los días 1–3, 30 los días 4–7, 50 la semana 2, 80 desde la semana 3; techo sugerido 100–120/día. Reply-To hacia el correo del ejecutivo (P4). Los límites de cada proveedor son aproximados y deben verificarse. El buzón de envío aún no existe (P22): el administrador lo crea con acceso al DNS del dominio en Hostinger.

**WhatsApp.** El botón del sitio abre un formulario corto; la API registra el lead, asigna ejecutivo y devuelve un enlace `wa.me` con mensaje prellenado y código de referencia. El sistema no ve la conversación: el ejecutivo registra su actividad con un clic.

**Documentos.** Layouts versionados en el repositorio con tema editable por el administrador (logo, colores, encabezado y pie) más bloques de contenido; solo el administrador edita plantillas y los ejecutivos agregan texto adicional en cada documento. Tipos: constancia de solicitud (automática), invitación (texto plano), propuesta (PDF con revisión), contrato (PDF borrador, siempre aprobación humana), nutrición (texto). Los ejemplos de plantillas están en `03-especificacion-de-paneles.md`, anexo.

---

## 9. Infraestructura y costos

| Entorno | Dónde | Costo |
|---|---|---|
| Desarrollo | Docker Compose local | Cero |
| Pruebas con administrador y ejecutivos | Opciones gratuitas evaluadas en `07-entornos-de-prueba-gratuitos.md` (PC local con túnel, Oracle Always Free, Render gratuito solo para demos) | Cero (condiciones verificadas el 29-nov-2026; revisar antes de usar) |
| Producción | VPS pequeño (propuesta 2 vCPU y 4 GB) con Docker Compose y Caddy | Por definir con cotización |
| Correo producción | Google Workspace, un buzón de envío | Por usuario al mes (verificar precio) |
| LLM producción | Motor de pago según consumo medido en pruebas | Por definir (P16) |
| Respaldos | `pg_dump` diario cifrado a almacenamiento externo | Cero o mínimo |

Hostinger se mantiene para el sitio estático y, si lo soporta, los paneles estáticos (P10).

---

## 10. Plan de desarrollo por fases

Semana 1 = 30 de noviembre de 2026. **Todo el alcance debe quedar funcional**; las fases definen el orden de entrega. La salida a producción se adelanta a la semana 7 porque cada semana sin flujo público es inventario sin vender.

| Fase | Semanas | Entregables | Criterio de salida |
|---|---|---|---|
| 0. Fundamentos | S1 (30 nov–6 dic) | Pendientes cerrados, Excel y plantillas recibidos, revisión del código Astro y del plano, monorepo, Compose, CI, `AGENTS.md` y skills, esquema inicial, autenticación y roles | Login por rol; migraciones en CI; decisiones aprobadas |
| 1. Núcleo comercial | S2–S4 (7–27 dic) | Usuarios y ejecutivos, ajustes, zonas, stands y paquetes, regla de precio stand/paquete, máquina de estados con bloqueo atómico y barrido, venta directa del administrador, empresas y contactos, importación Excel con duplicados, asignación equitativa, auditoría | 100 intentos simultáneos sobre un stand dan 1 éxito; pruebas de permisos entre ejecutivos pasan; 5 empresas importadas |
| 2. Flujo público y panel del ejecutivo | S5–S7 (28 dic–17 ene) | Plano conectado, formulario y bloqueo, constancia PDF, flujo WhatsApp, avisos, panel del ejecutivo, panel administrador básico, chat con preguntas frecuentes | **Salida a producción** y un cliente de prueba completa el flujo |
| 3. Documentos y difusión | S8–S10 (18 ene–7 feb) | Plantillas con el layout EXPOINCO (`08`), Contenido con aprobación, propuestas y contratos borrador, envío por correo y enlaces `wa.me`, campañas por lotes, lista de exclusión, nutrición, comunicados | Invitación a las 5 empresas de la base sin incidentes; contrato borrador aprobado |
| 4. Agentes de IA | S11–S13 (8–28 feb) | Router, Atención con LLM, Asistente de Prospección (extracción), panel de agentes, registro de ejecuciones | Conjunto de evaluación revisado por el administrador; degradación sin LLM verificada |
| 5. Reportes y endurecimiento | S14–S15 (1–14 mar) | Dashboards, reportes con exportación CSV, resumen semanal, alertas, carga, seguridad, restauración de respaldo, paso a LLM de pago | Lista de seguridad cerrada; carga objetivo sostenida |
| 6. Aceptación | S16–S17 (15–28 mar) | Pruebas con el administrador y los 4 ejecutivos, capacitación, correcciones, congelamiento | Aceptación firmada |
| 7. Reserva | S18–S20 (29 mar–18 abr) | Sin entregables nuevos: correcciones, ensayo general y ventas en curso | Congelamiento hasta el evento (20 de abril) |

**Estimación de esfuerzo:** 600–900 horas de trabajo equivalente (a afinar al terminar la Fase 0). El código se delega mayormente a una IA; el desarrollador define las tareas, revisa, valida con pruebas y aprueba cada entrega (ver `skills/emc-delegation-playbook`). Hay 20,1 semanas entre el 30 de noviembre y el 20 de abril; el plan consume 17 y deja 3 de reserva.

**Regla de recorte si hay atraso:** (1) reportes avanzados solo en pantalla, sin exportar. Los demás recortes previstos originalmente (Estrategia con LLM, «Sugerir con fuentes», lectura de rebotes, push web y Telegram) ya están aplicados desde la versión 1.1 (ver `06`). Si hace falta recortar más, decide el administrador con el registro `06`. **Nunca se recorta:** bloqueo atómico, auditoría, permisos entre ejecutivos, lista de exclusión, respaldos.

---

## 11. Riesgos

| Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|
| Atraso por alcance y dependencia de una sola persona que revisa | Alta | Alto | Salida temprana, 3 semanas de reserva, regla de recorte, demostraciones semanales |
| Cuotas gratuitas de LLM insuficientes o cambiantes | Alta | Medio | Router, preguntas frecuentes primero, degradación |
| Bloqueo o spam en el correo de la empresa | Media | Alto | Buzón dedicado, rampa, texto plano, exclusión, freno automático |
| Doble reserva | Baja | Alto | UPDATE atómico, pruebas de concurrencia, auditoría |
| El LLM inventa datos o precios | Media | Alto | Herramientas deterministas, validación de salida |
| Servidor gratuito dormido en pruebas | Alta | Bajo | Expiración por marca de tiempo; no usar con clientes reales |
| Ejecutivos no registran actividad de WhatsApp | Alta | Medio | Registro de un clic, alertas, tablero de seguimiento |
| Incumplir normas de datos al contactar en frío | Media | Medio | Lista de exclusión, origen y fecha, revisión legal |
| Dependencia de una sola persona | Media | Alto | Documentación, skills, entorno reproducible |
| Plantillas existentes difíciles de replicar | Media | Medio | Recibirlas en la Fase 0 |
| Pérdida de datos | Baja | Alto | Respaldos cifrados y prueba de restauración |
| Stands bloqueados en cadena por usuarios malintencionados | Media | Alto | Turnstile y límites por IP y por correo; mejora M-02 propuesta en `00` |
| Fecha del evento sin conciliar (20 de abril según EMC; 21–23 en el sitio) | Media | Medio | Resolver P20 en la Fase 0 |
| Paquetes publicados con 18 y 36 m² frente a stands de 9 m² | Alta | Alto | Resolver P21 antes de la Fase 1; hasta entonces 1 paquete = 1 stand |

---

## 12. Cumplimiento y datos personales

- Se contacta en frío solo a empresas con datos públicos de contacto empresarial; se guarda origen y fecha de cada dato.
- Toda invitación incluye una vía de baja; «No contactar» bloquea a la empresa en todas las campañas de inmediato.
- Hay que validar con un asesor legal la política de datos para Bolivia y para Perú, Brasil y Argentina, que tienen normas propias.
- En pruebas no se envían datos personales reales a LLM de planes gratuitos; algunos pueden usarlos para mejorar sus modelos (revisar términos).

---

## 13. Criterios de aceptación globales

1. Dos clientes que intentan tomar el mismo stand a la vez: uno lo obtiene y el otro recibe un aviso claro.
2. Un stand bloqueado se libera solo a los 30 minutos y el cliente recibe un correo de nutrición.
3. Un ejecutivo no puede ver ni por la interfaz ni por la API datos de otro ejecutivo.
4. El formulario crea o actualiza la empresa, crea el lead, asigna ejecutivo, bloquea el stand y entrega la constancia en PDF.
5. El botón de WhatsApp registra al cliente y lo redirige al ejecutivo asignado.
6. Las invitaciones salen por lotes, sin duplicados, respetando la lista de exclusión y el tope diario.
7. Un contrato nunca se envía sin aprobación humana.
8. El chat responde preguntas frecuentes sin IA y degrada con elegancia si todos los proveedores fallan.
9. El administrador puede cambiar prompts, reglas y modos de los agentes desde el panel, con versiones.
10. Presidencia ve ocupación, ventas y avance sin poder modificar nada.
11. Existe un respaldo restaurado con éxito antes del lanzamiento.
12. Una línea con paquete se cotiza al precio del paquete (no se suma al del stand); sin paquete, al precio del stand.
13. El administrador registra una venta directa sobre un stand disponible y queda Vendido con su empresa y su ejecutivo; dos ventas directas simultáneas sobre el mismo stand producen una sola.

---

## 14. Glosario

| Término | Significado |
|---|---|
| Lead u oportunidad | Interés concreto de una empresa en uno o más stands, asignado a un ejecutivo |
| Prospecto | Empresa validada por el administrador, aún sin interés confirmado |
| Bloqueo temporal | Retención del stand por 30 minutos tras una solicitud web |
| Constancia | PDF de solicitud de reserva; no es venta confirmada |
| Nutrición | Correos automáticos de recontacto (bloqueo expirado, seguimiento) |
| Lista de exclusión | Correos, dominios o teléfonos a los que no se debe contactar |
| Router de IA | Capa que elige el proveedor de LLM y cambia al siguiente si falla |
| Snapshot | Copia del precio o datos al momento de ofrecer, para que no cambien después |
| Precio aplicado | Precio del paquete si el stand lleva paquete; si no, precio del stand (área × precio por m²). No se suman |
| Venta directa | Registro por el administrador de un stand ya vendido, sin pasar por el bloqueo ni la reserva del flujo web |

---

## 15. Supuestos de trabajo y pendientes

Mientras no se confirme lo contrario, el desarrollo usa los valores indicados. Las decisiones ya resueltas (moneda, suma de paquete, plantillas, worker, canales de aviso) están en `06-registro-de-decisiones.md`.

| ID | Pendiente | Supuesto de trabajo |
|---|---|---|
| P2 | ¿Se pueden unir stands contiguos (exteriores de maquinaria, paquetes de 18 y 36 m²)? Depende de P21 | No en la v1; el modelo no lo impide |
| P3 | Estado administrativo «Inhabilitado» | Se incluye como bandera `enabled` del stand, sin nuevo estado comercial |
| P4 | Reply-To al ejecutivo o buzón común | Reply-To al ejecutivo |
| P5 | NIT del cliente en formulario y contrato | Campo opcional en el formulario; obligatorio para generar contrato (el NIT de EMC lo edita el administrador en Configuración) |
| P6 | Formato de plantillas | HTML + WeasyPrint |
| P8 | Plazo de alerta de reservas inactivas | 7 días; solo alerta |
| P10 | Qué soporta el plan actual de Hostinger | Solo estático; el administrador tiene acceso al DNS para SPF, DKIM y DMARC |
| P12 | Máximo de stands por solicitud | 3 (configurable) |
| P13 | Campo de anticipo | Campo opcional; valida el ejecutivo o el administrador |
| P14 | Texto jurídico del contrato y textos legales (aviso de datos, baja) | Los aporta EMC; el sistema solo emite borradores |
| P15 | Preparación para inglés | Textos con claves de traducción desde el inicio |
| P16 | Presupuesto y fecha para VPS, correo y LLM de pago | Sin presupuesto por ahora; pruebas con opciones gratuitas (`07`) |
| P17 | ¿El plano actual lee el estado desde la API sin reescribirse? | Pendiente: se compartió solo un acceso directo (.url) sin el código de `InteractivePlano.tsx`; se revisa en la Fase 0 cuando se entregue |
| P18 | Descuento máximo que un ejecutivo puede aplicar sin aprobación | Ajuste configurable; por defecto 0% (todo descuento requiere aprobación del administrador) |
| P19 | Meta de ventas por ejecutivo para medir «nivel de progreso» | Campo opcional en el perfil, definido por el administrador |
| P20 | Fecha del evento: EMC indica el 20 de abril de 2027; el sitio publicado indica los días 21, 22 y 23 de abril | Se planifica con el 20 de abril (la fecha más temprana); la fecha del sitio y de los documentos es un campo configurable |
| P21 | Los paquetes publicados incluyen «Stand de 18 m²» (Platino) e «Isla central de 36 m²» (Diamante), pero todos los stands miden 9 m² | 1 paquete = 1 stand; los beneficios se cargan tal como están publicados, sin unir stands |
| P22 | Cuenta de correo de envío (aún no creada) | El administrador la crea en el dominio; mientras tanto, pruebas con una cuenta Gmail gratuita |
| P23 | Datos de los 52 stands (código, zona, tipo interior/exterior, referencia del plano); el sitio muestra p. ej. «Lateral Este · Sector Norte (Fila 1)» | Se extraen de `InteractivePlano.tsx` cuando se entregue y el administrador los valida |
| P24 | El sitio indica «Facturado» en la inversión estimada y la facturación electrónica está fuera del alcance | La factura se emite fuera de la plataforma |
| P25 | Cifras comerciales: el HTML EXPOINCO (Diamante $3.800, Platino $2.850, Oro $1.800; solo Diamante incluye stand), el sitio (Oro $2.500, Platino $4.500, Diamante $7.500; todos con stand) y la regla confirmada (el paquete incluye el stand) no coinciden; tampoco la lista de lo que incluye el stand (`08` §9) | Se usan los del sitio como datos iniciales (`02` anexo A); el administrador los corrige en el panel; no se publican documentos con cifras hasta confirmar |
| P26 | Datos de contacto: el HTML usa WhatsApp +591 67344408, fijo +591 3 2101468, correo contacto@expoinmobiliariayconstruccion.com y oficina en Santa Cruz; el sitio usa otros números de WhatsApp y un correo Gmail | Todos salen de Configuración (editables); sin valores fijos en el código |
| P27 | Hoja por defecto de los documentos (Carta o A4) | Carta (como el HTML original); configurable por documento |
