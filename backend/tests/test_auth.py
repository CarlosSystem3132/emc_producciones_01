"""Pruebas funcionales de autenticación y roles (criterio Fase 0: login por rol).

Cubre docs/04 §8: Argon2id + JWT corto, refresh rotativo con detección de reuso,
bloqueo tras 5 intentos fallidos y cambio de contraseña obligatorio.
"""

from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.deps import require_roles
from app.core.errors import AppError, app_error_handler
from tests.helpers import (
    DEFAULT_PASSWORD,
    create_user,
    login,
    refresh_cookie_from,
)


async def test_login_admin_ok(client):
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["role"] == "admin"
    assert body["user"]["must_change_password"] is True
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    cookie = refresh_cookie_from(resp)
    assert cookie  # la cookie de refresco se emite httpOnly
    assert "HttpOnly" in resp.headers["set-cookie"]


async def test_login_por_rol_ejecutivo(client):
    resp = await login(client, "ejecutivo1@emc.example", "Ejec#Emc2027")
    assert resp.status_code == 200
    assert resp.json()["user"]["role"] == "ejecutivo"


async def test_login_por_rol_presidencia(client):
    resp = await login(client, "presidencia@emc.example", "Presi#Emc2027")
    assert resp.status_code == 200
    assert resp.json()["user"]["role"] == "presidencia"


async def test_login_contrasena_incorrecta(client):
    resp = await login(client, "admin@emc.example", "incorrecta-123")
    assert resp.status_code == 401
    assert resp.json()["code"] == "invalid_credentials"


async def test_login_usuario_desconocido(client):
    resp = await login(client, "nadie@emc.example", "LoQueSea#123")
    assert resp.status_code == 401
    assert resp.json()["code"] == "invalid_credentials"


async def test_login_cuenta_inactiva(client):
    email = await create_user(status="bloqueado")
    resp = await login(client, email)
    assert resp.status_code == 403
    assert resp.json()["code"] == "account_inactive"


async def test_bloqueo_tras_cinco_intentos(client):
    email = await create_user()
    for _ in range(5):
        resp = await login(client, email, "mala-clave-123")
        assert resp.status_code == 401
    # Bloqueada: ni siquiera con la contraseña correcta entra (sin oráculo).
    resp_ok = await login(client, email)
    assert resp_ok.status_code == 423
    assert resp_ok.json()["code"] == "account_locked"
    resp_bad = await login(client, email, "otra-clave-mala")
    assert resp_bad.status_code == 423


async def test_me_con_token(client):
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    token = resp.json()["access_token"]
    me = await client.get("/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "admin@emc.example"


async def test_me_sin_token(client):
    resp = await client.get("/v1/auth/me")
    assert resp.status_code == 401
    assert resp.json()["code"] == "token_invalid"


async def test_me_token_invalido(client):
    resp = await client.get("/v1/auth/me", headers={"Authorization": "Bearer token-basura"})
    assert resp.status_code == 401
    assert resp.json()["code"] == "token_invalid"


async def test_refresh_rota_el_token(client):
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    cookie_a = refresh_cookie_from(resp)
    refresh = await client.post("/v1/auth/refresh", cookies={"emc_refresh": cookie_a})
    assert refresh.status_code == 200
    cookie_b = refresh_cookie_from(refresh)
    assert cookie_b and cookie_b != cookie_a
    assert refresh.json()["access_token"]


async def test_refresh_reuso_detectado(client):
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    cookie_a = refresh_cookie_from(resp)
    refresh = await client.post("/v1/auth/refresh", cookies={"emc_refresh": cookie_a})
    cookie_b = refresh_cookie_from(refresh)

    # Reusar el token rotado es un posible robo: se revoca toda la familia.
    reused = await client.post("/v1/auth/refresh", cookies={"emc_refresh": cookie_a})
    assert reused.status_code == 401
    assert reused.json()["code"] == "token_reused"

    family = await client.post("/v1/auth/refresh", cookies={"emc_refresh": cookie_b})
    assert family.status_code == 401


async def test_logout_revoca_la_sesion(client):
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    cookie_a = refresh_cookie_from(resp)
    logout = await client.post("/v1/auth/logout", cookies={"emc_refresh": cookie_a})
    assert logout.status_code == 200
    after = await client.post("/v1/auth/refresh", cookies={"emc_refresh": cookie_a})
    assert after.status_code == 401


async def test_cambio_password_valida_y_revoca(client):
    email = await create_user(must_change_password=True)
    resp = await login(client, email)
    assert resp.json()["user"]["must_change_password"] is True
    token = resp.json()["access_token"]
    cookie_a = refresh_cookie_from(resp)
    headers = {"Authorization": f"Bearer {token}"}

    wrong = await client.post("/v1/auth/password/change", headers=headers,
                              json={"current_password": "otra", "new_password": "Nueva#Clave2027"})
    assert wrong.status_code == 422
    assert wrong.json()["code"] == "validation_error"

    weak = await client.post("/v1/auth/password/change", headers=headers,
                             json={"current_password": DEFAULT_PASSWORD, "new_password": "corta"})
    assert weak.status_code == 422

    ok = await client.post("/v1/auth/password/change", headers=headers,
                           json={"current_password": DEFAULT_PASSWORD,
                                 "new_password": "Nueva#Clave2027"})
    assert ok.status_code == 200

    # La contraseña nueva funciona y el cambio obligatorio queda resuelto.
    relogin = await login(client, email, "Nueva#Clave2027")
    assert relogin.status_code == 200
    assert relogin.json()["user"]["must_change_password"] is False

    # Las sesiones anteriores quedan revocadas.
    old = await client.post("/v1/auth/refresh", cookies={"emc_refresh": cookie_a})
    assert old.status_code == 401


async def test_cambio_password_requiere_sesion(client):
    resp = await client.post("/v1/auth/password/change",
                             json={"current_password": "x", "new_password": "Nueva#Clave2027"})
    assert resp.status_code == 401


async def test_guardia_por_rol(client):
    """Los roles respetan docs/04 §5 (admin tiene acceso amplio; presidencia, lectura)."""
    role_app = FastAPI()
    role_app.add_exception_handler(AppError, app_error_handler)

    @role_app.get("/solo-presidencia")
    async def _presidencia_route(user=Depends(require_roles("presidencia"))):
        return {"ok": True}

    tokens = {}
    for email, password in [
        ("admin@emc.example", "Admin#Emc2027"),
        ("ejecutivo1@emc.example", "Ejec#Emc2027"),
        ("presidencia@emc.example", "Presi#Emc2027"),
    ]:
        resp = await login(client, email, password)
        tokens[email] = resp.json()["access_token"]

    async with AsyncClient(transport=ASGITransport(app=role_app), base_url="http://t") as rc:
        ok = await rc.get("/solo-presidencia",
                          headers={"Authorization": f"Bearer {tokens['presidencia@emc.example']}"})
        denied = await rc.get("/solo-presidencia",
                              headers={"Authorization": f"Bearer {tokens['ejecutivo1@emc.example']}"})
    assert ok.status_code == 200
    assert denied.status_code == 403
    assert denied.json()["code"] == "forbidden"


# --- Restablecimiento de contraseña (docs/03 §2) --------------------------------

async def test_restablecimiento_de_password(client):
    """El enlace firmado cambia la contraseña y revoca sesiones.

    La respuesta de «olvidé mi contraseña» es neutra exista o no el correo
    (docs/04 §8) y el enlace vencido no sirve.
    """
    import uuid

    from sqlalchemy import select

    from app.core.db import session_scope
    from app.models.communication import OutboundMessage
    from app.modules.auth.service import sign_reset_token
    from tests.helpers import create_user, login

    email = f"reset-{uuid.uuid4().hex[:8]}@emc.example"
    await create_user(email=email, role="ejecutivo")

    # Respuesta neutra: el mismo mensaje exista o no el correo.
    resp = await client.post("/v1/auth/password/forgot", json={"email": email})
    assert resp.status_code == 200
    mensaje = resp.json()["message"]
    resp = await client.post("/v1/auth/password/forgot", json={"email": "nadie@emc.example"})
    assert resp.status_code == 200
    assert resp.json()["message"] == mensaje

    # El correo queda en la cola de envíos de n8n.
    async with session_scope() as session:
        queued = (await session.execute(
            select(OutboundMessage).where(OutboundMessage.to_address == email)
        )).scalars().all()
        assert queued, "la solicitud debe encolar el correo de restablecimiento"
        assert any("restablecer" in m.subject.lower() or "restablecer" in m.body.lower()
                   for m in queued)

    # Token vencido → rechazado.
    async with session_scope() as session:
        from app.models.identity import User

        user = (await session.execute(select(User).where(User.email == email))).scalar_one()
        user_id = user.id
    caducado = sign_reset_token(user_id, ttl_seconds=-10)
    resp = await client.post(
        "/v1/auth/password/reset",
        json={"token": caducado, "new_password": "Nueva#Emc2027"},
    )
    assert resp.status_code == 401, resp.text

    # Token válido → cambia la contraseña y revoca sesiones.
    resp = await login(client, email, "Prueba#Emc2027")
    assert resp.status_code == 200
    token = sign_reset_token(user_id)
    resp = await client.post(
        "/v1/auth/password/reset",
        json={"token": token, "new_password": "Nueva#Emc2027"},
    )
    assert resp.status_code == 200, resp.text

    # La contraseña vieja deja de servir y la nueva entra.
    resp = await login(client, email, "Prueba#Emc2027")
    assert resp.status_code == 401
    resp = await login(client, email, "Nueva#Emc2027")
    assert resp.status_code == 200
