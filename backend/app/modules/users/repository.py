"""Persistencia de usuarios y perfiles de ejecutivo (capa de repositorio única)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity import ExecutiveProfile, User


class UserRepository:
    """Consultas sobre `users` y `executive_profiles`. Sin lógica de negocio."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_profile(self, user_id: uuid.UUID) -> ExecutiveProfile | None:
        return await self.session.get(ExecutiveProfile, user_id)

    async def list_active_executives(self) -> list[User]:
        result = await self.session.execute(
            select(User).where(User.role == "ejecutivo", User.status == "activo")
        )
        return list(result.scalars().all())
