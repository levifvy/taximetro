"""Definición de endpoints REST v1 para TaxiTech Solutions."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse

from taxitech.bootstrap import AppContainer
from taxitech.core.enums import PaymentMethod, RideStatus, UserRole
from taxitech.core.exceptions import (
    AuthenticationError,
    InvalidFareConfigError,
    InvalidStatusTransitionError,
    NoActiveRideError,
    PaymentDeclinedError,
    PaymentError,
    PaymentValidationError,
    RideAlreadyActiveError,
    RideAlreadyPaidError,
    RideNotFoundError,
    UserAlreadyExistsError,
)
from taxitech.core.models import Ride, User
from taxitech.infrastructure.repositories.base import format_rides_csv
from taxitech.services.auth import AuthService
from taxitech.services.payment import PaymentService
from taxitech.services.taximeter import TaximeterService

from .dependencies import (
    get_auth_service,
    get_container,
    get_current_user,
    get_payment_service,
    get_taximeter_service,
    require_roles,
)
from .schemas import (
    ChangePasswordRequest,
    CreateUserRequest,
    CurrentRideResponse,
    DailySummaryResponse,
    FareResponse,
    FareUpdateRequest,
    HealthResponse,
    HistoryResponse,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    PayRideRequest,
    PayRideResponse,
    PaymentTransactionResponse,
    RidePaymentsResponse,
    RidePreviewResponse,
    RideResponse,
    RideStatusUpdateRequest,
    UserListResponse,
    UserPublicResponse,
)

router = APIRouter(prefix="/api/v1", tags=["TaxiTech v1"])


def _to_public_user(user: User) -> UserPublicResponse:
    """Proyecta únicamente campos públicos del usuario (sin hash)."""
    return UserPublicResponse(
        username=user.username,
        role=user.role.value,
        full_name=user.full_name,
        created_at=user.created_at.isoformat() if user.created_at else None,
    )


def _find_ride_by_id(container: AppContainer, ride_id: str) -> Optional[Ride]:
    """Busca una carrera por su identificador en el repositorio o carrera activa."""
    repo = container.repository
    getter = getattr(repo, "get_by_id", None)
    if callable(getter):
        found = getter(ride_id)
        if found is not None:
            return found

    current = container.taximeter_service.current_ride
    if current is not None and current.ride_id == ride_id:
        return current

    if not callable(getter):
        for ride in container.taximeter_service.get_history(only_finished=False):
            if ride.ride_id == ride_id:
                return ride
    return None


@router.get("/health", response_model=HealthResponse, tags=["Sistema"])
def health_check(
    container: AppContainer = Depends(get_container),
    service: TaximeterService = Depends(get_taximeter_service),
) -> HealthResponse:
    """Verifica el estado operativo del servicio sin requerir autenticación."""
    fare = service.get_active_fare()
    return HealthResponse(
        status="ok",
        service="taxitech-api",
        version="1.0.0",
        storage=container.storage,
        active_ride=service.current_ride is not None,
        fare=FareResponse(**fare.to_dict()),
    )


@router.post("/auth/login", response_model=LoginResponse, tags=["Autenticación"])
def login(
    payload: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    """Autentica al conductor, pasajero o administrador y emite un token Bearer."""
    try:
        user = auth_service.authenticate(payload.username, payload.password)
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc) or "Credenciales inválidas.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    token = auth_service.create_token(user)
    return LoginResponse(
        access_token=token,
        token_type="bearer",
        username=user.username,
        role=user.role.value,
        full_name=user.full_name,
    )


@router.post(
    "/auth/change-password",
    response_model=MessageResponse,
    tags=["Autenticación"],
)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    """Actualiza la contraseña del usuario autenticado."""
    try:
        auth_service.change_password(
            username=current_user.username,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc) or "Contraseña actual incorrecta.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return MessageResponse(message="Contraseña actualizada correctamente.")


@router.get("/rides/current", response_model=CurrentRideResponse, tags=["Carreras"])
def get_current_ride(
    _user: User = Depends(get_current_user),
    service: TaximeterService = Depends(get_taximeter_service),
) -> CurrentRideResponse:
    """Obtiene la vista en vivo de la carrera activa y el estado de cobro reciente."""
    preview = service.get_current_preview()
    recent_finished = service.get_recent_finished_rides(limit=10)
    last_finished = recent_finished[0] if recent_finished else None
    pending = service.get_pending_payment_ride()

    return CurrentRideResponse(
        active=preview is not None,
        ride=RidePreviewResponse(**preview.to_dict()) if preview is not None else None,
        pending_payment_ride=(
            RideResponse(**pending.to_dict()) if pending is not None else None
        ),
        last_finished_ride=(
            RideResponse(**last_finished.to_dict()) if last_finished is not None else None
        ),
    )


@router.post(
    "/rides/start",
    response_model=RidePreviewResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Carreras"],
)
def start_ride(
    current_user: User = Depends(require_roles(UserRole.DRIVER, UserRole.ADMIN)),
    service: TaximeterService = Depends(get_taximeter_service),
) -> RidePreviewResponse:
    """Inicia una nueva carrera en estado STOPPED con la tarifa vigente."""
    try:
        service.start_ride(driver_username=current_user.username)
    except RideAlreadyActiveError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc) or "Ya existe una carrera activa.",
        ) from exc

    preview = service.get_current_preview()
    if preview is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudo obtener la vista previa de la carrera iniciada.",
        )
    return RidePreviewResponse(**preview.to_dict())


@router.put("/rides/status", response_model=RidePreviewResponse, tags=["Carreras"])
def update_ride_status(
    payload: RideStatusUpdateRequest,
    _user: User = Depends(require_roles(UserRole.DRIVER, UserRole.ADMIN)),
    service: TaximeterService = Depends(get_taximeter_service),
) -> RidePreviewResponse:
    """Cambia el estado de la carrera activa entre STOPPED y MOVING."""
    try:
        target_status = RideStatus(payload.status)
        service.change_status(target_status)
    except NoActiveRideError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc) or "No hay ninguna carrera activa.",
        ) from exc
    except (InvalidStatusTransitionError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc) or "Transición de estado no válida.",
        ) from exc

    preview = service.get_current_preview()
    if preview is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No hay ninguna carrera activa.",
        )
    return RidePreviewResponse(**preview.to_dict())


def _finish_active_ride(service: TaximeterService) -> RideResponse:
    """Lógica común para finalizar la carrera activa."""
    try:
        finished = service.finish_ride()
    except NoActiveRideError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc) or "No hay ninguna carrera activa para finalizar.",
        ) from exc
    return RideResponse(**finished.to_dict())


@router.post("/rides/stop", response_model=RideResponse, tags=["Carreras"])
def stop_ride(
    _user: User = Depends(require_roles(UserRole.DRIVER, UserRole.ADMIN)),
    service: TaximeterService = Depends(get_taximeter_service),
) -> RideResponse:
    """Finaliza y guarda la carrera activa devolviendo el recibo completo."""
    return _finish_active_ride(service)


@router.post("/rides/finish", response_model=RideResponse, tags=["Carreras"])
def finish_ride(
    _user: User = Depends(require_roles(UserRole.DRIVER, UserRole.ADMIN)),
    service: TaximeterService = Depends(get_taximeter_service),
) -> RideResponse:
    """Alias de /rides/stop para finalizar la carrera activa."""
    return _finish_active_ride(service)


@router.get("/rides/history", response_model=HistoryResponse, tags=["Historial"])
def get_ride_history(
    target_date: Optional[date] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _user: User = Depends(get_current_user),
    service: TaximeterService = Depends(get_taximeter_service),
) -> HistoryResponse:
    """Lista las carreras finalizadas junto con el cuadre diario."""
    rides = service.get_history(
        target_date=target_date,
        only_finished=True,
        limit=limit,
        offset=offset,
    )
    summary = service.get_daily_summary(target_date=target_date)
    return HistoryResponse(
        items=[RideResponse(**ride.to_dict()) for ride in rides],
        count=len(rides),
        summary=DailySummaryResponse(**summary.to_dict()),
    )


@router.get("/rides/history/export.csv", tags=["Historial"])
def export_ride_history_csv(
    target_date: Optional[date] = Query(default=None),
    _user: User = Depends(require_roles(UserRole.DRIVER, UserRole.ADMIN)),
    service: TaximeterService = Depends(get_taximeter_service),
) -> Response:
    """Exporta el historial de carreras en formato CSV RFC-4180 (UTF-8) unificado."""
    rides = service.get_history(target_date=target_date, only_finished=True)
    csv_content = format_rides_csv(rides)

    suffix = target_date.isoformat() if target_date is not None else "all"
    filename = f"taxitech_rides_{suffix}.csv"
    return Response(
        content=csv_content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/rides/summary", response_model=DailySummaryResponse, tags=["Historial"])
def get_daily_summary(
    target_date: Optional[date] = Query(default=None),
    _user: User = Depends(get_current_user),
    service: TaximeterService = Depends(get_taximeter_service),
) -> DailySummaryResponse:
    """Devuelve el resumen diario (cuadre de caja) para la fecha indicada."""
    summary = service.get_daily_summary(target_date=target_date)
    return DailySummaryResponse(**summary.to_dict())


@router.get("/payments/sandbox-info", tags=["Pagos"])
def get_payment_sandbox_info(
    _user: User = Depends(get_current_user),
    payment_service: PaymentService = Depends(get_payment_service),
) -> dict[str, Any]:
    """Devuelve los métodos, tarjetas y teléfonos de prueba del sandbox TaxiTech Pay."""
    return payment_service.get_sandbox_info()


@router.post(
    "/rides/{ride_id}/pay",
    response_model=PayRideResponse,
    responses={
        400: {"description": "Datos de pago inválidos"},
        402: {"description": "Pago rechazado por el emisor sandbox"},
        404: {"description": "Carrera no encontrada"},
        409: {"description": "La carrera ya está pagada o no está finalizada"},
    },
    tags=["Pagos"],
)
def pay_ride(
    ride_id: str,
    payload: PayRideRequest,
    _user: User = Depends(get_current_user),
    payment_service: PaymentService = Depends(get_payment_service),
) -> PayRideResponse | JSONResponse:
    """Procesa el cobro de una carrera finalizada en la pasarela sandbox TaxiTech Pay."""
    try:
        ride, tx = payment_service.process_payment(
            ride_id=ride_id,
            method=PaymentMethod(payload.method),
            tip_amount=payload.tip_amount,
            card_number=payload.card_number,
            card_holder=payload.card_holder,
            card_expiry=payload.card_expiry,
            card_cvc=payload.card_cvc,
            bizum_phone=payload.bizum_phone,
            amount_tendered=payload.amount_tendered,
        )
    except RideNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc) or f"No se encontró la carrera '{ride_id}'.",
        ) from exc
    except PaymentDeclinedError as exc:
        return JSONResponse(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            content={
                "detail": str(exc) or "El pago ha sido rechazado.",
                "code": exc.code,
                "transaction": exc.transaction.to_dict() if exc.transaction else None,
            },
        )
    except PaymentValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc) or "Datos de pago no válidos.",
        ) from exc
    except (RideAlreadyPaidError, PaymentError) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc) or "No es posible procesar el pago para esta carrera.",
        ) from exc

    return PayRideResponse(
        ride=RideResponse(**ride.to_dict()),
        transaction=PaymentTransactionResponse(**tx.to_dict()),
    )


@router.get(
    "/rides/{ride_id}/payments",
    response_model=RidePaymentsResponse,
    tags=["Pagos"],
)
def get_ride_payments(
    ride_id: str,
    _user: User = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
    payment_service: PaymentService = Depends(get_payment_service),
) -> RidePaymentsResponse:
    """Lista las transacciones de pago (aprobadas o rechazadas) de una carrera."""
    if _find_ride_by_id(container, ride_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró la carrera '{ride_id}'.",
        )
    txs = payment_service.list_ride_payments(ride_id)
    return RidePaymentsResponse(
        ride_id=ride_id,
        items=[PaymentTransactionResponse(**tx.to_dict()) for tx in txs],
    )


@router.get("/rides/{ride_id}", response_model=RideResponse, tags=["Historial"])
def get_ride_detail(
    ride_id: str,
    _user: User = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> RideResponse:
    """Obtiene el detalle de una carrera concreta por su identificador."""
    ride = _find_ride_by_id(container, ride_id)
    if ride is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró la carrera '{ride_id}'.",
        )
    return RideResponse(**ride.to_dict())


@router.get("/config/fares", response_model=FareResponse, tags=["Configuración"])
def get_fare_config(
    _user: User = Depends(get_current_user),
    service: TaximeterService = Depends(get_taximeter_service),
) -> FareResponse:
    """Consulta la configuración tarifaria activa."""
    fare = service.get_active_fare()
    return FareResponse(**fare.to_dict())


@router.put("/config/fares", response_model=FareResponse, tags=["Configuración"])
def update_fare_config(
    payload: FareUpdateRequest,
    _user: User = Depends(require_roles(UserRole.ADMIN)),
    service: TaximeterService = Depends(get_taximeter_service),
) -> FareResponse:
    """Actualiza las tarifas para las próximas carreras sin reiniciar el servicio."""
    try:
        updated_fare = service.update_fare_config(
            stopped_rate=payload.stopped_rate,
            moving_rate=payload.moving_rate,
            currency=payload.currency,
            speed_threshold_kmh=payload.speed_threshold_kmh,
        )
    except (InvalidFareConfigError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc) or "Configuración tarifaria inválida.",
        ) from exc

    return FareResponse(**updated_fare.to_dict())


@router.get("/admin/users", response_model=UserListResponse, tags=["Administración"])
def list_admin_users(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserListResponse:
    """Lista las cuentas registradas sin exponer hashes ni contraseñas."""
    users = auth_service.list_users()
    public_items = [_to_public_user(user) for user in users]
    return UserListResponse(items=public_items, count=len(public_items))


@router.post(
    "/admin/users",
    response_model=UserPublicResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Administración"],
)
def create_admin_user(
    payload: CreateUserRequest,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserPublicResponse:
    """Crea un nuevo usuario con el rol especificado (solo ADMIN)."""
    try:
        created = auth_service.create_user(
            username=payload.username,
            password=payload.password,
            role=UserRole(payload.role),
            full_name=payload.full_name,
        )
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc) or f"El usuario '{payload.username}' ya existe.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc) or "Datos de usuario inválidos.",
        ) from exc

    return _to_public_user(created)
