"""Dependencias de autenticación y autorización por rol (docs/04 §5)."""

import uuid
from collections.abc import Callable

import jwt as pyjwt
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.db import get_session
from app.core.errors import forbidden, token_invalid
from app.models.identity import User
from app.modules.users.repository import UserRepository

# `admin` hereda los permisos de las demás funciones por ser la autoridad máxima.
ROLE_ORDER: dict[str, set[str]] = {
    "admin": {"admin", "ejecutivo", "presidencia"},
    "ejecutivo": {"ejecutivo"},
    "presidencia": {"presidencia"},
}


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> User:
    """Usuario autenticado a partir del JWT `Authorization: Bearer`."""
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise token_invalid("Falta el token de acceso.")
    token = header.removeprefix("Bearer ").strip()
    try:
        payload = security.decode_access_token(token)
    except pyjwt.PyJWTError:
        raise token_invalid() from None
    if payload.get("type") != "access":
        raise token_invalid("Tipo de token no válido.")
    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError):
        raise token_invalid() from None
    user = await UserRepository(session).get_by_id(user_id)
    if user is None or user.status != "activo":
        raise token_invalid("La cuenta ya no está activa.")
    return user


def require_roles(*roles: str) -> Callable:
    """Exige pertenecer a uno de los roles indicados (admin tiene acceso amplio)."""
    allowed = {r for role in roles for r in ROLE_ORDER.get(role, set())}

    async def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise forbidden("Tu rol no permite esta acción.")
        return user

    return _guard
