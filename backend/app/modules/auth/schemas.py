"""Esquemas Pydantic del módulo de autenticación."""

import uuid

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class PasswordForgotRequest(BaseModel):
    """Solicitud del enlace de restablecimiento (docs/03 §2)."""

    email: EmailStr


class PasswordResetRequest(BaseModel):
    """Nueva contraseña con el enlace firmado (docs/03 §2)."""

    token: str = Field(min_length=10, max_length=300)
    new_password: str = Field(min_length=10, max_length=128)


class UserOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    must_change_password: bool

    model_config = {"from_attributes": True}


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class MessageResponse(BaseModel):
    message: str
