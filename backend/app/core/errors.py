"""Errores de negocio con formato `application/problem+json` y códigos estables."""

from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class Problem(BaseModel):
    """Cuerpo de error RFC 9457 con `code` estable para el cliente."""

    type: str = "about:blank"
    title: str
    status: int
    code: str
    detail: str = ""
    errors: dict[str, str] = Field(default_factory=dict)


class AppError(Exception):
    """Error de aplicación que el manejador global convierte en problem+json."""

    def __init__(
        self,
        status: int,
        code: str,
        title: str,
        detail: str = "",
        errors: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail or title)
        self.status = status
        self.code = code
        self.title = title
        self.detail = detail
        self.errors = errors or {}

    def to_response(self) -> JSONResponse:
        problem = Problem(
            title=self.title, status=self.status, code=self.code,
            detail=self.detail, errors=self.errors,
        )
        return JSONResponse(
            status_code=self.status,
            content=problem.model_dump(),
            media_type="application/problem+json",
        )


# --- Atajos con códigos estables -------------------------------------------

def invalid_credentials() -> AppError:
    return AppError(401, "invalid_credentials", "Credenciales inválidas",
                    "Correo o contraseña incorrectos.")


def account_locked(retry_after_minutes: int) -> AppError:
    return AppError(423, "account_locked", "Cuenta bloqueada temporalmente",
                    f"Demasiados intentos fallidos. Intenta de nuevo en {retry_after_minutes} minutos.")


def account_inactive() -> AppError:
    return AppError(403, "account_inactive", "Cuenta inactiva",
                    "Tu cuenta está bloqueada o inactiva. Contacta al administrador.")


def token_invalid(detail: str = "Sesión inválida o expirada.") -> AppError:
    return AppError(401, "token_invalid", "Sesión inválida", detail)


def token_reused() -> AppError:
    return AppError(401, "token_reused", "Sesión revocada",
                    "Se detectó reuso de un token de refresco. Inicia sesión nuevamente.")


def forbidden(detail: str = "No tienes permiso para esta acción.") -> AppError:
    return AppError(403, "forbidden", "Acceso denegado", detail)


def not_found(detail: str = "Recurso no encontrado.") -> AppError:
    return AppError(404, "not_found", "No encontrado", detail)


def conflict(code: str, detail: str, errors: dict[str, str] | None = None) -> AppError:
    return AppError(409, code, "Conflicto", detail, errors)


def validation_error(
    errors: dict[str, str],
    detail: str = "Revisa los campos indicados.",
    code: str = "validation_error",
) -> AppError:
    return AppError(422, code, "Datos inválidos", detail, errors)


def internal_key_invalid() -> AppError:
    return AppError(401, "internal_key_invalid", "Clave interna inválida",
                    "La cabecera X-Internal-Key es incorrecta o falta.")


# --- Manejadores registrados en main.py ------------------------------------

async def app_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    error = exc if isinstance(exc, AppError) else AppError(500, "internal_error", "Error interno")
    return error.to_response()


async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    problem = Problem(
        title="Error interno", status=500, code="internal_error",
        detail="Ocurrió un error inesperado. El incidente queda registrado.",
    )
    return JSONResponse(
        status_code=500, content=problem.model_dump(), media_type="application/problem+json"
    )


def problem_response(status: int, code: str, title: str, detail: str = "",
                     errors: dict[str, Any] | None = None) -> JSONResponse:
    problem = Problem(title=title, status=status, code=code, detail=detail,
                      errors=errors or {})
    return JSONResponse(
        status_code=status, content=problem.model_dump(), media_type="application/problem+json"
    )
