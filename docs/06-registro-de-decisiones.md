# Registro de decisiones, recortes y correcciones
## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 29 de noviembre de 2026 · Complementa a `01-documento-maestro.md`

**Estados:** *Confirmada* (la dio el dueño del proyecto) · *Recorte* (retirado por la autorización de «recortar lo innecesario y no crítico, documentando detalle y razón») · *Corrección técnica* (defecto de la versión 1.0; no cambia reglas de negocio) · *Propuesta* (pendiente de aprobación; una IA que desarrolle **no** la implementa hasta que pase a Confirmada).

---

## 1. Decisiones confirmadas

| ID | Decisión | Dónde se aplicó |
|---|---|---|
| C3 | La base inicial es de 5 empresas (el «50» era un ejemplo); los 4 ejecutivos están activos | `01` §1, §10 |
| C4 | Los stands ya vendidos los registra el administrador desde su panel | `02` §5, `03` 3.12.1, `04` 3.8, `05` AF-13 |
| C5 | El sitio Astro está en Hostinger y el administrador tiene acceso al dominio y al DNS; el correo de envío aún no existe y lo puede crear | `01` §8, §15 (P10, P22) |
| C6 | Para las pruebas del backend se usan alternativas gratuitas hasta validar el funcionamiento | `07` |
| C7 | El stand tiene precio y beneficios estándar; el paquete tiene precio y beneficios propios; **el precio del paquete no se suma al del stand** y el paquete incluye el stand elegido | `01` §5, §6.5; `02` §4.8; `03` §1, §4, anexo; `04` 1.1 |
| C8 | La moneda es $us y el administrador puede modificarla, igual que el NIT y demás datos; la empresa cuenta con todos sus registros legales | `02` §4.1; `03` 3.21; `04` 3.1 |
| C9 | El objetivo es vincular los stands a la página Astro y gestionarlos desde los paneles | `01` §3, §6 |
| C10 | Entrega en un zip con todos los documentos .md | Este paquete |
| C11 | Todas las plantillas PDF usan el diseño del HTML EXPOINCO entregado por el dueño (30-nov-2026); se agrega al zip | `08`; `design/`; `templates/layouts/expoinco/` |
| C12 | La fecha del evento es **21, 22 y 23 de abril de 2027** (referencia del sitio publicado; el countdown del sitio apunta al 21-abr 09:00 Bolivia). P20 cerrado | `01` §1, §10, §15; textos, constancias y calendario de la Fase 7 |
| C13 | Los paquetes se conforman **unindo stands contiguos**: Oro = 1 stand de 9 m²; Platino = 2 stands (18 m²); Diamante = 4 stands (36 m², isla central). Los stands sí se pueden unir (P2 y P21 cerrados). El precio del paquete sigue **reemplazando** al del stand (C7) | Modelo de paquetes y cotización; AF-01 ya soporta 1..N stands por solicitud; `02` §4.8 |
| C14 | Los precios de paquetes del sitio son **datos iniciales NO definitivos**: el administrador edita precios y detalles de cada paquete (y la lista de beneficios del stand) desde el panel. P25 cerrado | Seeds de `packages` y `organization_settings`; `03` pantallas de paquetes y configuración |
| C15 | **M-01 y M-02 aprobadas** (pasan a Confirmada): se implementan en el flujo de bloqueo de la Fase 1. M-01 incluye ambos mecanismos configurables: extensión del bloqueo por botón del ejecutivo (una vez, minutos configurables) y congelamiento del conteo fuera de la ventana laboral. M-02 limita a una solicitud con bloqueo activo por contacto (correo, WhatsApp o empresa) con enfriamiento configurable al expirar | `02` §3, `05` AF-01/AF-02 |
| C16 | Los 52 stands se siembran **disponibles y limpios**: las marcas «reservado» del frontend actual (stands 3, 9, 25, 33, 41, 50) son datos de demostración y no representan ventas reales | `docs/data/stands-52.json`; seed de stands (Fase 0b) |

---

## 2. Recortes

Cada recorte indica qué se retiró, qué queda, la razón y por qué no es crítico. Ninguno toca las reglas que el documento maestro declara intocables (bloqueo atómico, auditoría, permisos entre ejecutivos, lista de exclusión, respaldos).

| ID | Se retiró | Queda | Razón | Por qué no es crítico | Cómo reactivar |
|---|---|---|---|---|---|
| R1 | Agente Estrategia con LLM (plan semanal redactado, aprobación del plan, campañas creadas desde el plan) | Resumen semanal de métricas calculado por SQL (`05` AF-10; tabla `weekly_summaries`) | Con 5 empresas, 4 ejecutivos y 52 stands hay pocos datos; el LLM solo redactaría sobre cifras que el dashboard ya muestra y exigiría prompt, validación de cifras, aprobación y conjunto de evaluación | No toca reservas, precios, permisos ni envíos; el documento 1.0 ya lo ponía primero en su lista de recortes | Después del evento: agente con esquema Pydantic y validación de cada cifra contra `weekly_summaries` |
| R2 | «Sugerir con fuentes» de la Prospección | «Extraer de texto o enlaces» con verificación literal de cada correo y teléfono | Exige un proveedor de IA con búsqueda real (no hay presupuesto) y devuelve resultados que no se pueden verificar; el scraping se bloquea y viola términos | El administrador sigue pudiendo cargar empresas por Excel, por texto pegado y por formulario | Cuando haya un proveedor con búsqueda de pago y presupuesto (P16) |
| R3 | Push web y Telegram para avisos al ejecutivo | Panel y correo | Con 4 ejecutivos, el panel y el correo cubren los avisos; push exige service worker y permisos del navegador, Telegram exige un bot y su mantenimiento | Ningún aviso se pierde: el correo llega aunque el panel esté cerrado | Agregar un canal en `notifications.channel` y su envío |
| R4 | Lectura de rebotes de correo | El ejecutivo marca el correo como inválido (ya existía) | Requiere leer el buzón de envío, que aún no existe (P22) | Con volúmenes pequeños, el rebote se detecta a mano | Fase posterior, con el buzón ya creado |
| R5 | Reportes programados por correo (AF-18), endpoints internos con firma HMAC y n8n | Dashboard y reportes en pantalla; nombres de eventos para auditoría | No hay quien consuma esas integraciones; cada endpoint sin uso es superficie de ataque | Nada del flujo comercial depende de ellos | Webhooks firmados cuando exista un consumidor real |
| R6 | Reglas de asignación por rubro o zona (incluida la pantalla «Próximamente») | Equidad por carga (única en la v1) | El dueño eligió equidad; una pantalla deshabilitada es trabajo sin uso | La asignación equitativa cubre el reparto | Nuevo modo de asignación en `assignment` |
| R7 | Plantillas propias de ejecutivos («Crear mi plantilla») | Plantillas del administrador + texto adicional por documento | Con 4 ejecutivos no compensa el ámbito global/usuario, la propiedad de plantillas y sus pruebas negativas. Se quitan `scope` y `owner_user_id` de `templates` | Los ejecutivos siguen generando propuestas y contratos con su texto adicional | Restaurar las dos columnas y la pantalla |
| R8 | Editor de HTML y CSS de los layouts dentro del panel | Layouts versionados en el repositorio; el administrador edita el tema (logo, colores, encabezado, pie) | Con 4 tipos de documento bastan 1 o 2 layouts; un editor de HTML/CSS abre riesgos de seguridad en WeasyPrint (carga de archivos o direcciones por `url()`) y exige construir el editor | El administrador conserva el control de la marca; los textos siguen editables | Editor con validación estricta, si hace falta |
| R9 | Exportación a PDF de reportes y del dashboard | Exportación CSV (abre en Excel) | Ocho reportes en PDF son ocho maquetaciones adicionales | Los PDF comerciales (constancia, propuesta, contrato) no se tocan | Plantillas de reporte en WeasyPrint |

---

## 3. Correcciones técnicas (defectos de la versión 1.0)

| ID | Defecto | Corrección | Dónde |
|---|---|---|---|
| T1 | Si un cliente toma un stand con bloqueo vencido antes del barrido, el `UPDATE` sobrescribía el titular anterior: no se escribía el evento de expiración ni se enviaba el correo N1 | Lectura con `SELECT ... FOR UPDATE` en la misma transacción; si estaba vencido, se escribe el evento y se encola N1 | `02` §3; `05` AF-01 y criterios |
| T2 | Dos solicitudes que bloquean varios stands en distinto orden podían interbloquearse | Bloqueo siempre en orden ascendente de `id` | `02` §2, §3; `05` AF-01 y criterios |
| T3 | Los comunicados pedían «marcar como leído» y contar lectores, pero no existía la tabla | Tabla `announcement_reads` y rutas de lectura | `02` §4.4, §9 |
| T4 | Faltaba la transición Disponible → Vendido, necesaria para C4 | Transición solo del administrador (venta directa) y su flujo | `02` §5, §9.3; `05` AF-13 |
| T5 | «Solo propios» no estaba definido y una empresa sin propietario podía asignarse a ejecutivos distintos en solicitudes sucesivas | Definición de «propio» y propietario al crear el primer lead | `02` §6 (regla 8), §8 |
| T6 | Variables de plantilla con la suma obsoleta (`total.base`, `total.paquete`) y sin NIT ni datos legales de EMC | Variables `total.precio_stand`, `total.precio_paquete`, `total.precio_aplicado`, `remitente.nit`, `remitente.datos_legales` | `03` §6 |
---

## 4. Propuestas aprobadas

El análisis completo y la evidencia están en `00-analisis-de-viabilidad.md`.

| ID | Propuesta | Efecto | Decide |
|---|---|---|---|
| M-01 | Permitir al ejecutivo **extender el bloqueo** (minutos configurables) y/o no contar el tiempo fuera del horario laboral | Evita que el stand se libere antes de que alguien contacte al cliente (el bloqueo dura 30 minutos y el primer contacto se mide en 4 horas laborales) | **Confirmada 30-nov-2026 (C15)** |
| M-02 | **Limitar los bloqueos por contacto**: una solicitud con bloqueo activo por correo, WhatsApp o empresa, y enfriamiento tras expirar | Impide que una persona acapare el inventario repitiendo el formulario cada 30 minutos | **Confirmada 30-nov-2026 (C15)** |
| M-03 | Usar el **directorio de empresas del sitio** como lista de prospección (el administrador valida y se usan solo datos públicos de contacto empresarial) | Resuelve el verdadero cuello de botella: la base real es de 5 empresas | Dueño |
| M-04 | Crear el **buzón de envío en el dominio** con SPF, DKIM y DMARC, y preferir SMTP con contraseña de aplicación o una app interna de Workspace antes que un OAuth en modo de prueba | Entregabilidad de las invitaciones y estabilidad de la cuenta | Dueño |
| M-05 | Conectar el layout **`invitacion`** (invitación comercial de una hoja del HTML EXPOINCO) como un documento PDF más, que el ejecutivo envía por correo o WhatsApp | El diseño ya está implementado y probado, pero hoy el alcance no incluye ese documento; requiere un tipo de plantilla y su aprobación | Dueño |

---

## 5. Pendientes de negocio abiertos

Están en `01-documento-maestro.md` §15. Bloquean tareas concretas:

| Pendiente | Bloquea |
|---|---|
| ~~P20 (fecha del evento)~~ | **Resuelto (C12)**: 21–23 de abril de 2027 |
| ~~P21 (paquetes de 18 y 36 m²)~~ | **Resuelto (C13)**: los paquetes unen stands (Oro 1, Platino 2, Diamante 4) |
| ~~P23 (datos de los 52 stands)~~ | **Resuelto**: `docs/data/stands-52.json`, todos disponibles (C16); códigos y zonas editables en el panel |
| ~~P17 (código del plano)~~ | **Resuelto**: revisado en `src/components/InteractivePlano.tsx` (bitácora 09) |
| P22 (buzón de envío) | Fase 3 (campañas y correo real) |
| ~~P25 (cifras comerciales y qué incluye cada paquete)~~ | **Resuelto (C14)**: precios del sitio como datos iniciales editables por el administrador |
| P26 (datos de contacto) | Pie de todos los documentos |
| P28 (ventana laboral para M-01, M-02, alertas y campañas) | **Nuevo**: supuesto de trabajo lun–vie 09:00–18:00 `America/La_Paz`, configurable en `organization_settings`; confirmar con EMC |
