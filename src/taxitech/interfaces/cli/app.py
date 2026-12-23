"""Interactive command-line interface (CLI) for TaxiTech Solutions (TTX-247)."""

from __future__ import annotations

import getpass
import sys
from datetime import datetime
from typing import Callable, Optional

from taxitech.core.enums import RideStatus
from taxitech.core.exceptions import (
    AuthenticationError,
    InvalidFareConfigError,
    InvalidStatusTransitionError,
    NoActiveRideError,
    RideAlreadyActiveError,
    TaximeterError,
)
from taxitech.core.models import DailySummary, Fare, Ride, RidePreview, User
from taxitech.services.auth import AuthService
from taxitech.services.taximeter import TaximeterService


_MAX_LOGIN_ATTEMPTS = 3
_SEPARATOR = "=" * 62
_SUB_SEPARATOR = "-" * 62

_STATUS_LABELS: dict[RideStatus, str] = {
    RideStatus.STOPPED: "PARADO",
    RideStatus.MOVING: "EN MOVIMIENTO",
    RideStatus.FINISHED: "FINALIZADA",
}


def _reconfigure_utf8_streams() -> None:
    """Safely configure stdout/stderr to UTF-8 on Windows consoles and pipes."""
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _format_duration(seconds: float) -> str:
    """Format seconds as MM:SS (or HH:MM:SS when >= 1 hour)."""
    total = max(0, int(round(seconds)))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _format_money(amount: float, currency: str = "EUR") -> str:
    """Format monetary amount with 2 decimal places and currency symbol."""
    symbol = "€" if currency.upper() == "EUR" else currency.upper()
    return f"{amount:.2f} {symbol}"


class CLIApp:
    """Interactive Spanish CLI for operating the digital taximeter."""

    def __init__(
        self,
        service: TaximeterService,
        auth_service: Optional[AuthService] = None,
        require_auth: bool = True,
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
    ) -> None:
        self._service = service
        self._auth_service = auth_service
        self._require_auth = require_auth and auth_service is not None
        self._input_fn = input_fn
        self._output_fn = output_fn
        self.current_user: Optional[User] = None

    def _active_username(self) -> str:
        return self.current_user.username if self.current_user is not None else "taxista"

    def _emit(self, message: str = "") -> None:
        self._output_fn(message)

    def _prompt(self, prompt_text: str) -> str:
        return self._input_fn(prompt_text)

    def _prompt_password(self, prompt_text: str) -> str:
        if (
            self._input_fn is input
            and sys.stdin is not None
            and hasattr(sys.stdin, "isatty")
            and sys.stdin.isatty()
        ):
            return getpass.getpass(prompt_text)
        return self._input_fn(prompt_text)

    def _print_banner(self) -> None:
        fare = self._service.get_active_fare()
        self._emit(_SEPARATOR)
        self._emit("🚖  TAXITECH SOLUTIONS — TAXÍMETRO DIGITAL (TTX-247)")
        self._emit(_SEPARATOR)
        self._emit(
            f"Tarifa activa: Parado {_format_money(fare.stopped_rate, fare.currency)}/s  |  "
            f"En movimiento {_format_money(fare.moving_rate, fare.currency)}/s"
        )
        self._emit(
            "Guía rápida: inicie una carrera (1), alterne entre movimiento (2) y "
            "parado (3),"
        )
        self._emit(
            "y finalice para emitir el recibo en euros (4). No se requiere documentación externa."
        )
        self._emit(_SEPARATOR)

    def _print_help(self) -> None:
        self._emit("\nComandos disponibles (número o palabra, sin distinción de mayúsculas):")
        self._emit("  [1] / start / iniciar                  -> Iniciar nueva carrera")
        self._emit("  [2] / move / mover / marcha            -> Cambiar a EN MOVIMIENTO")
        self._emit("  [3] / stop / parar / parado            -> Cambiar a PARADO (semáforo)")
        self._emit("  [4] / finish / fin / finalizar / cobrar -> Finalizar carrera y emitir recibo")
        self._emit("  [5] / history / historial              -> Ver carreras finalizadas de hoy")
        self._emit("  [6] / summary / resumen / caja         -> Ver cuadre de caja del día")
        self._emit("  [7] / fares / tarifas                  -> Ver o actualizar tarifas activas")
        self._emit("  [8] / lock / bloquear                  -> Bloquear terminal y re-autenticar")
        self._emit("  [?] / help / ayuda                     -> Mostrar esta ayuda")
        self._emit("  [0] / exit / salir / quit              -> Salir del taxímetro")
        self._emit("")

    def _print_status_header(self) -> None:
        preview = self._service.get_current_preview()
        fare = self._service.get_active_fare()
        self._emit(f"\n{_SUB_SEPARATOR}")
        if preview is None:
            self._emit(
                f"Estado: LIBRE  |  Conductor: {self._active_username()}  |  "
                f"Tarifas: P {_format_money(fare.stopped_rate, fare.currency)}/s · "
                f"M {_format_money(fare.moving_rate, fare.currency)}/s"
            )
        else:
            status_label = _STATUS_LABELS.get(preview.status, preview.status.value)
            currency = preview.fare.currency
            self._emit(
                f"Carrera: {preview.ride_id}  |  Estado: {status_label}  |  "
                f"Tiempo: {_format_duration(preview.total_duration_seconds)}"
            )
            self._emit(
                f"  Parado: {_format_duration(preview.stopped_seconds)} "
                f"({_format_money(preview.stopped_cost, currency)})  |  "
                f"Movimiento: {_format_duration(preview.moving_seconds)} "
                f"({_format_money(preview.moving_cost, currency)})"
            )
            self._emit(
                f"  Tarifa actual: {_format_money(preview.current_rate, currency)}/s  |  "
                f"Importe en curso: {_format_money(preview.total_cost, currency)}"
            )
        self._emit(
            "Opciones: [1] Iniciar  [2] Mover  [3] Parar  [4] Finalizar  "
            "[5] Historial  [6] Caja  [7] Tarifas  [8] Bloquear  [?] Ayuda  [0] Salir"
        )
        self._emit(_SUB_SEPARATOR)

    def _authenticate(self) -> bool:
        """Prompt user credentials up to _MAX_LOGIN_ATTEMPTS times."""
        if self._auth_service is None:
            return True

        self._emit("\n🔐 Autenticación requerida")
        self._emit("   (Demo: taxista / taxitech2025  ·  admin / admin2025)")
        for attempt in range(1, _MAX_LOGIN_ATTEMPTS + 1):
            try:
                username = self._prompt("Usuario: ").strip()
                password = self._prompt_password("Contraseña: ")
            except (EOFError, KeyboardInterrupt):
                self._emit("\nSalida cancelada por el usuario.")
                return False

            try:
                user = self._auth_service.authenticate(username, password)
            except AuthenticationError as exc:
                remaining = _MAX_LOGIN_ATTEMPTS - attempt
                self._emit(f"❌ {exc}")
                if remaining > 0:
                    self._emit(f"   Intentos restantes: {remaining}")
                continue

            self.current_user = user
            self._emit(
                f"✅ Sesión iniciada como {user.full_name} ({user.username} · {user.role.value})."
            )
            return True

        self._emit("🚫 Número máximo de intentos alcanzado. Cerrando terminal.")
        return False

    def _print_receipt(self, ride: Ride) -> None:
        currency = ride.fare.currency
        end_str = ride.end_time.strftime("%Y-%m-%d %H:%M:%S") if ride.end_time else "-"
        start_str = ride.start_time.strftime("%Y-%m-%d %H:%M:%S")
        self._emit("")
        self._emit(_SEPARATOR)
        self._emit("🧾  RECIBO DE CARRERA — TAXITECH SOLUTIONS")
        self._emit(_SUB_SEPARATOR)
        self._emit(f"  ID Carrera:       {ride.ride_id}")
        self._emit(f"  Conductor:        {ride.driver_username}")
        self._emit(f"  Inicio:           {start_str}")
        self._emit(f"  Fin:              {end_str}")
        self._emit(
            f"  Tiempo parado:    {_format_duration(ride.stopped_seconds)} "
            f"({ride.stopped_seconds:.1f}s @ {_format_money(ride.fare.stopped_rate, currency)}/s)"
        )
        self._emit(
            f"  Tiempo en marcha: {_format_duration(ride.moving_seconds)} "
            f"({ride.moving_seconds:.1f}s @ {_format_money(ride.fare.moving_rate, currency)}/s)"
        )
        self._emit(
            f"  Duración total:   {_format_duration(ride.total_duration_seconds)} "
            f"({ride.total_duration_seconds:.1f}s)"
        )
        self._emit(_SUB_SEPARATOR)
        self._emit(f"  TOTAL A COBRAR:   {_format_money(ride.total_cost, currency)}")
        self._emit(_SEPARATOR)
        self._emit("✔ Taxímetro listo para la siguiente carrera.")

    def _handle_start(self) -> None:
        ride = self._service.start_ride(driver_username=self._active_username())
        self._emit(
            f"🟢 Carrera {ride.ride_id} iniciada en estado PARADO "
            f"({ride.start_time.strftime('%H:%M:%S')}). "
            f"Tarifa parado: {_format_money(ride.fare.stopped_rate, ride.fare.currency)}/s."
        )

    def _handle_status_change(self, new_status: RideStatus) -> None:
        ride = self._service.change_status(new_status)
        label = _STATUS_LABELS.get(ride.status, ride.status.value)
        rate = (
            ride.fare.moving_rate
            if ride.status == RideStatus.MOVING
            else ride.fare.stopped_rate
        )
        icon = "🟢" if ride.status == RideStatus.MOVING else "🟡"
        preview = self._service.get_current_preview()
        amount_str = (
            _format_money(preview.total_cost, ride.fare.currency)
            if preview is not None
            else _format_money(ride.total_cost, ride.fare.currency)
        )
        self._emit(
            f"{icon} Estado cambiado a {label} "
            f"({_format_money(rate, ride.fare.currency)}/s) — Acumulado: {amount_str}"
        )

    def _handle_finish(self) -> None:
        ride = self._service.finish_ride()
        self._print_receipt(ride)

    def _handle_history(self) -> None:
        today = datetime.now().date()
        rides = self._service.get_history(target_date=today, only_finished=True)
        self._emit(f"\n📋 Historial de carreras finalizadas ({today.isoformat()}):")
        if not rides:
            self._emit("   No hay carreras finalizadas registradas hoy.")
            return

        self._emit(_SUB_SEPARATOR)
        for idx, ride in enumerate(rides, start=1):
            start_hm = ride.start_time.strftime("%H:%M:%S")
            end_hm = ride.end_time.strftime("%H:%M:%S") if ride.end_time else "--:--:--"
            self._emit(
                f"  {idx:>2}. {ride.ride_id} | {start_hm}-{end_hm} | "
                f"Dur: {_format_duration(ride.total_duration_seconds)} "
                f"(P {_format_duration(ride.stopped_seconds)} / M {_format_duration(ride.moving_seconds)}) | "
                f"Total: {_format_money(ride.total_cost, ride.fare.currency)}"
            )
        self._emit(_SUB_SEPARATOR)
        self._emit(f"   Total de carreras mostradas: {len(rides)}")

    def _handle_summary(self) -> None:
        today = datetime.now().date()
        summary: DailySummary = self._service.get_daily_summary(target_date=today)
        currency = self._service.get_active_fare().currency
        self._emit(f"\n💰 Cuadre de caja ({summary.target_date.isoformat()}):")
        self._emit(_SUB_SEPARATOR)
        self._emit(f"  Carreras completadas: {summary.total_rides}")
        self._emit(f"  Recaudación total:    {_format_money(summary.total_revenue, currency)}")
        self._emit(f"  Ticket medio:         {_format_money(summary.average_fare, currency)}")
        self._emit(f"  Tiempo total parado:  {_format_duration(summary.total_stopped_seconds)}")
        self._emit(f"  Tiempo total marcha:  {_format_duration(summary.total_moving_seconds)}")
        self._emit(f"  Tiempo total activo:  {_format_duration(summary.total_duration_seconds)}")
        self._emit(_SUB_SEPARATOR)

    def _handle_fares(self) -> None:
        fare: Fare = self._service.get_active_fare()
        self._emit("\n⚙️ Tarifas activas:")
        self._emit(f"  Parado:         {_format_money(fare.stopped_rate, fare.currency)}/s")
        self._emit(f"  En movimiento:  {_format_money(fare.moving_rate, fare.currency)}/s")
        self._emit(f"  Moneda:         {fare.currency}")
        self._emit(f"  Umbral vel.:    {fare.speed_threshold_kmh:.1f} km/h")
        self._emit("  (Pulse Enter para mantener los valores actuales)")

        stopped_raw = self._prompt(
            f"  Nueva tarifa parado [{fare.stopped_rate}]: "
        ).strip()
        if not stopped_raw:
            self._emit("   Tarifas sin cambios.")
            return

        moving_raw = self._prompt(
            f"  Nueva tarifa en movimiento [{fare.moving_rate}]: "
        ).strip()
        threshold_raw = self._prompt(
            f"  Nuevo umbral velocidad km/h [{fare.speed_threshold_kmh}]: "
        ).strip()

        try:
            new_stopped = float(stopped_raw.replace(",", "."))
            new_moving = (
                float(moving_raw.replace(",", ".")) if moving_raw else fare.moving_rate
            )
            new_threshold = (
                float(threshold_raw.replace(",", "."))
                if threshold_raw
                else fare.speed_threshold_kmh
            )
        except ValueError:
            self._emit("❌ Valores numéricos inválidos. Tarifas sin cambios.")
            return

        updated = self._service.update_fare_config(
            stopped_rate=new_stopped,
            moving_rate=new_moving,
            currency=fare.currency,
            speed_threshold_kmh=new_threshold,
        )
        self._emit(
            f"✅ Tarifas actualizadas para próximas carreras: "
            f"Parado {_format_money(updated.stopped_rate, updated.currency)}/s | "
            f"Movimiento {_format_money(updated.moving_rate, updated.currency)}/s | "
            f"Umbral {updated.speed_threshold_kmh:.1f} km/h."
        )

    def _handle_lock(self) -> bool:
        if self._auth_service is None:
            self._emit("ℹ️ La autenticación no está habilitada en este modo.")
            return True
        self.current_user = None
        self._emit("🔒 Terminal bloqueado.")
        return self._authenticate()

    def _handle_exit(self) -> None:
        preview: Optional[RidePreview] = self._service.get_current_preview()
        if preview is not None:
            self._emit(
                f"⚠️ Aviso: la carrera {preview.ride_id} sigue activa "
                f"({_format_money(preview.total_cost, preview.fare.currency)}). "
                "Recuerde finalizarla antes de cerrar el turno."
            )
        self._emit("👋 Gracias por utilizar TaxiTech Solutions. ¡Buen viaje!")

    def _execute_command(self, raw_command: str) -> tuple[bool, int]:
        """Execute a single CLI command. Returns (should_continue, exit_code)."""
        cmd = raw_command.strip().lower()
        if not cmd:
            return True, 0

        try:
            if cmd in {"1", "start", "iniciar"}:
                self._handle_start()
            elif cmd in {"2", "move", "mover", "marcha"}:
                self._handle_status_change(RideStatus.MOVING)
            elif cmd in {"3", "stop", "parar", "parado"}:
                self._handle_status_change(RideStatus.STOPPED)
            elif cmd in {"4", "finish", "fin", "finalizar", "cobrar"}:
                self._handle_finish()
            elif cmd in {"5", "history", "historial"}:
                self._handle_history()
            elif cmd in {"6", "summary", "resumen", "caja"}:
                self._handle_summary()
            elif cmd in {"7", "fares", "tarifas"}:
                self._handle_fares()
            elif cmd in {"8", "lock", "bloquear"}:
                if not self._handle_lock():
                    return False, 0
            elif cmd in {"help", "ayuda", "?"}:
                self._print_help()
            elif cmd in {"0", "exit", "salir", "quit"}:
                self._handle_exit()
                return False, 0
            else:
                self._emit(
                    f"❓ Comando no reconocido: '{raw_command.strip()}'. "
                    "Escriba 'ayuda' o '?' para ver las opciones."
                )
        except (
            RideAlreadyActiveError,
            NoActiveRideError,
            InvalidStatusTransitionError,
            InvalidFareConfigError,
            AuthenticationError,
            TaximeterError,
        ) as exc:
            self._emit(f"⚠️ {exc}")

        return True, 0

    def run(self) -> int:
        """Start the interactive CLI loop. Returns process exit code."""
        _reconfigure_utf8_streams()
        self._print_banner()

        if self._require_auth:
            if not self._authenticate():
                return 0

        self._print_help()

        while True:
            self._print_status_header()
            try:
                raw_command = self._prompt("taxímetro> ")
            except (EOFError, KeyboardInterrupt):
                self._emit("")
                self._handle_exit()
                return 0

            try:
                keep_running, exit_code = self._execute_command(raw_command)
            except (EOFError, KeyboardInterrupt):
                self._emit("")
                self._handle_exit()
                return 0

            if not keep_running:
                return exit_code
