"""Punto de entrada de la API FastAPI (Plataforma Comercial EMC).

Fase 0 — Fundamentos: autenticación por rol, salud y guardia interna para n8n.
Fase 1 — Núcleo comercial: usuarios y ejecutivos, ajustes, inventario,
empresas, oportunidades, reservas y ventas, importación, duplicados,
asignación y auditoría (`/v1/admin/*`, `/v1/exec/*`).
Fase 2 — Flujo público: solicitudes con bloqueo y constancia (`/v1/public/*`),
WhatsApp, chat con preguntas frecuentes, avisos, panel del ejecutivo y
endpoints internos para n8n.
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
from app.modules.announcements.router import admin_router as announcements_admin_router
from app.modules.announcements.router import exec_router as announcements_exec_router
from app.modules.assignment.router import router as assignment_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.campaigns.router import router as campaigns_router
from app.modules.companies.router import admin_router as companies_admin_router
from app.modules.companies.router import exec_router as companies_exec_router
from app.modules.dashboard.router import admin_router as dashboard_admin_router
from app.modules.dashboard.router import exec_router as reports_exec_router
from app.modules.dashboard.router import presidencia_router as presidencia_router
from app.modules.documents.router import admin_router as documents_admin_router
from app.modules.documents.router import exec_router as documents_exec_router
from app.modules.documents.router import shared_router as documents_shared_router
from app.modules.duplicates.router import router as duplicates_router
from app.modules.executive.router import router as executive_router
from app.modules.faq.router import router as faq_router
from app.modules.health.router import router as health_router
from app.modules.imports.router import admin_router as imports_admin_router
from app.modules.imports.router import exec_router as imports_exec_router
from app.modules.internal.router import router as internal_router
from app.modules.leads.router import admin_router as leads_admin_router
from app.modules.leads.router import exec_router as leads_exec_router
from app.modules.notifications.router import router as notifications_router
from app.modules.packages.router import router as packages_router
from app.modules.public.router import router as public_router
from app.modules.reservations.router import admin_router as reservations_admin_router
from app.modules.reservations.router import exec_router as reservations_exec_router
from app.modules.settings.router import router as settings_router
from app.modules.stands.router import admin_router as stands_admin_router
from app.modules.stands.router import exec_router as stands_exec_router
from app.modules.templates.router import admin_router as templates_admin_router
from app.modules.templates.router import exec_router as templates_exec_router
from app.modules.templates.router import theme_router as templates_theme_router
from app.modules.users.router import router as users_router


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

    # Rutas de la Fase 1 (núcleo comercial, docs/04 §6.3 y §6.4).
    app.include_router(users_router)
    app.include_router(assignment_router)
    app.include_router(settings_router)
    app.include_router(stands_admin_router)
    app.include_router(stands_exec_router)
    app.include_router(packages_router)
    app.include_router(companies_admin_router)
    app.include_router(companies_exec_router)
    app.include_router(leads_admin_router)
    app.include_router(leads_exec_router)
    app.include_router(reservations_admin_router)
    app.include_router(reservations_exec_router)
    app.include_router(imports_admin_router)
    app.include_router(imports_exec_router)
    app.include_router(duplicates_router)
    app.include_router(documents_admin_router)
    app.include_router(documents_exec_router)
    app.include_router(documents_shared_router)
    app.include_router(templates_admin_router)
    app.include_router(templates_exec_router)
    app.include_router(templates_theme_router)
    app.include_router(campaigns_router)
    app.include_router(audit_router)

    # Rutas de la Fase 2 (flujo público y panel del ejecutivo, docs/04 §6.1 y §6.4).
    app.include_router(public_router)
    app.include_router(faq_router)
    app.include_router(announcements_admin_router)
    app.include_router(announcements_exec_router)
    app.include_router(notifications_router)
    app.include_router(executive_router)
    app.include_router(dashboard_admin_router)
    app.include_router(reports_exec_router)
    app.include_router(presidencia_router)

    @app.get("/", include_in_schema=False)
    async def root() -> dict:
        return {"name": "API Plataforma Comercial EMC", "docs": "/docs", "version": "0.1.0"}

    return app


app = create_app()
