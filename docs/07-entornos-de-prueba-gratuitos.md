# Entornos de prueba gratuitos
## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 29 de noviembre de 2026 · Complementa a `02-arquitectura-y-modelo-de-datos.md` §12

**Estado de la información.** Las condiciones de Render y Oracle se verificaron en su documentación oficial y en noticias del 29 de noviembre de 2026. Las de Groq, OpenRouter y Gemini provienen de resúmenes de terceros y de sus páginas de límites: cambian con frecuencia, verifícalas en la consola de cada proveedor antes de depender de ellas. **Ninguna opción de esta lista es para producción ni para datos reales de clientes.**

---

## 1. Qué necesita el backend

API (FastAPI) + worker (envíos, barrido de bloqueos, tareas) + PostgreSQL + almacenamiento de archivos (PDF, comprobantes) + salida de correo + paneles estáticos. El worker y el barrido necesitan un proceso que esté siempre activo.

## 2. Comparativa

| Opción | Costo | Verificado | Límites que importan | Uso recomendado |
|---|---|---|---|---|
| **A. PC local con Docker Compose + túnel de Cloudflare** | Cero | Servicio gratuito de Cloudflare (la URL temporal cambia en cada arranque; para una URL fija hace falta un túnel con nombre, que exige administrar el dominio en Cloudflare: verificar) | La PC debe estar encendida; sin garantía de disponibilidad | Desarrollo diario y demostraciones cortas |
| **B. Oracle Cloud Always Free (Ampere A1)** | Cero (pide tarjeta para registrarse) | Documentación oficial: 1.500 horas OCPU y 9.000 horas GB al mes, equivalentes a 2 OCPU y 12 GB (cambio vigente desde el 15-jun-2026; antes era 4 y 24). Las instancias inactivas pueden ser recuperadas (CPU en el percentil 95 por debajo de 20% durante 7 días). Hay reportes de falta de capacidad al crear la instancia | Si la suma de A1 supera 2 OCPU y 12 GB, las instancias se desactivan | Pruebas con administrador y ejecutivos (S5–S7); el Compose del proyecto (propuesta 2 vCPU y 4 GB) cabe |
| **C. Render (nivel gratuito)** | Cero | Documentación oficial: el servicio web se duerme a los 15 min sin tráfico y tarda ~1 min en despertar; 750 horas al mes; el sistema de archivos es efímero; la base PostgreSQL gratuita es de 1 GB, **expira a los 30 días** (14 de gracia y luego se elimina) y **no tiene respaldos**. Solo figuran como gratuitos servicios web, sitios estáticos, PostgreSQL y Key Value: un worker separado no aparece | El barrido de bloqueos y los envíos se detienen mientras duerme; la documentación menciona restricciones al tráfico saliente por los puertos SMTP (25, 465, 587): verificar antes de usar SMTP | Solo demostraciones con **datos ficticios** |
| **D. Fly.io, Railway** | — | Fly.io no tiene nivel gratuito para cuentas nuevas y pide tarjeta; Railway ofrece un crédito de prueba, no un plan gratuito permanente (fuente de terceros) | — | Descartadas para este objetivo |
| **E. PostgreSQL gestionado gratuito aparte** (por ejemplo Supabase o Neon) | Cero | **No verificado en esta revisión** | Pueden pausar por inactividad y limitar tamaño: verificar | Solo si la opción elegida no trae base de datos |

## 3. Recomendación por etapa

| Etapa | Entorno | Motivo |
|---|---|---|
| Fases 0–2 (desarrollo) | A. PC local con Docker Compose | Sin costo ni dependencias; es el entorno de las pruebas automáticas |
| Pruebas con administrador y ejecutivos (S5–S7) | B. Oracle A1 si hay capacidad; si no, A con túnel | Proceso siempre activo para el worker y el barrido |
| Demostraciones sin riesgo | C. Render con datos ficticios | Rápido de publicar; no conserva datos |
| Producción (S7 en adelante) | VPS de pago (P16) | Las opciones gratuitas no garantizan continuidad ni respaldos |

## 4. Mismo origen en pruebas (obligatorio)

El navegador bloquea las cookies entre sitios distintos. Si el panel está en `localhost` o en el sitio del túnel y la API en otro dominio, el refresh token (cookie httpOnly) no funciona. En pruebas:

- Un proxy (Caddy) sirve el panel estático en `/` y reenvía `/api` a la API, todo bajo el mismo host.
- El sitio público de Hostinger solo llama a los endpoints públicos (`/api/v1/public/...`) con CORS y **sin cookies**.
- En producción, `panel.dominio` y `api.dominio` comparten dominio raíz (`02` §12).

## 5. Correo en pruebas

- Desarrollo local: Mailpit (captura sin enviar).
- Pruebas con envío real: una cuenta Gmail gratuita con contraseña de aplicación por SMTP; nunca a clientes reales.
- En Render gratuito, verificar primero las restricciones SMTP (tabla); la API de Gmail usa HTTPS.

## 6. LLM en pruebas

| Proveedor | Límite gratuito publicado | Observación |
|---|---|---|
| Groq | Por modelo: 30 solicitudes por minuto y entre 1.000 y 14.400 por día, con tope de tokens | El tope de tokens puede agotarse antes que el de solicitudes |
| OpenRouter | Modelos `:free`: 20 por minuto; 50 por día por debajo de 10 créditos comprados, 1.000 por día con 10 o más | Los modelos gratuitos se agregan y retiran |
| Gemini | Límites por proyecto; recortados durante 2026 | El nivel gratuito puede usar los datos para mejorar modelos: nunca datos reales |

Se usan como en `02` §10 (router con respaldo y circuito). La capacidad propuesta para producción supera estos límites.

## 7. Respaldos en pruebas

Render no respalda su base gratuita. Si los datos de prueba importan, ejecutar `pg_dump` manual cada vez que se cierre una sesión de pruebas. La prueba de restauración (`02` §12) se hace igualmente en el entorno de pruebas antes del lanzamiento.

## 8. Lista de verificación antes de elegir

- [ ] Releer las condiciones del proveedor en su documentación (la fecha de esta tabla es el 29-nov-2026).
- [ ] Confirmar que el entorno tiene un proceso siempre activo para el worker.
- [ ] Confirmar mismo origen entre panel y API.
- [ ] Cargar solo datos ficticios.
- [ ] Definir dónde se guarda el respaldo manual.
