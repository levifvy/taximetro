"""Dependencias FastAPI de inyección, autenticación Bearer y RBAC."""

from __future__ import annotations

from typing import Callable, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from taxitech.bootstrap import AppContainer
from taxitech.core.enums import UserRole
from taxitech.core.exceptions import AuthenticationError
from taxitech.core.models import User
from taxitech.services.auth import AuthService
from taxitech.services.payment import PaymentService
from taxitech.services.taximeter import TaximeterService

bearer_scheme = HTTPBearer(auto_error=False)


def get_container(request: Request) -> AppContainer:
    """Obtiene el contenedor de dependencias desde el estado de la aplicación."""
    container: Optional[AppContainer] = getattr(request.app.state, "container", None)
    if container is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio aún no está inicializado.",
        )
    return container


def get_taximeter_service(
    container: AppContainer = Depends(get_container),
) -> TaximeterService:
    """Devuelve el servicio de taxímetro activo."""
    return container.taximeter_service


def get_auth_service(
    container: AppContainer = Depends(get_container),
) -> AuthService:
    """Devuelve el servicio de autenticación activo."""
    return container.auth_service


def get_payment_service(
    container: AppContainer = Depends(get_container),
) -> PaymentService:
    """Devuelve el servicio de pasarela de pago sandbox activo."""
    return container.payment_service


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    auth_service: AuthService = Depends(get_auth_service),
) -> User:
    """Valida el token Bearer y retorna el usuario autenticado."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No autenticado. Se requiere un token Bearer válido.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return auth_service.verify_token(credentials.credentials)
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc) or "Token inválido o expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def require_roles(*allowed: UserRole) -> Callable[[User], User]:
    """Genera una dependencia que exige pertenecer a uno de los roles permitidos."""
    allowed_set = set(allowed)

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para realizar esta acción.",
            )
        return current_user

    return _checker
