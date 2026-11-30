---
name: emc-ops-deploy-backup
description: "Entornos, Docker Compose, despliegue, DNS, correo del dominio, variables de entorno, observabilidad y respaldos de la plataforma EMC. Úsala siempre que crees o cambies docker-compose, Caddy, variables de entorno, scripts de despliegue o respaldo, configuración de DNS en Hostinger (subdominios, SPF, DKIM, DMARC), el entorno de pruebas gratuito o cualquier tarea de monitoreo y alertas."
---

# Operación, despliegue y respaldos

Fuente: `02` §11–12; `05` AF-17; `07` (entornos gratuitos); `01` §8–9.

## Entornos

| Entorno | Cómo |
|---|---|
| Local | Docker Compose: `api`, `worker`, `db`, `mailpit` (+ `minio` opcional). Siempre dentro de Docker (WeasyPrint necesita librerías nativas; el desarrollo es en Windows). Datos ficticios; `.env` fuera de Git |
| Pruebas | El mismo Compose según `07`; panel y API **bajo el mismo origen** (proxy); nunca clientes reales |
| Producción | VPS con Compose, Caddy, PostgreSQL con volumen y respaldos externos; el sitio estático sigue en Hostinger. El VPS es de pago (P16) |

## Reglas

1. El mismo Compose en todos los entornos; solo cambian las variables (`02` §12.1).
2. Migraciones Alembic **antes** de levantar la API; compatibles hacia atrás.
3. `/health` (proceso vivo) y `/ready` (base de datos y cola); monitoreo externo cada 5 minutos con alerta al administrador por correo.
4. Alertas por correo si el worker se detiene, la cola se atrasa, el correo falla o se agota un proveedor de IA.
5. Logs JSON (structlog) y Sentry; ningún secreto ni dato personal innecesario en los logs.
6. `TZ=America/La_Paz` en los contenedores; fechas guardadas en UTC.

## Dominio y DNS (Hostinger)

- Subdominios `panel.dominio` y `api.dominio` apuntando al VPS; comparten el dominio raíz para la cookie httpOnly del refresh token.
- Correo de envío del dominio (P22, propuesta M-04): registros SPF, DKIM y DMARC en el DNS antes de enviar la primera campaña; comprueba con un envío de prueba a un buzón propio.
- El sitio Astro (estático) se publica en Hostinger; el administrador tiene acceso al dominio. No cambies registros DNS sin avisar: documenta cada cambio en el reporte.

## Respaldos (AF-17, intocable)

1. Diario: `pg_dump` cifrado a almacenamiento externo; retención 14–30 días.
2. Los archivos (PDF, comprobantes) viven en almacenamiento compatible con S3 con sus propios respaldos.
3. **Restauración probada** en un entorno aparte antes del lanzamiento y luego cada mes; se verifican conteos y se registra el resultado.
4. En pruebas gratuitas sin respaldos (Render), `pg_dump` manual al cerrar cada sesión (`07` §7).

## Seguridad operativa

HTTPS y cabeceras de seguridad en Caddy; CORS estricto con `ALLOWED_ORIGINS`; claves en variables de entorno (`FERNET_KEY`, `SIGNING_SECRET`, claves de LLM) fuera del repositorio; `pip-audit` y `npm audit` en CI.

## Prueba de carga

Antes del lanzamiento: k6 o Locust con 1 administrador, 4 ejecutivos, Presidencia y ~50 visitantes simultáneos, con foco en el bloqueo concurrente (`02` §12). Reporta latencias y errores; no declares aprobado sin los números.

## Lista antes de un despliegue

- [ ] Migraciones aplicadas · [ ] `/ready` en verde · [ ] respaldo reciente verificable · [ ] variables completas · [ ] DNS y certificados vigentes · [ ] alertas llegando · [ ] plan de vuelta atrás.
