# Análisis de viabilidad
## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 29 de noviembre de 2026 · Base: documentos 01 a 05 (versión 1.0), el sitio publicado y las respuestas del dueño del proyecto

**Alcance de la verificación.** Leí completos los cinco documentos, los crucé entre sí (modelo de datos, pantallas, flujos, criterios) y revisé el sitio publicado (https://www.expoinmobiliariayconstruccion.com/) y las condiciones vigentes de los entornos gratuitos. **No pude revisar** `InteractivePlano.tsx`: se recibió solo un acceso directo de Windows (.url) que apunta a una ruta local, sin el código. **No ejecuté código ni pruebas**: el análisis es documental; los criterios de aceptación de `01` §13 y `05` §6 son los que lo comprobarán.

---

## 1. Veredicto

| Dimensión | Veredicto | Condición |
|---|---|---|
| Técnica | **Viable** | Stack estándar (FastAPI, PostgreSQL, Astro); las reglas críticas (bloqueo, permisos, auditoría) son deterministas y no dependen de IA |
| Cronograma | **Viable con reserva** | Hay 20,1 semanas entre el 30 de nov y el 20 de abr; el plan usa 17 y deja 3. Exige cerrar P20, P21 y P23 en la Fase 0 |
| Comercial | **Depende del flujo de interesados** | La plataforma ordena y acelera la venta, pero no crea demanda: 52 stands en 20,1 semanas son 2,6 ventas por semana, y la base real es de 5 empresas |
| Costo de pruebas | **Cero es posible, con límites** | Ver `07`; ninguna opción gratuita sirve para producción |

**Qué más pesa en el resultado.** (1) Los paquetes publicados en el sitio (Platino 18 m², Diamante 36 m²) no encajan con stands de 9 m²: define cuánto inventario se vende realmente. (2) El bloqueo dura 30 minutos pero el primer contacto se mide en 4 horas laborales. (3) Sin buzón propio en el dominio, el correo masivo no arranca.

---

## 2. Problemas encontrados

Severidad: Alta = puede bloquear la venta o el modelo; Media = degrada la operación; Baja = molestia.

| ID | Sev. | Problema | Evidencia | Solución / estado |
|---|---|---|---|---|
| PR-01 | Alta | El documento 1.0 sumaba el paquete al stand | `01` §5; `03` 4.6 | **Corregido**: el paquete incluye el stand y reemplaza su precio (`02` §4.8) |
| PR-02 | Alta | Los paquetes publicados incluyen «Stand de 18 m²» y «Isla central de 36 m²»; todos los stands miden 9 m² | Sitio publicado; `01` §5 | **Abierto (P21)**. Supuesto: 1 paquete = 1 stand. Si Platino equivale a 2 stands y Diamante a 4, hay que unir stands (P2) y la meta de «52 de 52» se redefine |
| PR-03 | Alta | Fecha del evento: 20 de abril (EMC) frente a 21, 22 y 23 de abril (sitio) | Respuesta del dueño; sitio | **Abierto (P20)**. Se planifica con la más temprana |
| PR-04 | Alta | El bloqueo (30 min) vence antes del primer contacto (4 h laborales); una solicitud de noche se libera sin que nadie la vea | `01` §3 y §5; `05` AF-02 | **Propuesta M-01** |
| PR-05 | Alta | Cualquiera que pase el control antirrobots puede volver a bloquear hasta 3 stands cada 30 minutos; 18 solicitudes bastan para bloquear los 52 (52 ÷ 3 = 17,3) | `02` §3; `05` AF-01 | **Propuesta M-02** |
| PR-06 | Media | Al tomar un bloqueo vencido se perdía el titular anterior (sin evento ni correo N1) | `02` §3 (v1.0) | **Corregido** (T1) |
| PR-07 | Media | Bloqueo de varios stands en distinto orden puede interbloquear | `05` AF-01 (v1.0) | **Corregido** (T2) |
| PR-08 | Media | Modelo incompleto: sin `announcement_reads`, sin Disponible → Vendido, «propio» sin definir | `02` §4.4, §5, §8 (v1.0) | **Corregido** (T3–T5) |
| PR-09 | Media | El motor de campañas, la rampa de calentamiento y los reportes están pensados para cientos de contactos; la base real es de 5 empresas | Respuesta del dueño | Recortes R1–R9 (`06`) y **propuesta M-03** para generar demanda |
| PR-10 | Media | El correo de contacto del sitio es un Gmail gratuito; el buzón del dominio no existe. Una app de Google OAuth en modo de prueba emite tokens de refresco que caducan a los 7 días (verificar en la documentación de Google antes de decidir) | Sitio; respuesta del dueño | **Propuesta M-04**; P22 |
| PR-11 | Media | Las opciones gratuitas cambiaron: Oracle bajó el nivel A1 a 2 OCPU y 12 GB (desde el 15-jun-2026) y recupera instancias inactivas; Render duerme el servicio a los 15 min y borra la base gratuita a los 30 días sin respaldos; Fly.io no tiene plan gratuito para cuentas nuevas | `07` | Estrategia por etapas en `07` |
| PR-12 | Media | En pruebas con túnel, el panel y la API quedan en sitios distintos y el navegador bloquea la cookie del refresh token | `02` §12 | Mismo origen en pruebas (`07` §4) |
| PR-13 | Media | El plano actual muestra estados Disponible/Seleccionado/Reservado y reserva por WhatsApp a dos números fijos (stands: uno; paquetes y chat: otro); no se revisó cómo obtiene los datos | Sitio; archivo .url | Entregar `InteractivePlano.tsx` en la Fase 0 (P17, P23) |
| PR-14 | Media | Los LLM gratuitos tienen límites que cambian (Groq por modelo: 30 RPM y entre 1.000 y 14.400 solicitudes por día con tope de tokens; OpenRouter: 50 por día por debajo de 10 créditos comprados). El nivel gratuito de Gemini puede usar los datos para mejorar modelos. La capacidad propuesta para producción (~1.500 mensajes por día) los supera | `02` §10; `07` §6 | Decidir presupuesto antes de la Fase 4 (P16); en pruebas, solo datos ficticios |
| PR-15 | Baja | WeasyPrint necesita librerías nativas; la ruta del acceso directo indica desarrollo en Windows | Archivo .url | Desarrollar siempre dentro de Docker Compose |
| PR-16 | Baja | El sitio dice «Facturado» y la facturación electrónica está fuera del alcance | Sitio; `01` §4 | P24: la factura se emite fuera de la plataforma |
| PR-17 | Alta | El HTML EXPOINCO del dueño tiene otros precios de paquetes que el sitio (Diamante $3.800 frente a $7.500; Platino $2.850 frente a $4.500; Oro $1.800 frente a $2.500) y solo el Diamante incluye stand; otra lista de lo que incluye el stand de $98/m² | `08` §9; sitio publicado | **Abierto (P25)**: sin una fuente única, los documentos saldrían con cifras contradictorias |
| PR-18 | Media | Los datos de contacto del HTML (WhatsApp, fijo, correo, oficina en Santa Cruz) difieren de los del sitio | `08` §9 | **Abierto (P26)**; en el sistema salen de Configuración |

**Observación fuera del alcance técnico.** El sitio presenta ~150 empresas con sus logos como «empresas líderes» y «rubros expositores», y cifras como «150+ empresas» y «25.000 visitantes». No verifiqué cuáles están confirmadas. Conviene que EMC compruebe que tiene autorización para mostrar esas marcas: un cliente que lo verifique afecta la credibilidad de la venta.

---

## 3. Matriz de viabilidad por componente

| Componente | Viabilidad | Comentario |
|---|---|---|
| Inventario con bloqueo atómico | Alta | Una sola base y operaciones condicionales; se prueba con 100 intentos simultáneos |
| Paneles y CRM | Alta | Funcionalidad estándar; ya recortada |
| Documentos PDF | Alta | Plantillas fijas + WeasyPrint; contratos siempre con aprobación |
| Correo masivo | Media | Depende de P22, del DNS y del volumen real |
| Atención con IA | Media-alta | Con preguntas frecuentes primero y herramientas acotadas; costo y límites a decidir (P16) |
| Prospección con IA | Baja-media | Solo extracción de textos que pega el administrador (R2) |
| Conexión del plano Astro | Media | Sin ver el código no se puede estimar (P17) |
| Entornos de prueba gratuitos | Media | Con límites explícitos (`07`) |

---

## 4. Mejoras propuestas (pendientes de aprobación)

Detalle y estado en `06` §4. Ninguna está en las especificaciones 02–05 todavía.

**M-01 · Extender el bloqueo.** Un botón del ejecutivo que amplía el bloqueo una vez por un tiempo configurable, o bien no contar el tiempo fuera del horario laboral. *Por qué:* hoy el cliente recibe una constancia que dice que el stand está bloqueado y lo pierde antes de ser atendido. *Costo:* una ruta, un campo de configuración y una prueba. *Alternativa:* acortar la meta de primer contacto para solicitudes con bloqueo a 15 minutos en horario laboral (no resuelve las de noche).

**M-02 · Límite de bloqueos por contacto.** Una solicitud con bloqueo activo por correo, WhatsApp o empresa; enfriamiento tras expirar el mismo stand. *Por qué:* protege el inventario del acaparamiento. *Costo:* una consulta antes de bloquear. *Riesgo:* un cliente legítimo con varias empresas; se resuelve con la excepción del ejecutivo.

**M-03 · Directorio del sitio como lista de prospección.** El sitio enumera del orden de 150 empresas por rubro con su web. El administrador las valida y las carga con origen `prospeccion`; solo datos públicos de contacto empresarial. *Por qué:* con 5 empresas de base, la demanda es el cuello de botella, no el software.

**M-04 · Buzón de envío en el dominio.** Crear el buzón (Hostinger o Google Workspace: verificar precio y límites de cada uno), configurar SPF, DKIM y DMARC en el DNS de Hostinger y usar SMTP con contraseña de aplicación o una app interna de Workspace. *Por qué:* entregabilidad y estabilidad de la cuenta.

---

## 5. Ruta crítica antes de empezar el desarrollo

1. Resolver **P20** (fecha), **P21** (paquetes de 18 y 36 m²) y **P25** (cifras comerciales: ¿Oro y Platino incluyen stand?).
2. Entregar el código de **`InteractivePlano.tsx`** y los datos de los 52 stands (**P23**).
3. Decidir **M-01** y **M-02** (cambian el flujo de bloqueo antes de implementarlo).
4. Crear el **buzón de envío** y confirmar que se puede editar el DNS (**P22**, M-04).
5. Montar el entorno local con Docker Compose (`07`).

Hasta que 1 y 2 se cierren, una IA puede avanzar con la Fase 0 y el núcleo que no depende de ellos (usuarios, auditoría, bloqueo de stands, importación), pero no con paquetes ni con la conexión del plano.
