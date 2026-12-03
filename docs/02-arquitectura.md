# Arquitectura

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.4 · 3 de diciembre de 2026 · Datos y API: `04`. Flujos: `06`. Entornos: `08`.

---

## 1. Componentes

```
[Sitio Astro público]──┐                          ┌──► Gemini / Groq / OpenRouter (solo chat)
 Hostinger (estático)  │                          │
[Paneles Astro]        │  HTTPS + JWT  [API FastAPI]─┼──► PostgreSQL (Neon)  ← fuente de verdad
 panel.dominio         ├────────────► Render (Docker)└──► Cloudflare R2 (archivos)
                       │                   ▲  │
                       │  /v1/internal/*   │  │ webhook outbound-ready
                       │  X-Internal-Key   │  ▼
                       │              [n8n Community]──► SMTP Hostinger (correo de EMC)
                       │              Northflank Sandbox
[cron-job.org] ── GET /health/automation (fuera de la ventana operativa)
[GitHub Actions] ── pg_dump cifrado diario → R2 · CI
```

| Componente | Responsabilidad |
|---|---|
| Sitio público | Plano, paquetes, formulario corto, chat, WhatsApp. Lee de `/v1/public`; **la página existente no se reconstruye** |
| Paneles | App Astro con islas interactivas en `panel.dominio`, responsive |
| API FastAPI (Render) | **Toda la lógica de negocio**; única que escribe en la base de la aplicación |
| n8n (Northflank) | **Orquesta, no decide.** Programa ejecuciones y envía correo por SMTP. Sin reglas de negocio ni acceso a la base de la aplicación |
| PostgreSQL (Neon) | Fuente de verdad y auditoría |
| Cloudflare R2 | Comprobantes, contratos subidos y respaldos |
| Hostinger | Dominio, sitio y paneles estáticos, buzón SMTP de EMC |

**Por qué n8n en Northflank:** Render Free bloquea el SMTP saliente (465/587) y duerme la API tras 15 minutos. Northflank Sandbox es always-on y permite el envío. n8n existe en el proyecto solo para dos cosas: **enviar el correo** y **disparar tareas programadas**.

### 1.1 Reparto API / n8n

| Tema | API | n8n |
|---|---|---|
| Estados, precios, permisos, exclusión, topes | Decide | Nunca |
| Qué enviar y a quién | Arma el mensaje y lo deja `en_cola` en `outbound_messages` | — |
| Enviar el correo | No abre SMTP | Envía con la credencial SMTP |
| Resultado del envío | Registra estado, reintentos y efectos | Lo informa |
| Cuándo ejecutar tareas | — | 3 programaciones (§1.2) |
| Credenciales SMTP | No las guarda | Las guarda cifradas |

### 1.2 n8n: 4 workflows

| Workflow | Disparador | Llamada |
|---|---|---|
| `dispatch_outbound` | Cada minuto en la ventana operativa y webhook `outbound-ready` | `outbound/claim` → envía → `outbound/{id}/result` |
| `tick` | Cada 5 min en la ventana | `POST /v1/internal/tick` |
| `daily` | Diario 08:00 | `POST /v1/internal/daily` |
| `error_notify` | Error Trigger | `POST /v1/internal/alerts/system` |

Contrato completo en `04` §6.6 y reglas en `06` §3. Autenticación: `X-Internal-Key` (n8n → API) y `X-Webhook-Secret` (API → n8n). Si un webhook se pierde, la siguiente ejecución programada recoge el trabajo desde la base. La API no usa workers, colas ni tareas en segundo plano.

### 1.3 Dominios y disponibilidad

- `dominio`, `panel.dominio` y `api.dominio` comparten dominio raíz (cookie httpOnly del refresh token). CORS estricto.
- El plano consulta cada 10–15 s con ETag; `GET /v1/public/stands` se cachea 5 s en memoria.
- `/health` no toca la base; `/ready` sí.

### 1.4 Estructura del repositorio

```
emc-producciones/
├── render.yaml
├── AGENTS.md
├── docs/
├── backend/
│   ├── Dockerfile · requirements.txt · alembic.ini
│   ├── app/  (main.py · core/ · modules/)
│   │   modules/: auth users stands packages companies leads reservations pricing imports
│   │             duplicates assignment templates documents outbound chat faq llm_router
│   │             notifications reports settings audit internal
│   ├── migrations/
│   └── tests/
├── n8n/  (workflows/ · README.md)
├── templates/
├── design/
└── frontend/  (Astro: sitio y paneles)
```

Cada módulo: `router → service → repository` con esquemas Pydantic. `internal/` solo tiene routers delgados que llaman a los servicios existentes.

---

## 2. Secuencia crítica: solicitud web

```
Cliente → Sitio: elige stand(s) y opción de compra → formulario flotante (5 campos) → Turnstile
Sitio → API: POST /v1/public/requests (Idempotency-Key)
API: transacción única
     1) busca o crea empresa (duplicados sin fusionar)
     2) crea contacto y lead (origen web)
     3) asigna ejecutivo (equidad, con candado)
     4) bloquea TODOS los stands en orden ascendente de id; si alguno falla → rollback → 409
     5) registra stand_events, activities, notifications
     6) crea la constancia y deja en outbound_messages el correo al cliente y el aviso al ejecutivo
API → Cliente: 201 {codigo, expira_en, ejecutivo, enlace_constancia, enlace_whatsapp}
API → n8n: webhook outbound-ready (sin esperar respuesta)
n8n: reclama los mensajes, envía y reporta
```

Sin stands seleccionados (botón de WhatsApp o chat), los pasos 4 y 5 de stands se omiten y se devuelve solo el enlace `wa.me`. Si n8n no está disponible, los mensajes quedan `en_cola` y salen en la siguiente ejecución.

---

## 3. Bloqueo atómico y expiración

```sql
UPDATE stands
   SET status = 'bloqueado_temporal',
       hold_expires_at = now() + make_interval(mins => :hold_minutes),
       held_by_lead_id = :lead_id, updated_at = now()
 WHERE id = :stand_id AND enabled = true
   AND (status = 'disponible'
        OR (status = 'bloqueado_temporal' AND hold_expires_at <= now()))
RETURNING id;
```

- Cero filas → conflicto (409).
- **Lectura:** un bloqueo vencido se expone como `disponible`; la corrección nunca depende de n8n.
- **Liberación persistida:** `tick` llama al servicio de liberación de la API, que escribe `stand_events`, marca el lead y encola el correo N1.
- Al pasar a `reservado`, `hold_expires_at = NULL`.
- **Toma de un bloqueo vencido:** antes del `UPDATE` se lee la fila con `SELECT ... FOR UPDATE`; si estaba vencida, se escribe el evento de expiración y se encola N1 para el titular anterior con clave `N1:{lead}:{stand}`.
- Varios stands: siempre en orden ascendente de `id` (evita interbloqueos).

**Estado público:** el sitio muestra 3 estados. `bloqueado_temporal` y `reservado` se publican como **Reservado**; el plano público nunca expone temporizadores ni datos de clientes.
