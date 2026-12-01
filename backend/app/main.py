"""Punto de entrada de la API FastAPI (Plataforma Comercial EMC).

Fase 0 — Fundamentos: autenticación por rol, salud y guardia interna para n8n.
El resto de módulos se incorporan por fases (docs/09 §1).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.db import dispose_engine
from app.core.errors import (
    AppError,
    app_error_handler,
    problem_response,
    unhandled_error_handler,
)
from app.core.logging import configure_logging
from app.modules.auth.router import router as auth_router
from app.modules.health.router import router as health_router
from app.modules.internal.router import router as internal_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level, json_logs=settings.is_production)
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="API Plataforma Comercial EMC — Expo El Alto 2027",
        version="0.1.0",
        description=(
            "API de gestión comercial y reservas de stands. "
            "Documentación del proyecto: docs/ en el repositorio."
        ),
        lifespan=lifespan,
    )

    # CORS estricto: solo los orígenes declarados (docs/02 §1.3).
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Internal-Key"],
        )

    # Errores con formato application/problem+json y códigos estables (docs/04 §6).
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = {
            ".".join(str(part) for part in err.get("loc", ()) if part != "body"): err.get("msg", "")
            for err in exc.errors()
        }
        return problem_response(422, "validation_error", "Datos inválidos",
                                "Revisa los campos indicados.", errors)

    # Rutas de la Fase 0.
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(internal_router)

    @app.get("/", include_in_schema=False)
    async def root() -> dict:
        return {"name": "API Plataforma Comercial EMC", "docs": "/docs", "version": "0.1.0"}

    return app


app = create_app()
