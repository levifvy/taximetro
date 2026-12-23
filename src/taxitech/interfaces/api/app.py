"""Fábrica de la aplicación FastAPI para TaxiTech Solutions (TTX-247)."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Optional

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from taxitech.bootstrap import AppContainer, build_container
from taxitech.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    InvalidFareConfigError,
    InvalidStatusTransitionError,
    NoActiveRideError,
    PaymentDeclinedError,
    PaymentError,
    PaymentValidationError,
    RideAlreadyActiveError,
    RideAlreadyPaidError,
    RideNotFoundError,
    TaximeterError,
    UserAlreadyExistsError,
)

from .routes import router as api_v1_router

STATIC_DIR = Path(__file__).parent / "static"

_DEFAULT_CORS_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def _get_cors_origins() -> list[str]:
    """Resuelve los orígenes CORS permitidos desde la configuración de entorno."""
    raw = os.getenv("TAXITECH_CORS_ORIGINS", "").strip()
    if not raw:
        return list(_DEFAULT_CORS_ORIGINS)
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or list(_DEFAULT_CORS_ORIGINS)


def create_app(container: Optional[AppContainer] = None) -> FastAPI:
    """Crea y configura la instancia FastAPI de TaxiTech."""
    owns_container = container is None

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if owns_container:
            storage = os.getenv("TAXITECH_STORAGE", "sql")
            app.state.container = build_container(storage=storage)
        else:
            app.state.container = container

        try:
            yield
        finally:
            if owns_container:
                managed = getattr(app.state, "container", None)
                if managed is not None:
                    managed.close()

    app = FastAPI(
        title="TaxiTech Solutions API",
        description=(
            "API REST v1, RBAC (DRIVER/PASSENGER/ADMIN), Pasarela TaxiTech Pay Sandbox "
            "y Dashboard Web responsive con modo claro/oscuro (TTX-247)."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    if not owns_container:
        app.state.container = container

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_get_cors_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(RideAlreadyActiveError)
    @app.exception_handler(NoActiveRideError)
    @app.exception_handler(RideAlreadyPaidError)
    @app.exception_handler(UserAlreadyExistsError)
    async def handle_conflict_error(_request: Request, exc: TaximeterError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @app.exception_handler(RideNotFoundError)
    async def handle_not_found_error(_request: Request, exc: RideNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(AuthorizationError)
    async def handle_forbidden_error(_request: Request, exc: AuthorizationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": str(exc)},
        )

    @app.exception_handler(PaymentDeclinedError)
    async def handle_payment_declined(
        _request: Request,
        exc: PaymentDeclinedError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            content={
                "detail": str(exc),
                "code": exc.code,
                "transaction": exc.transaction.to_dict() if exc.transaction else None,
            },
        )

    @app.exception_handler(PaymentValidationError)
    @app.exception_handler(InvalidStatusTransitionError)
    @app.exception_handler(InvalidFareConfigError)
    async def handle_bad_request_error(_request: Request, exc: TaximeterError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc)},
        )

    @app.exception_handler(PaymentError)
    async def handle_payment_error(_request: Request, exc: PaymentError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @app.exception_handler(AuthenticationError)
    async def handle_auth_error(_request: Request, exc: AuthenticationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": str(exc)},
            headers={"WWW-Authenticate": "Bearer"},
        )

    @app.exception_handler(TaximeterError)
    async def handle_domain_error(_request: Request, exc: TaximeterError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc)},
        )

    app.include_router(api_v1_router)

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/favicon.ico", include_in_schema=False)
    def serve_favicon() -> FileResponse:
        """Sirve el favicon ICO corporativo en la raíz."""
        return FileResponse(STATIC_DIR / "favicon.ico", media_type="image/x-icon")

    @app.get("/", include_in_schema=False)
    def serve_dashboard() -> FileResponse:
        """Sirve la aplicación web offline de cabina, pasajero y gestión de flota."""
        return FileResponse(STATIC_DIR / "index.html")

    return app
