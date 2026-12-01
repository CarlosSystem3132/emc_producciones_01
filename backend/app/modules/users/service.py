"""Gestión de usuarios y ejecutivos (docs/03 §3.8).

Bloquear o desactivar a un ejecutivo deja sus oportunidades abiertas dentro del
alcance de la redistribución y alerta al administrador (AF-12, docs/04 §3.7).
"""

import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.audit import write_audit
from app.core.errors import conflict, not_found, validation_error
from app.models.commercial import Lead
from app.models.identity import ExecutiveProfile, User
from app.modules.assignment.service import OPEN_STAGES
from app.modules.notifications.service import notify_admins

TEMP_PASSWORD_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"


def generate_temp_password() -> str:
    """Contraseña temporal legible (una sola vez visible)."""
    body = "".join(secrets.choice(TEMP_PASSWORD_ALPHABET) for _ in range(10))
    return f"Emc#{body}"


async def create_user(
    session: AsyncSession,
    *,
    email: str,
    full_name: str,
    role: str,
    password: str | None = None,
    by_user: uuid.UUID | None = None,
    profile: dict | None = None,
) -> tuple[User, str]:
    """Crea un usuario. Con rol ejecutivo exige WhatsApp en el perfil (E.164)."""
    if role not in ("admin", "ejecutivo", "presidencia"):
        raise validation_error({"role": "Rol no válido."})
    existing = await session.execute(select(User).where(User.email == email.lower()))
    if existing.scalar_one_or_none() is not None:
        raise conflict("user_exists", "Ya existe un usuario con ese correo.")
    if role == "ejecutivo":
        profile = profile or {}
        if not (profile.get("whatsapp_e164") or "").strip():
            raise validation_error({"whatsapp_e164": "El WhatsApp del ejecutivo es obligatorio."})

    temp_password = password or generate_temp_password()
    user = User(
        email=email.lower(),
        password_hash=security.hash_password(temp_password),
        full_name=full_name.strip(),
        role=role,
        status="activo",
        must_change_password=True,
    )
    session.add(user)
    await session.flush()
    if role == "ejecutivo":
        session.add(ExecutiveProfile(
            user_id=user.id,
            display_name=full_name.strip(),
            job_title=(profile or {}).get("job_title") or "",
            experience=(profile or {}).get("experience") or "",
            whatsapp_e164=(profile or {}).get("whatsapp_e164") or "",
            public_email=(profile or {}).get("public_email") or None,
            accepts_assignments=(profile or {}).get("accepts_assignments", True),
            sales_goal=(profile or {}).get("sales_goal"),
        ))
        await session.flush()
    await write_audit(
        session, action="usuario_creado", entity="users", entity_id=user.id,
        actor_user_id=by_user, diff={"role": role, "email": user.email},
    )
    return user, temp_password


async def set_status(
    session: AsyncSession,
    user: User,
    status: str,
    *,
    by_user: uuid.UUID | None,
    reason: str = "",
) -> int:
    """Cambia el estado del usuario. Devuelve sus oportunidades abiertas afectadas."""
    if status not in ("activo", "bloqueado", "inactivo"):
        raise validation_error({"status": "Estado no válido."})
    previous = user.status
    user.status = status
    affected = 0
    if status != "activo":
        # Sus oportunidades quedan dentro del alcance de la redistribución
        # y el administrador recibe la alerta (docs/04 §3.7).
        result = await session.execute(
            select(func.count()).select_from(Lead).where(
                Lead.executive_id == user.id, Lead.stage.in_(OPEN_STAGES)
            )
        )
        affected = result.scalar() or 0
        if affected:
            await notify_admins(
                session,
                kind="ejecutivo_bloqueado_con_oportunidades",
                payload={"user": user.email, "oportunidades": affected},
                dedup_key=f"ejecutivo_bloqueado:{user.id}:{status}",
            )
        # Revoca las sesiones abiertas de la cuenta.
        from app.modules.auth.repository import RefreshTokenRepository

        await RefreshTokenRepository(session).revoke_all_for_user(user.id)
    await write_audit(
        session, action="usuario_estado", entity="users", entity_id=user.id,
        actor_user_id=by_user,
        diff={"from": previous, "to": status, "reason": reason,
              "oportunidades_abiertas": affected},
    )
    await session.flush()
    return affected


async def reset_password(
    session: AsyncSession, user: User, *, by_user: uuid.UUID | None
) -> str:
    """Genera contraseña temporal y revoca las sesiones del usuario."""
    from app.modules.auth.repository import RefreshTokenRepository

    temp_password = generate_temp_password()
    user.password_hash = security.hash_password(temp_password)
    user.must_change_password = True
    user.failed_logins = 0
    user.locked_until = None
    await RefreshTokenRepository(session).revoke_all_for_user(user.id)
    await write_audit(
        session, action="password_restablecida", entity="users", entity_id=user.id,
        actor_user_id=by_user,
    )
    await session.flush()
    return temp_password


async def update_profile(
    session: AsyncSession, user: User, data: dict, *, by_user: uuid.UUID | None
) -> ExecutiveProfile | None:
    """Actualiza el perfil del ejecutivo (el WhatsApp se valida antes de cambiar).

    Si el usuario es ejecutivo y aún no tiene perfil, lo crea (exige WhatsApp).
    """
    profile = await session.get(ExecutiveProfile, user.id)
    if profile is None:
        if user.role != "ejecutivo":
            raise not_found("El usuario no tiene perfil de ejecutivo.")
        from app.modules.companies.service import normalize_phone

        normalized = normalize_phone(data.get("whatsapp_e164"))
        if normalized is None:
            raise validation_error({"whatsapp_e164": "WhatsApp inválido (requiere prefijo)."})
        profile = ExecutiveProfile(
            user_id=user.id,
            display_name=(data.get("display_name") or user.full_name).strip(),
            job_title=data.get("job_title") or "",
            experience=data.get("experience") or "",
            whatsapp_e164=normalized,
            public_email=data.get("public_email") or None,
            accepts_assignments=bool(data.get("accepts_assignments", True)),
            sales_goal=data.get("sales_goal"),
        )
        session.add(profile)
        await session.flush()
        await write_audit(
            session, action="perfil_actualizado", entity="users", entity_id=user.id,
            actor_user_id=by_user,
        )
        return profile
    from app.modules.companies.service import normalize_phone

    if "whatsapp_e164" in data:
        normalized = normalize_phone(data.get("whatsapp_e164"))
        if normalized is None:
            raise validation_error({"whatsapp_e164": "WhatsApp inválido (requiere prefijo)."})
        profile.whatsapp_e164 = normalized
    for field in ("display_name", "job_title", "experience", "public_email"):
        if field in data and data[field] is not None:
            setattr(profile, field, data[field])
    if "accepts_assignments" in data:
        profile.accepts_assignments = bool(data["accepts_assignments"])
    if "sales_goal" in data:
        profile.sales_goal = data["sales_goal"]
    await write_audit(
        session, action="perfil_actualizado", entity="users", entity_id=user.id,
        actor_user_id=by_user,
    )
    await session.flush()
    return profile
