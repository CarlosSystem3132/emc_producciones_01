"""Pruebas de la guardia interna para n8n (criterio Fase 0: /v1/internal/* rechaza sin clave)."""

from app.core.config import get_settings


async def test_internal_sin_clave_rechaza(client):
    resp = await client.get("/v1/internal/health")
    assert resp.status_code == 401
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert resp.json()["code"] == "internal_key_invalid"


async def test_internal_clave_incorrecta_rechaza(client):
    resp = await client.get("/v1/internal/health", headers={"X-Internal-Key": "clave-mala"})
    assert resp.status_code == 401
    assert resp.json()["code"] == "internal_key_invalid"


async def test_internal_con_clave_responde(client):
    resp = await client.get(
        "/v1/internal/health", headers={"X-Internal-Key": get_settings().internal_api_key}
    )
    assert resp.status_code == 200
    body = resp.json()
    # Contrato de docs/04 §6.6 (Fase 2): salud extendida para `health_check`.
    assert body["db"] is True
    assert set(body) == {"db", "n8n_heartbeat", "backlog", "senders", "llm", "backup"}
