"""Router de autenticación: login, refresh rotativo, logout, /me, cambio y
restablecimiento de contraseña.

La cookie de refresco es httpOnly (docs/04 §8); el JWT de acceso viaja en el cuerpo
y en la cabecera `Authorization: Bearer` de las siguientes peticiones. El
restablecimiento usa un enlace firmado con `SIGNING_SECRET` (docs/03 §2).
"""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session
from app.core.deps import get_current_user
from app.models.identity import User
from app.modules.auth.schemas import (
    LoginRequest,
    LoginResponse,
    MessageResponse,
    PasswordChangeRequest,
    PasswordForgotRequest,
    PasswordResetRequest,
    UserOut,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/v1/auth", tags=["autenticación"])


# --- Cookies (única capa que las manipula) ---------------------------------

def set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=token,
        max_age=settings.refresh_days * 24 * 3600,
        path=settings.refresh_cookie_path,
        domain=settings.cookie_domain or None,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        domain=settings.cookie_domain or None,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def read_refresh_cookie(request: Request) -> str | None:
    return request.cookies.get(get_settings().refresh_cookie_name)


def _client_meta(request: Request) -> tuple[str | None, str | None]:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    return ua, ip


# --- Endpoints ---------------------------------------------------------------

@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> LoginResponse:
    """Inicia sesión. Tras 5 intentos fallidos la cuenta se bloquea 15 minutos."""
    ua, ip = _client_meta(request)
    session_tokens = await AuthService(session).login(payload.email, payload.password, ua, ip)
    set_refresh_cookie(response, session_tokens.refresh_token)
    return LoginResponse(
        access_token=session_tokens.access_token,
        expires_in=session_tokens.access_expires_in,
        user=UserOut.model_validate(session_tokens.user),
    )


@router.post("/refresh", response_model=LoginResponse)
async def refresh(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> LoginResponse:
    """Rotación del refresh token: el token usado deja de ser válido y se emite uno nuevo."""
    presented = read_refresh_cookie(request)
    ua, ip = _client_meta(request)
    session_tokens = await AuthService(session).refresh(presented or "", ua, ip)
    set_refresh_cookie(response, session_tokens.refresh_token)
    return LoginResponse(
        access_token=session_tokens.access_token,
        expires_in=session_tokens.access_expires_in,
        user=UserOut.model_validate(session_tokens.user),
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    """Cierra la sesión actual (idempotente)."""
    await AuthService(session).logout(read_refresh_cookie(request))
    clear_refresh_cookie(response)
    return MessageResponse(message="Sesión cerrada.")


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)) -> UserOut:
    """Datos del usuario autenticado (incluye `must_change_password`)."""
    return UserOut.model_validate(user)


@router.post("/password/change", response_model=MessageResponse)
async def change_password(
    payload: PasswordChangeRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    """Cambia la contraseña y revoca las demás sesiones del usuario."""
    await AuthService(session).change_password(
        user, payload.current_password, payload.new_password
    )
    return MessageResponse(message="Contraseña actualizada.")


@router.post("/password/forgot", response_model=MessageResponse)
async def forgot_password(
    payload: PasswordForgotRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    """Envía el enlace de restablecimiento (docs/03 §2).

    La respuesta es **siempre neutra** (exista o no el correo) para no revelar
    qué direcciones están registradas (docs/04 §8). Se limita la tasa por IP.
    """
    from app.core.rate_limit import check_rate

    ip = request.client.host if request.client else "unknown"
    check_rate(f"auth:forgot:{ip}", limit=5, window_seconds=900)
    await AuthService(session).request_password_reset(payload.email)
    await session.commit()
    return MessageResponse(
        message="Si el correo está registrado, recibirás un enlace para restablecer tu contraseña."
    )


@router.post("/password/reset", response_model=MessageResponse)
async def reset_password(
    payload: PasswordResetRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    """Aplica la nueva contraseña con el enlace firmado (docs/03 §2)."""
    from app.core.rate_limit import check_rate

    ip = request.client.host if request.client else "unknown"
    check_rate(f"auth:reset:{ip}", limit=10, window_seconds=900)
    await AuthService(session).reset_password(payload.token, payload.new_password)
    await session.commit()
    return MessageResponse(message="Contraseña restablecida. Ya puedes iniciar sesión.")
