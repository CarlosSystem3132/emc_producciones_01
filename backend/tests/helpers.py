"""Utilidades comunes de las pruebas funcionales."""

import uuid

from app.core import security
from app.core.config import get_settings
from app.core.db import session_scope
from app.models.identity import User

DEFAULT_PASSWORD = "Prueba#Emc2027"


def refresh_cookie_from(response) -> str | None:
    """Extrae el valor de la cookie de refresco de la respuesta (None si se borró)."""
    name = get_settings().refresh_cookie_name
    for header in response.headers.get_list("set-cookie"):
        if header.startswith(f"{name}="):
            value = header.split(";", 1)[0].split("=", 1)[1]
            return value or None
    return None


async def create_user(
    email: str | None = None,
    *,
    password: str = DEFAULT_PASSWORD,
    role: str = "ejecutivo",
    status: str = "activo",
    must_change_password: bool = False,
) -> str:
    """Crea un usuario de prueba directamente en la base. Devuelve su correo."""
    email = email or f"test-{uuid.uuid4().hex[:12]}@emc.example"
    async with session_scope() as session:
        session.add(User(
            email=email,
            password_hash=security.hash_password(password),
            full_name="Usuario de prueba",
            role=role,
            status=status,
            must_change_password=must_change_password,
        ))
    return email


async def login(client, email: str, password: str = DEFAULT_PASSWORD):
    return await client.post("/v1/auth/login", json={"email": email, "password": password})
