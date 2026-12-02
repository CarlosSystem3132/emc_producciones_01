"""Lógica de autenticación: login con bloqueo, refresh rotativo y cambio de contraseña.

Reglas de seguridad (docs/04 §8):
- Argon2id + JWT corto (15 min) + refresh rotativo en cookie httpOnly.
- Bloqueo de 15 minutos tras 5 intentos fallidos.
- Cambio de contraseña obligatorio en el primer ingreso.
- Reuso de un refresh token revocado → se revocan todas las sesiones del usuario.
"""

import hashlib
import hmac
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.audit import write_audit
from app.core.config import get_settings
from app.core.errors import (
    account_inactive,
    account_locked,
    invalid_credentials,
    token_invalid,
    token_reused,
    validation_error,
)
from app.models.identity import User
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.users.repository import UserRepository

MAX_FAILED_LOGINS = 5

# Vigencia del enlace de restablecimiento (docs/03 §2).
RESET_TTL_SECONDS = 3600


def sign_reset_token(user_id: uuid.UUID, ttl_seconds: int = RESET_TTL_SECONDS) -> str:
    """Token firmado `{user_id}.{expira}.{firma}` para restablecer la contraseña.

    Usa la misma construcción que `documents.service.sign_document_token`: sin
    tabla nueva, con HMAC sobre `SIGNING_SECRET` y vencimiento explícito.
    """
    expires = int(time.time()) + ttl_seconds
    payload = f"{user_id}:{expires}"
    signature = hmac.new(
        get_settings().signing_secret.encode(), payload.encode(), hashlib.sha256
    ).hexdigest()
    return f"{user_id}.{expires}.{signature}"


def verify_reset_token(token: str) -> uuid.UUID:
    """Verifica firma y vencimiento; devuelve el id del usuario (error si no)."""
    try:
        id_part, expires_part, signature = token.split(".")
        user_id = uuid.UUID(id_part)
        expires = int(expires_part)
    except (ValueError, AttributeError):
        raise token_invalid() from None
    payload = f"{user_id}:{expires}"
    expected = hmac.new(
        get_settings().signing_secret.encode(), payload.encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(signature, expected) or expires < int(time.time()):
        raise token_invalid()
    return user_id


@dataclass
class SessionTokens:
    """Resultado del inicio de sesión o del refresco."""

    user: User
    access_token: str
    access_expires_in: int
    refresh_token: str
    refresh_expires_at: datetime


class AuthService:
    """Flujos de autenticación. No maneja HTTP ni cookies (eso vive en el router)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.tokens = RefreshTokenRepository(session)

    async def login(
        self, email: str, password: str, user_agent: str | None, ip: str | None
    ) -> SessionTokens:
        user = await self.users.get_by_email(email)
        if user is not None:
            # El bloqueo se comprueba ANTES de verificar la contraseña para no
            # crear un oráculo de contraseñas durante el bloqueo.
            self._ensure_not_locked(user)
        if user is None or not security.verify_password(user.password_hash, password):
            if user is not None:
                await self._register_failed_login(user)
            raise invalid_credentials()
        if user.status != "activo":
            raise account_inactive()

        # Éxito: restablecer contadores y registrar acceso.
        user.failed_logins = 0
        user.locked_until = None
        user.last_login_at = datetime.now(UTC)
        return await self._issue_session(user, user_agent, ip)

    async def refresh(
        self, presented_token: str, user_agent: str | None, ip: str | None
    ) -> SessionTokens:
        row = await self.tokens.get_by_hash(security.hash_token(presented_token))
        if row is None:
            raise token_invalid()
        if row.revoked_at is not None:
            # Reuso de un token ya rotado: posible robo → se revoca toda la familia.
            await self.tokens.revoke_all_for_user(row.user_id)
            await write_audit(
                self.session, action="refresh_token_reusado", entity="users",
                entity_id=row.user_id, actor_kind="sistema", actor_user_id=row.user_id,
            )
            # La revocación debe persistir aunque la petición termine en error.
            await self.session.commit()
            raise token_reused()
        if row.expires_at <= datetime.now(UTC):
            raise token_invalid("La sesión expiró. Inicia sesión nuevamente.")

        user = await self.users.get_by_id(row.user_id)
        if user is None or user.status != "activo":
            raise token_invalid("La cuenta ya no está activa.")

        await self.tokens.revoke(row)  # rotación: el token viejo deja de servir
        return await self._issue_session(user, user_agent, ip)

    async def logout(self, presented_token: str | None) -> None:
        if not presented_token:
            return
        row = await self.tokens.get_by_hash(security.hash_token(presented_token))
        if row is not None and row.revoked_at is None:
            await self.tokens.revoke(row)

    async def change_password(
        self, user: User, current_password: str, new_password: str
    ) -> None:
        if not security.verify_password(user.password_hash, current_password):
            raise validation_error({"current_password": "La contraseña actual no es correcta."})
        await self._set_password(user, new_password, action="password_changed")

    async def request_password_reset(self, email: str) -> bool:
        """Solicita el enlace de restablecimiento (docs/03 §2).

        Devuelve `True` si el correo existe. La respuesta HTTP es siempre
        neutra para no revelar qué correos están registrados (docs/04 §8).
        """
        user = await self.users.get_by_email(email)
        if user is None or user.status != "activo":
            return False
        token = sign_reset_token(user.id)
        base = get_settings().panel_url.rstrip("/")
        link = f"{base}/panel/restablecer?token={token}"
        from app.modules.outbound.service import queue_message

        await queue_message(
            self.session,
            kind="interno",
            to_address=user.email,
            idempotency_key=f"password_reset:{user.id}:{token.split('.')[1]}",
            subject="Restablece tu contraseña — EXPOINCO 2027",
            body=(
                f"Hola {user.full_name},\n\n"
                f"Recibimos una solicitud para restablecer tu contraseña.\n"
                f"Enlace válido por 1 hora: {link}\n\n"
                f"Si no fuiste tú, ignora este correo."
            ),
        )
        return True

    async def reset_password(self, token: str, new_password: str) -> User:
        """Aplica la nueva contraseña con el enlace firmado y revoca sesiones."""
        user_id = verify_reset_token(token)
        user = await self.session.get(User, user_id)
        if user is None or user.status != "activo":
            raise token_invalid()
        await self._set_password(user, new_password, action="password_reset")
        return user

    async def _set_password(self, user: User, new_password: str, *, action: str) -> None:
        if not security.password_is_strong(new_password):
            raise validation_error({
                "new_password": "Mínimo 10 caracteres con mayúscula, minúscula y número."
            })
        user.password_hash = security.hash_password(new_password)
        user.must_change_password = False
        revoked = await self.tokens.revoke_all_for_user(user.id)
        await write_audit(
            self.session, action=action, entity="users", entity_id=user.id,
            actor_user_id=user.id, diff={"sesiones_revocadas": revoked},
        )

    # --- Internos -----------------------------------------------------------

    def _ensure_not_locked(self, user: User) -> None:
        if user.locked_until is not None and user.locked_until > datetime.now(UTC):
            remaining = int((user.locked_until - datetime.now(UTC)).total_seconds() / 60) + 1
            raise account_locked(remaining)

    async def _register_failed_login(self, user: User) -> None:
        settings = get_settings()
        user.failed_logins = (user.failed_logins or 0) + 1
        if user.failed_logins >= MAX_FAILED_LOGINS:
            user.locked_until = datetime.now(UTC) + timedelta(
                minutes=settings.lockout_minutes
            )
            user.failed_logins = 0
        # El contador y el bloqueo deben persistir aunque la petición termine en error.
        await self.session.commit()

    async def _issue_session(
        self, user: User, user_agent: str | None, ip: str | None
    ) -> SessionTokens:
        access_token, access_expires_in = security.create_access_token(user.id, user.role)
        refresh_token, token_hash, refresh_expires_at = security.create_refresh_token()
        await self.tokens.create(
            user.id, token_hash, refresh_expires_at,
            user_agent=(user_agent or "")[:255] or None, ip=ip,
        )
        return SessionTokens(
            user=user,
            access_token=access_token,
            access_expires_in=access_expires_in,
            refresh_token=refresh_token,
            refresh_expires_at=refresh_expires_at,
        )
