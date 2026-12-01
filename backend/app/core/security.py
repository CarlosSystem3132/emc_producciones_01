"""Seguridad: Argon2id, JWT de acceso y tokens de refresco rotativos."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from argon2.low_level import Type

from app.core.config import get_settings

# Argon2id con parámetros por defecto del paquete (OWASP: memoria 19 MiB, 2 iteraciones).
_hasher = PasswordHasher(type=Type.ID)

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """Genera el hash Argon2id de una contraseña."""
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verifica una contraseña contra su hash. Devuelve False ante cualquier fallo."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    """Resumen SHA-256 de un token de refresco (nunca se almacena el token en claro)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(user_id: uuid.UUID, role: str) -> tuple[str, int]:
    """Crea un JWT de acceso corto. Devuelve (token, segundos de vigencia)."""
    settings = get_settings()
    expires_minutes = settings.jwt_access_minutes
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)
    return token, expires_minutes * 60


def decode_access_token(token: str) -> dict:
    """Decodifica y valida un JWT de acceso. Lanza `jwt.PyJWTError` si no es válido."""
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})


def create_refresh_token() -> tuple[str, str, datetime]:
    """Crea un token de refresco opaco. Devuelve (token, hash, expiración)."""
    settings = get_settings()
    token = secrets.token_urlsafe(48)
    expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_days)
    return token, hash_token(token), expires_at


def password_is_strong(password: str) -> bool:
    """Política de contraseñas: mínimo 10 caracteres con mayúscula, minúscula y número."""
    if len(password) < 10:
        return False
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    return has_upper and has_lower and has_digit
