# Arquitectura

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.3 · 1 de diciembre de 2026 · Modelo de datos, API y seguridad: `04`. Flujos y workflows: `06`. Entornos: `08`. Stack: `09`.

---

## 1. Componentes

```
[Sitio Astro público]──┐                              ┌──► Gemini / Groq / OpenRouter
 Hostinger (estático)  │                              │     (router de IA dentro de FastAPI)
[Paneles Astro:        │  HTTPS + JWT   [API FastAPI]─┼──► PostgreSQL (Neon)  ← fuente de verdad
 Admin / Ejecutivo /   ├──────────────► Render (Docker)└──► Cloudflare R2 (archivos)
 Presidencia]          │                    ▲   │
 panel.dominio         │   /v1/internal/*   │   │ webhooks mínimos (solo ids)
                       │   X-Internal-Key   │   ▼
                       │               [n8n Community]──► SMTP Hostinger (correo de la empresa)
                       │               Northflank Sandbox
                       │               (programaciones, esperas, envíos)
[cron-job.org] ── GET /health (evita que Render duerma la API, solo en la ventana operativa)
[GitHub Actions] ── pg_dump cifrado diario → R2 · CI
```

| Componente | Responsabilidad |
|---|---|
| Sitio público | Plano, formulario, chat flotante, botón de WhatsApp; solo `/v1/public` |
| Paneles | App Astro con islas interactivas en `panel.dominio` (Hostinger) |
| API FastAPI (Render) | **Toda la lógica de negocio**: reglas, autenticación, permisos, estados, precios, plantillas y PDF, router de IA. Única que escribe en la base de la aplicación |
| n8n (Northflank) | **Orquesta, no decide.** Dispara programaciones, espera plazos, envía correo por SMTP y llama a `/v1/internal/*`. Sin reglas de negocio y sin conexión a la base de la aplicación. Usa su propia base (la base gratuita de Northflank) |
| PostgreSQL (Neon) | Fuente de verdad y auditoría |
| Cloudflare R2 | Comprobantes, contratos subidos y respaldos. Los PDF generados se regeneran desde `data_snapshot` y la versión de plantilla |
| Hostinger | Dominio, sitio y paneles estáticos, buzón SMTP de la empresa |

**Por qué n8n está en Northflank y no en Render:** el nivel gratuito de Render bloquea el tráfico saliente a los puertos SMTP (25, 465 y 587) y se duerme tras 15 minutos sin tráfico. Northflank Sandbox es always-on y permite que n8n envíe por SMTP y ejecute programaciones.

### 1.1 Reparto de responsabilidades

| Tema | API FastAPI | n8n |
|---|---|---|
| Estado de stand, precio, permisos, exclusión, tope diario | Decide y escribe | Nunca |
| Cuándo ejecutar (cada minuto, minuto 20, vencimiento, diario) | — | Programaciones y nodos de espera |
| Qué enviar y a quién | Arma el mensaje y lo deja `en_cola` en `outbound_messages` | — |
| Enviar el correo | No abre conexiones SMTP | Envía con el nodo de correo y la credencial SMTP |
| Resultado del envío | Registra estado, reintentos y efectos (lead Contactado, documento Enviado) | Informa el resultado a la API |
| Credenciales SMTP | No las guarda | Las guarda cifradas en su almacén de credenciales |

### 1.2 Contrato entre n8n y la API

1. **n8n → API:** HTTPS a `/v1/internal/*` con la cabecera `X-Internal-Key` (variable de entorno, comparación en tiempo constante; sin la clave responde 401). Cada llamada es idempotente. Catálogo de rutas: `04` §6.6.
2. **API → n8n:** webhooks mínimos con solo identificadores y la cabecera `X-Webhook-Secret`: `hold-created`, `outbound-ready`, `prospecting-run`, `import-confirmed`. Reducen la espera; **no son la fuente de verdad**: si un webhook se pierde, la siguiente ejecución programada recoge el trabajo pendiente desde la base.
3. **Sin colas ni workers propios:** la API no usa trabajadores, tareas diferidas ni colas dentro del proceso. La cola de envíos es la tabla `outbound_messages`; las esperas las lleva n8n (`06` §4).
4. **Latido:** cada llamada interna registra una fila en `automation_runs`; la API la usa para detectar que n8n se detuvo.

### 1.3 Dominios y disponibilidad

- `dominio` (sitio), `panel.dominio` y `api.dominio` comparten dominio raíz para la cookie httpOnly del refresh token. `api.dominio` es un dominio personalizado de Render; no se usa `onrender.com` para el panel. CORS estricto.
- Plano: consulta cada 10–15 s con ETag; ante 409 se refresca y se avisa. `GET /v1/public/stands` se guarda en memoria de la API 5 segundos para no mantener despierta la base con cada visitante.
- `/health` no consulta la base (permite que Neon se suspenda); `/ready` sí.

### 1.4 Estructura del repositorio

```
emc-producciones/
├── render.yaml                  # Blueprint de Render (raíz del repo)
├── AGENTS.md
├── docs/
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── app/
│   │   ├── main.py
│   │   ├── core/                # config, security, db, logging
│   │   └── modules/             # router → service → repository + esquemas Pydantic
│   │       auth/ users/ stands/ packages/ companies/ leads/ reservations/ pricing/
│   │       imports/ duplicates/ assignment/ templates/ documents/ campaigns/ outbound/
│   │       chat/ faq/ agents/ llm_router/ prospecting/ notifications/ announcements/
│   │       reports/ settings/ audit/ internal/     # internal/ = endpoints para n8n
│   ├── migrations/              # Alembic
│   └── tests/
├── n8n/
│   ├── workflows/               # JSON de cada workflow (sin credenciales)
│   └── README.md                # importar workflows y crear credenciales
├── templates/                   # layouts EXPOINCO
├── design/
└── frontend/                    # Astro (sitio y paneles → Hostinger)
```

`internal/` solo contiene routers delgados que llaman a los servicios existentes; no duplica lógica.

---

## 2. Secuencia crítica: solicitud web con bloqueo

```
Cliente → Sitio: elige stand(s) + paquete → formulario → Turnstile
Sitio → API: POST /v1/public/requests (Idempotency-Key)
API: valida esquema y límite de tasa
API: transacción única
     1) busca o crea empresa (duplicados sin fusionar)
     2) crea contacto y lead (origen web)
     3) asigna ejecutivo (equidad, con candado de transacción)
     4) bloquea TODOS los stands en orden ascendente de id; si alguno falla → rollback → 409
     5) registra stand_events, activities, notifications (panel)
     6) crea la constancia (aprobada, con data_snapshot) y deja en outbound_messages
        el correo de confirmación y el aviso al ejecutivo (en_cola, para ya)
API → Cliente: 201 {codigo, expira_en, ejecutivo, enlace_constancia, enlace_whatsapp}
API → n8n (tras confirmar, sin esperar respuesta): webhooks hold-created y outbound-ready
n8n: dispatch_outbound reclama los mensajes; la API entrega el PDF de la constancia;
     n8n envía los correos y reporta el resultado
n8n: holds_timer espera al minuto 20 (alerta) y a la expiración (liberación y N1)
```

Si n8n no estaba disponible, la solicitud no se pierde: los mensajes quedan `en_cola` y salen en la primera ejecución programada posterior.

---

## 3. Bloqueo atómico y expiración

```sql
UPDATE stands
   SET status = 'bloqueado_temporal',
       hold_expires_at = now() + make_interval(mins => :hold_minutes),
       held_by_lead_id = :lead_id,
       updated_at = now()
 WHERE id = :stand_id
   AND enabled = true
   AND (status = 'disponible'
        OR (status = 'bloqueado_temporal' AND hold_expires_at <= now()))
RETURNING id;
```

- Cero filas afectadas → conflicto (409).
- **Lectura:** un stand `bloqueado_temporal` con `hold_expires_at <= now()` se expone como `disponible`. La corrección nunca depende de n8n.
- **Liberación persistida:** `holds_timer` espera hasta `hold_expires_at` y llama a `POST /v1/internal/holds/expire`; `holds_sweep` (red de seguridad) repite la comprobación en la ventana operativa. Ambos usan el mismo servicio de la API, que persiste la liberación, escribe `stand_events`, marca el lead y deja en cola el correo N1.
- Al pasar a `reservado` se pone `hold_expires_at = NULL`; las esperas pendientes de n8n lo comprueban y terminan sin efecto.
- **Toma de un bloqueo vencido:** en la misma transacción y antes del `UPDATE` se lee la fila con `SELECT ... FOR UPDATE`; si estaba `bloqueado_temporal` vencido, se escribe el `stand_events` de expiración (motivo `expiracion`, lead anterior) y se deja en cola N1 para ese lead con la clave de idempotencia `N1:{lead}:{stand}` (la misma de la liberación persistida).
- **Orden de bloqueo múltiple:** siempre en orden ascendente de `id`, para evitar interbloqueos.
