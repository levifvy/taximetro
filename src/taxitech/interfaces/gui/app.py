"""Tablet-ready automotive dark cockpit GUI built with Tkinter (TTX-247)."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import ttk
from typing import Optional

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


# Automotive dark cockpit palette
_BG_DARK = "#0F172A"
_CARD_BG = "#1E293B"
_CARD_BORDER = "#334155"
_INPUT_BG = "#0B1220"
_EMERALD = "#10B981"
_EMERALD_ACTIVE = "#059669"
_AMBER = "#F59E0B"
_AMBER_ACTIVE = "#D97706"
_RED = "#EF4444"
_RED_ACTIVE = "#DC2626"
_SKY = "#38BDF8"
_SKY_ACTIVE = "#0284C7"
_TEXT_PRIMARY = "#F8FAFC"
_TEXT_MUTED = "#94A3B8"
_DISABLED_BG = "#334155"
_DISABLED_FG = "#64748B"

_REFRESH_INTERVAL_MS = 150


def _format_duration(seconds: float) -> str:
    """Format seconds as MM:SS (or HH:MM:SS when >= 1 hour)."""
    total = max(0, int(round(seconds)))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _format_money(amount: float, currency: str = "EUR") -> str:
    """Format currency value with 2 decimal places."""
    symbol = "€" if currency.upper() == "EUR" else currency.upper()
    return f"{amount:.2f} {symbol}"


class TaximeterGUI:
    """Modern dark automotive cockpit Tkinter interface for TaxiTech."""

    def __init__(
        self,
        service: TaximeterService,
        auth_service: Optional[AuthService] = None,
        require_auth: bool = True,
        root: Optional[tk.Tk] = None,
    ) -> None:
        self._service = service
        self._auth_service = auth_service
        self._require_auth = require_auth and auth_service is not None
        self.root: tk.Tk = root if root is not None else tk.Tk()
        self._owns_root = root is None
        self._destroyed = False
        self._after_id: Optional[str] = None

        self.current_user: Optional[User] = None
        self.is_locked: bool = self._require_auth
        self.last_receipt: Optional[Ride] = None
        self.last_error: Optional[str] = None

        # Tk variables for reactive display and test inspection
        self.fare_var = tk.StringVar(master=self.root, value="0.00 €")
        self.status_var = tk.StringVar(master=self.root, value="LIBRE")
        self.ride_id_var = tk.StringVar(master=self.root, value="Sin carrera activa")
        self.rate_var = tk.StringVar(master=self.root, value="Tarifa: —")
        self.stopped_time_var = tk.StringVar(master=self.root, value="00:00")
        self.moving_time_var = tk.StringVar(master=self.root, value="00:00")
        self.total_time_var = tk.StringVar(master=self.root, value="00:00")
        self.stopped_cost_var = tk.StringVar(master=self.root, value="0.00 €")
        self.moving_cost_var = tk.StringVar(master=self.root, value="0.00 €")
        self.driver_var = tk.StringVar(master=self.root, value="Conductor: taxista")
        self.feedback_var = tk.StringVar(
            master=self.root,
            value="Listo para iniciar una nueva carrera.",
        )
        self.login_error_var = tk.StringVar(master=self.root, value="")
        self.username_var = tk.StringVar(master=self.root, value="taxista")
        self.password_var = tk.StringVar(master=self.root, value="")

        # Widget references populated by build_ui()
        self._main_container: Optional[tk.Frame] = None
        self.login_frame: Optional[tk.Frame] = None
        self.receipt_frame: Optional[tk.Frame] = None
        self._receipt_body_var = tk.StringVar(master=self.root, value="")
        self._status_badge: Optional[tk.Label] = None
        self._fare_label: Optional[tk.Label] = None
        self._feedback_label: Optional[tk.Label] = None
        self._btn_start: Optional[tk.Button] = None
        self._btn_stop: Optional[tk.Button] = None
        self._btn_move: Optional[tk.Button] = None
        self._btn_finish: Optional[tk.Button] = None
        self._btn_lock: Optional[tk.Button] = None
        self._history_window: Optional[tk.Toplevel] = None
        self._fares_window: Optional[tk.Toplevel] = None

        self.root.title("TaxiTech Solutions — Taxímetro Digital (TTX-247)")
        self.root.configure(bg=_BG_DARK)
        self.root.minsize(780, 560)
        self.root.geometry("920x660")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.build_ui()

    def _active_username(self) -> str:
        return self.current_user.username if self.current_user is not None else "taxista"

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Cockpit.Treeview",
            background=_CARD_BG,
            fieldbackground=_CARD_BG,
            foreground=_TEXT_PRIMARY,
            rowheight=28,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Cockpit.Treeview.Heading",
            background=_INPUT_BG,
            foreground=_SKY,
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
        )
        style.map(
            "Cockpit.Treeview",
            background=[("selected", _SKY_ACTIVE)],
            foreground=[("selected", _TEXT_PRIMARY)],
        )

    def build_ui(self) -> None:
        """Build or rebuild the complete dark cockpit UI."""
        self._cancel_refresh()
        for child in self.root.winfo_children():
            child.destroy()

        self._configure_styles()

        self._main_container = tk.Frame(self.root, bg=_BG_DARK, padx=20, pady=16)
        self._main_container.pack(fill=tk.BOTH, expand=True)

        self._build_header(self._main_container)
        self._build_meter_card(self._main_container)
        self._build_controls(self._main_container)
        self._build_receipt_banner(self._main_container)
        self._build_feedback_bar(self._main_container)
        self._build_login_overlay()

        if self.is_locked:
            self._show_login_overlay()
        else:
            self._hide_login_overlay()

        self._refresh_display()

    def _build_header(self, parent: tk.Widget) -> None:
        header = tk.Frame(parent, bg=_BG_DARK)
        header.pack(fill=tk.X, pady=(0, 12))

        title_col = tk.Frame(header, bg=_BG_DARK)
        title_col.pack(side=tk.LEFT, fill=tk.Y)

        tk.Label(
            title_col,
            text="🚖  TAXITECH SOLUTIONS",
            font=("Segoe UI", 16, "bold"),
            bg=_BG_DARK,
            fg=_TEXT_PRIMARY,
        ).pack(anchor="w")

        tk.Label(
            title_col,
            textvariable=self.driver_var,
            font=("Segoe UI", 10),
            bg=_BG_DARK,
            fg=_TEXT_MUTED,
        ).pack(anchor="w")

        actions = tk.Frame(header, bg=_BG_DARK)
        actions.pack(side=tk.RIGHT)

        tk.Button(
            actions,
            text="Historial y Caja",
            font=("Segoe UI", 10, "bold"),
            bg=_CARD_BG,
            fg=_SKY,
            activebackground=_CARD_BORDER,
            activeforeground=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=14,
            pady=8,
            cursor="hand2",
            command=self.open_history_dialog,
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            actions,
            text="Tarifas",
            font=("Segoe UI", 10, "bold"),
            bg=_CARD_BG,
            fg=_TEXT_PRIMARY,
            activebackground=_CARD_BORDER,
            activeforeground=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=14,
            pady=8,
            cursor="hand2",
            command=self.open_fares_dialog,
        ).pack(side=tk.LEFT, padx=(0, 8))

        if self._auth_service is not None:
            self._btn_lock = tk.Button(
                actions,
                text="Bloquear",
                font=("Segoe UI", 10, "bold"),
                bg=_RED,
                fg=_TEXT_PRIMARY,
                activebackground=_RED_ACTIVE,
                activeforeground=_TEXT_PRIMARY,
                relief=tk.FLAT,
                padx=14,
                pady=8,
                cursor="hand2",
                command=self.handle_lock,
            )
            self._btn_lock.pack(side=tk.LEFT)

    def _build_meter_card(self, parent: tk.Widget) -> None:
        card = tk.Frame(
            parent,
            bg=_CARD_BG,
            highlightbackground=_CARD_BORDER,
            highlightthickness=1,
            padx=24,
            pady=20,
        )
        card.pack(fill=tk.X, pady=(0, 14))

        top_row = tk.Frame(card, bg=_CARD_BG)
        top_row.pack(fill=tk.X)

        tk.Label(
            top_row,
            textvariable=self.ride_id_var,
            font=("Consolas", 11, "bold"),
            bg=_CARD_BG,
            fg=_TEXT_MUTED,
        ).pack(side=tk.LEFT)

        self._status_badge = tk.Label(
            top_row,
            textvariable=self.status_var,
            font=("Segoe UI", 11, "bold"),
            bg=_CARD_BORDER,
            fg=_TEXT_PRIMARY,
            padx=14,
            pady=4,
        )
        self._status_badge.pack(side=tk.RIGHT)

        self._fare_label = tk.Label(
            card,
            textvariable=self.fare_var,
            font=("Consolas", 56, "bold"),
            bg=_CARD_BG,
            fg=_SKY,
            pady=8,
        )
        self._fare_label.pack(fill=tk.X)

        tk.Label(
            card,
            textvariable=self.rate_var,
            font=("Segoe UI", 11),
            bg=_CARD_BG,
            fg=_TEXT_MUTED,
        ).pack(pady=(0, 14))

        metrics = tk.Frame(card, bg=_CARD_BG)
        metrics.pack(fill=tk.X)
        for col in range(3):
            metrics.columnconfigure(col, weight=1, uniform="metric")

        self._build_metric_tile(
            metrics, 0, "PARADO / SEMÁFORO", self.stopped_time_var, self.stopped_cost_var, _AMBER
        )
        self._build_metric_tile(
            metrics, 1, "EN MOVIMIENTO", self.moving_time_var, self.moving_cost_var, _EMERALD
        )
        self._build_metric_tile(
            metrics, 2, "TIEMPO TOTAL", self.total_time_var, None, _SKY
        )

    def _build_metric_tile(
        self,
        parent: tk.Widget,
        column: int,
        title: str,
        value_var: tk.StringVar,
        sub_var: Optional[tk.StringVar],
        accent: str,
    ) -> None:
        tile = tk.Frame(
            parent,
            bg=_INPUT_BG,
            highlightbackground=_CARD_BORDER,
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        tile.grid(row=0, column=column, sticky="ew", padx=5)

        tk.Label(
            tile,
            text=title,
            font=("Segoe UI", 9, "bold"),
            bg=_INPUT_BG,
            fg=accent,
        ).pack()

        tk.Label(
            tile,
            textvariable=value_var,
            font=("Consolas", 20, "bold"),
            bg=_INPUT_BG,
            fg=_TEXT_PRIMARY,
        ).pack(pady=(2, 0))

        if sub_var is not None:
            tk.Label(
                tile,
                textvariable=sub_var,
                font=("Consolas", 10),
                bg=_INPUT_BG,
                fg=_TEXT_MUTED,
            ).pack()
        else:
            tk.Label(
                tile,
                text="duración acumulada",
                font=("Segoe UI", 9),
                bg=_INPUT_BG,
                fg=_TEXT_MUTED,
            ).pack()

    def _build_controls(self, parent: tk.Widget) -> None:
        grid = tk.Frame(parent, bg=_BG_DARK)
        grid.pack(fill=tk.X, pady=(0, 12))
        for col in range(2):
            grid.columnconfigure(col, weight=1, uniform="btn")

        btn_font = ("Segoe UI", 13, "bold")

        self._btn_start = tk.Button(
            grid,
            text="▶  Iniciar Carrera",
            font=btn_font,
            bg=_EMERALD,
            fg=_TEXT_PRIMARY,
            activebackground=_EMERALD_ACTIVE,
            activeforeground=_TEXT_PRIMARY,
            disabledforeground=_DISABLED_FG,
            relief=tk.FLAT,
            height=2,
            cursor="hand2",
            command=self.handle_start,
        )
        self._btn_start.grid(row=0, column=0, sticky="ew", padx=(0, 6), pady=(0, 10))

        self._btn_finish = tk.Button(
            grid,
            text="■  Finalizar y Cobrar",
            font=btn_font,
            bg=_RED,
            fg=_TEXT_PRIMARY,
            activebackground=_RED_ACTIVE,
            activeforeground=_TEXT_PRIMARY,
            disabledforeground=_DISABLED_FG,
            relief=tk.FLAT,
            height=2,
            cursor="hand2",
            command=self.handle_finish,
        )
        self._btn_finish.grid(row=0, column=1, sticky="ew", padx=(6, 0), pady=(0, 10))

        self._btn_stop = tk.Button(
            grid,
            text="⏸  Parado / Semáforo",
            font=btn_font,
            bg=_AMBER,
            fg=_BG_DARK,
            activebackground=_AMBER_ACTIVE,
            activeforeground=_BG_DARK,
            disabledforeground=_DISABLED_FG,
            relief=tk.FLAT,
            height=2,
            cursor="hand2",
            command=self.handle_stop,
        )
        self._btn_stop.grid(row=1, column=0, sticky="ew", padx=(0, 6))

        self._btn_move = tk.Button(
            grid,
            text="»  En Movimiento",
            font=btn_font,
            bg=_SKY,
            fg=_BG_DARK,
            activebackground=_SKY_ACTIVE,
            activeforeground=_TEXT_PRIMARY,
            disabledforeground=_DISABLED_FG,
            relief=tk.FLAT,
            height=2,
            cursor="hand2",
            command=self.handle_move,
        )
        self._btn_move.grid(row=1, column=1, sticky="ew", padx=(6, 0))

    def _build_receipt_banner(self, parent: tk.Widget) -> None:
        self.receipt_frame = tk.Frame(
            parent,
            bg=_CARD_BG,
            highlightbackground=_EMERALD,
            highlightthickness=2,
            padx=16,
            pady=10,
        )
        top = tk.Frame(self.receipt_frame, bg=_CARD_BG)
        top.pack(fill=tk.X)

        tk.Label(
            top,
            text="🧾  RECIBO DE LA ÚLTIMA CARRERA",
            font=("Segoe UI", 10, "bold"),
            bg=_CARD_BG,
            fg=_EMERALD,
        ).pack(side=tk.LEFT)

        tk.Button(
            top,
            text="Cerrar",
            font=("Segoe UI", 9, "bold"),
            bg=_CARD_BORDER,
            fg=_TEXT_PRIMARY,
            activebackground=_INPUT_BG,
            activeforeground=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=10,
            pady=2,
            cursor="hand2",
            command=self._hide_receipt_banner,
        ).pack(side=tk.RIGHT)

        tk.Label(
            self.receipt_frame,
            textvariable=self._receipt_body_var,
            font=("Consolas", 10),
            bg=_CARD_BG,
            fg=_TEXT_PRIMARY,
            justify=tk.LEFT,
            anchor="w",
        ).pack(fill=tk.X, pady=(6, 0))

    def _build_feedback_bar(self, parent: tk.Widget) -> None:
        bar = tk.Frame(parent, bg=_INPUT_BG, padx=14, pady=8)
        bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))
        self._feedback_label = tk.Label(
            bar,
            textvariable=self.feedback_var,
            font=("Segoe UI", 10),
            bg=_INPUT_BG,
            fg=_TEXT_MUTED,
            anchor="w",
        )
        self._feedback_label.pack(fill=tk.X)

    def _build_login_overlay(self) -> None:
        self.login_frame = tk.Frame(self.root, bg=_BG_DARK)

        card = tk.Frame(
            self.login_frame,
            bg=_CARD_BG,
            highlightbackground=_CARD_BORDER,
            highlightthickness=1,
            padx=36,
            pady=28,
        )
        card.place(relx=0.5, rely=0.5, anchor="center", width=420)

        tk.Label(
            card,
            text="🚖  TAXITECH SOLUTIONS",
            font=("Segoe UI", 18, "bold"),
            bg=_CARD_BG,
            fg=_TEXT_PRIMARY,
        ).pack(pady=(0, 4))

        tk.Label(
            card,
            text="Control de acceso al terminal de cabina",
            font=("Segoe UI", 10),
            bg=_CARD_BG,
            fg=_TEXT_MUTED,
        ).pack(pady=(0, 18))

        tk.Label(
            card,
            text="Usuario",
            font=("Segoe UI", 10, "bold"),
            bg=_CARD_BG,
            fg=_TEXT_PRIMARY,
            anchor="w",
        ).pack(fill=tk.X)

        user_entry = tk.Entry(
            card,
            textvariable=self.username_var,
            font=("Segoe UI", 12),
            bg=_INPUT_BG,
            fg=_TEXT_PRIMARY,
            insertbackground=_TEXT_PRIMARY,
            relief=tk.FLAT,
            highlightbackground=_CARD_BORDER,
            highlightthickness=1,
        )
        user_entry.pack(fill=tk.X, ipady=8, pady=(4, 12))

        tk.Label(
            card,
            text="Contraseña",
            font=("Segoe UI", 10, "bold"),
            bg=_CARD_BG,
            fg=_TEXT_PRIMARY,
            anchor="w",
        ).pack(fill=tk.X)

        pass_entry = tk.Entry(
            card,
            textvariable=self.password_var,
            show="•",
            font=("Segoe UI", 12),
            bg=_INPUT_BG,
            fg=_TEXT_PRIMARY,
            insertbackground=_TEXT_PRIMARY,
            relief=tk.FLAT,
            highlightbackground=_CARD_BORDER,
            highlightthickness=1,
        )
        pass_entry.pack(fill=tk.X, ipady=8, pady=(4, 10))
        pass_entry.bind("<Return>", lambda _evt: self._submit_login())
        user_entry.bind("<Return>", lambda _evt: self._submit_login())

        tk.Label(
            card,
            textvariable=self.login_error_var,
            font=("Segoe UI", 9, "bold"),
            bg=_CARD_BG,
            fg=_RED,
            wraplength=340,
        ).pack(fill=tk.X, pady=(0, 8))

        tk.Button(
            card,
            text="Desbloquear Cabina",
            font=("Segoe UI", 12, "bold"),
            bg=_EMERALD,
            fg=_TEXT_PRIMARY,
            activebackground=_EMERALD_ACTIVE,
            activeforeground=_TEXT_PRIMARY,
            relief=tk.FLAT,
            pady=10,
            cursor="hand2",
            command=self._submit_login,
        ).pack(fill=tk.X, pady=(2, 12))

        tk.Label(
            card,
            text="Demo: taxista / taxitech2025  ·  admin / admin2025",
            font=("Segoe UI", 9),
            bg=_CARD_BG,
            fg=_SKY,
        ).pack()

    def _show_login_overlay(self) -> None:
        if self.login_frame is not None:
            self.login_frame.place(x=0, y=0, relwidth=1, relheight=1)
            self.login_frame.lift()

    def _hide_login_overlay(self) -> None:
        if self.login_frame is not None:
            self.login_frame.place_forget()

    def _show_receipt_banner(self, ride: Ride) -> None:
        currency = ride.fare.currency
        end_str = ride.end_time.strftime("%H:%M:%S") if ride.end_time else "-"
        body = (
            f"ID: {ride.ride_id}  |  Conductor: {ride.driver_username}  |  "
            f"Hora: {ride.start_time.strftime('%H:%M:%S')} → {end_str}\n"
            f"Parado: {_format_duration(ride.stopped_seconds)} "
            f"(@ {_format_money(ride.fare.stopped_rate, currency)}/s)  |  "
            f"Marcha: {_format_duration(ride.moving_seconds)} "
            f"(@ {_format_money(ride.fare.moving_rate, currency)}/s)\n"
            f"Duración total: {_format_duration(ride.total_duration_seconds)}  |  "
            f"TOTAL COBRADO: {_format_money(ride.total_cost, currency)}"
        )
        self._receipt_body_var.set(body)
        if self.receipt_frame is not None:
            self.receipt_frame.pack(fill=tk.X, pady=(0, 8))

    def _hide_receipt_banner(self) -> None:
        if self.receipt_frame is not None:
            self.receipt_frame.pack_forget()

    def _set_feedback(self, message: str, is_error: bool = False) -> None:
        self.feedback_var.set(message)
        if is_error:
            self.last_error = message
        if self._feedback_label is not None:
            self._feedback_label.configure(fg=_RED if is_error else _TEXT_MUTED)

    def _submit_login(self) -> None:
        self.authenticate_user(self.username_var.get(), self.password_var.get())

    def authenticate_user(self, username: str, password: str) -> bool:
        """Validate credentials against auth_service and unlock cockpit."""
        if self._auth_service is None:
            self.is_locked = False
            self._hide_login_overlay()
            return True

        try:
            user = self._auth_service.authenticate(username.strip(), password)
        except AuthenticationError as exc:
            self.login_error_var.set(str(exc))
            self.last_error = str(exc)
            return False

        self.current_user = user
        self.is_locked = False
        self.last_error = None
        self.login_error_var.set("")
        self.password_var.set("")
        self.driver_var.set(f"Conductor: {user.full_name} ({user.username})")
        self._hide_login_overlay()
        self._set_feedback(f"Sesión iniciada correctamente como {user.username}.")
        self._update_display_once()
        return True

    def handle_lock(self) -> None:
        """Lock the cockpit terminal and display the authentication overlay."""
        if self._auth_service is None:
            self._set_feedback("La autenticación no está activada en este modo.")
            return
        self.current_user = None
        self.is_locked = True
        self.password_var.set("")
        self.login_error_var.set("")
        self.driver_var.set("Conductor: bloqueado")
        self._show_login_overlay()

    def handle_start(self) -> Optional[Ride]:
        """Start a new taximeter ride."""
        if self.is_locked:
            self._set_feedback("Terminal bloqueado. Inicie sesión primero.", is_error=True)
            return None
        try:
            ride = self._service.start_ride(driver_username=self._active_username())
        except TaximeterError as exc:
            self._set_feedback(str(exc), is_error=True)
            return None

        self.last_error = None
        self._hide_receipt_banner()
        self._set_feedback(
            f"Carrera {ride.ride_id} iniciada en estado PARADO."
        )
        self._update_display_once()
        return ride

    def handle_move(self) -> Optional[Ride]:
        """Switch the active ride to MOVING."""
        if self.is_locked:
            self._set_feedback("Terminal bloqueado. Inicie sesión primero.", is_error=True)
            return None
        try:
            ride = self._service.change_status(RideStatus.MOVING)
        except (
            NoActiveRideError,
            InvalidStatusTransitionError,
            TaximeterError,
        ) as exc:
            self._set_feedback(str(exc), is_error=True)
            return None

        self.last_error = None
        self._set_feedback("Estado actualizado: EN MOVIMIENTO.")
        self._update_display_once()
        return ride

    def handle_stop(self) -> Optional[Ride]:
        """Switch the active ride to STOPPED."""
        if self.is_locked:
            self._set_feedback("Terminal bloqueado. Inicie sesión primero.", is_error=True)
            return None
        try:
            ride = self._service.change_status(RideStatus.STOPPED)
        except (
            NoActiveRideError,
            InvalidStatusTransitionError,
            TaximeterError,
        ) as exc:
            self._set_feedback(str(exc), is_error=True)
            return None

        self.last_error = None
        self._set_feedback("Estado actualizado: PARADO / SEMÁFORO.")
        self._update_display_once()
        return ride

    def handle_finish(self) -> Optional[Ride]:
        """Finish the active ride and display its receipt inline."""
        if self.is_locked:
            self._set_feedback("Terminal bloqueado. Inicie sesión primero.", is_error=True)
            return None
        try:
            ride = self._service.finish_ride()
        except (NoActiveRideError, TaximeterError) as exc:
            self._set_feedback(str(exc), is_error=True)
            return None

        self.last_receipt = ride
        self.last_error = None
        self._show_receipt_banner(ride)
        self._set_feedback(
            f"Carrera {ride.ride_id} finalizada. "
            f"Total: {_format_money(ride.total_cost, ride.fare.currency)}. "
            "Listo para la siguiente carrera."
        )
        self._update_display_once()
        return ride

    def _update_button_states(self, preview: Optional[RidePreview]) -> None:
        if (
            self._btn_start is None
            or self._btn_stop is None
            or self._btn_move is None
            or self._btn_finish is None
        ):
            return

        if preview is None:
            self._btn_start.configure(state=tk.NORMAL, bg=_EMERALD)
            self._btn_finish.configure(state=tk.DISABLED, bg=_DISABLED_BG)
            self._btn_stop.configure(state=tk.DISABLED, bg=_DISABLED_BG)
            self._btn_move.configure(state=tk.DISABLED, bg=_DISABLED_BG)
        else:
            self._btn_start.configure(state=tk.DISABLED, bg=_DISABLED_BG)
            self._btn_finish.configure(state=tk.NORMAL, bg=_RED)
            if preview.status == RideStatus.MOVING:
                self._btn_stop.configure(state=tk.NORMAL, bg=_AMBER)
                self._btn_move.configure(state=tk.DISABLED, bg=_DISABLED_BG)
            else:
                self._btn_stop.configure(state=tk.DISABLED, bg=_DISABLED_BG)
                self._btn_move.configure(state=tk.NORMAL, bg=_SKY)

    def _update_display_once(self) -> None:
        if self._destroyed:
            return

        preview = self._service.get_current_preview()
        fare = self._service.get_active_fare()

        if self.current_user is not None:
            self.driver_var.set(
                f"Conductor: {self.current_user.full_name} ({self.current_user.username})"
            )
        elif not self.is_locked:
            self.driver_var.set("Conductor: taxista (sin autenticación)")

        if preview is None:
            self.ride_id_var.set("Sin carrera activa")
            self.status_var.set("LIBRE")
            self.fare_var.set(_format_money(0.0, fare.currency))
            self.rate_var.set(
                f"Tarifas activas — Parado: {_format_money(fare.stopped_rate, fare.currency)}/s  ·  "
                f"En movimiento: {_format_money(fare.moving_rate, fare.currency)}/s"
            )
            self.stopped_time_var.set("00:00")
            self.moving_time_var.set("00:00")
            self.total_time_var.set("00:00")
            self.stopped_cost_var.set(_format_money(0.0, fare.currency))
            self.moving_cost_var.set(_format_money(0.0, fare.currency))
            if self._status_badge is not None:
                self._status_badge.configure(bg=_CARD_BORDER, fg=_TEXT_PRIMARY)
            if self._fare_label is not None:
                self._fare_label.configure(fg=_SKY)
        else:
            currency = preview.fare.currency
            self.ride_id_var.set(f"Carrera ID: {preview.ride_id}")
            self.fare_var.set(_format_money(preview.total_cost, currency))
            self.stopped_time_var.set(_format_duration(preview.stopped_seconds))
            self.moving_time_var.set(_format_duration(preview.moving_seconds))
            self.total_time_var.set(_format_duration(preview.total_duration_seconds))
            self.stopped_cost_var.set(_format_money(preview.stopped_cost, currency))
            self.moving_cost_var.set(_format_money(preview.moving_cost, currency))
            if preview.status == RideStatus.MOVING:
                self.status_var.set("EN MOVIMIENTO")
                self.rate_var.set(
                    f"Tarifa aplicada: {_format_money(preview.current_rate, currency)}/s  (Marcha)"
                )
                if self._status_badge is not None:
                    self._status_badge.configure(bg=_EMERALD, fg=_TEXT_PRIMARY)
                if self._fare_label is not None:
                    self._fare_label.configure(fg=_EMERALD)
            else:
                self.status_var.set("PARADO")
                self.rate_var.set(
                    f"Tarifa aplicada: {_format_money(preview.current_rate, currency)}/s  (Semáforo / Espera)"
                )
                if self._status_badge is not None:
                    self._status_badge.configure(bg=_AMBER, fg=_BG_DARK)
                if self._fare_label is not None:
                    self._fare_label.configure(fg=_AMBER)

        self._update_button_states(preview)

    def _refresh_display(self) -> None:
        if self._destroyed:
            return
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return

        self._update_display_once()
        self._after_id = self.root.after(_REFRESH_INTERVAL_MS, self._refresh_display)

    def _cancel_refresh(self) -> None:
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def open_history_dialog(self) -> tk.Toplevel:
        """Open a non-blocking window showing today's rides and daily cash summary."""
        if self._history_window is not None:
            try:
                if self._history_window.winfo_exists():
                    self._history_window.lift()
                    return self._history_window
            except tk.TclError:
                pass

        win = tk.Toplevel(self.root)
        win.title("Historial y Cuadre de Caja — TaxiTech")
        win.configure(bg=_BG_DARK)
        win.geometry("760x480")
        self._history_window = win

        container = tk.Frame(win, bg=_BG_DARK, padx=18, pady=14)
        container.pack(fill=tk.BOTH, expand=True)

        summary_var = tk.StringVar(master=win, value="")

        tk.Label(
            container,
            text="📋  Historial y Cuadre de Caja (Hoy)",
            font=("Segoe UI", 14, "bold"),
            bg=_BG_DARK,
            fg=_TEXT_PRIMARY,
        ).pack(anchor="w")

        summary_card = tk.Label(
            container,
            textvariable=summary_var,
            font=("Consolas", 10, "bold"),
            bg=_CARD_BG,
            fg=_SKY,
            padx=12,
            pady=10,
            anchor="w",
            justify=tk.LEFT,
        )
        summary_card.pack(fill=tk.X, pady=(10, 12))

        columns = ("id", "inicio", "fin", "parado", "marcha", "total")
        tree = ttk.Treeview(
            container,
            columns=columns,
            show="headings",
            style="Cockpit.Treeview",
        )
        headings = {
            "id": ("ID Carrera", 130),
            "inicio": ("Inicio", 90),
            "fin": ("Fin", 90),
            "parado": ("Parado", 85),
            "marcha": ("Marcha", 85),
            "total": ("Importe", 100),
        }
        for key, (label, width) in headings.items():
            tree.heading(key, text=label)
            tree.column(key, width=width, anchor="center")
        tree.pack(fill=tk.BOTH, expand=True)

        def populate() -> None:
            for item in tree.get_children():
                tree.delete(item)
            today = datetime.now().date()
            rides = self._service.get_history(target_date=today, only_finished=True)
            summary: DailySummary = self._service.get_daily_summary(target_date=today)
            currency = self._service.get_active_fare().currency
            summary_var.set(
                f"Fecha: {summary.target_date.isoformat()}  |  "
                f"Carreras: {summary.total_rides}  |  "
                f"Recaudación: {_format_money(summary.total_revenue, currency)}  |  "
                f"Ticket medio: {_format_money(summary.average_fare, currency)}\n"
                f"Tiempo parado: {_format_duration(summary.total_stopped_seconds)}  |  "
                f"Tiempo marcha: {_format_duration(summary.total_moving_seconds)}  |  "
                f"Tiempo total: {_format_duration(summary.total_duration_seconds)}"
            )
            for ride in rides:
                tree.insert(
                    "",
                    tk.END,
                    values=(
                        ride.ride_id,
                        ride.start_time.strftime("%H:%M:%S"),
                        ride.end_time.strftime("%H:%M:%S") if ride.end_time else "-",
                        _format_duration(ride.stopped_seconds),
                        _format_duration(ride.moving_seconds),
                        _format_money(ride.total_cost, ride.fare.currency),
                    ),
                )

        populate()

        btn_row = tk.Frame(container, bg=_BG_DARK)
        btn_row.pack(fill=tk.X, pady=(12, 0))

        tk.Button(
            btn_row,
            text="Actualizar",
            font=("Segoe UI", 10, "bold"),
            bg=_SKY,
            fg=_BG_DARK,
            relief=tk.FLAT,
            padx=14,
            pady=6,
            command=populate,
        ).pack(side=tk.LEFT)

        tk.Button(
            btn_row,
            text="Cerrar",
            font=("Segoe UI", 10, "bold"),
            bg=_CARD_BG,
            fg=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=14,
            pady=6,
            command=win.destroy,
        ).pack(side=tk.RIGHT)

        return win

    def open_fares_dialog(self) -> tk.Toplevel:
        """Open a non-blocking dialog to inspect or update active fares."""
        if self._fares_window is not None:
            try:
                if self._fares_window.winfo_exists():
                    self._fares_window.lift()
                    return self._fares_window
            except tk.TclError:
                pass

        fare: Fare = self._service.get_active_fare()
        win = tk.Toplevel(self.root)
        win.title("Configuración de Tarifas — TaxiTech")
        win.configure(bg=_BG_DARK)
        win.geometry("420x320")
        self._fares_window = win

        container = tk.Frame(win, bg=_CARD_BG, padx=24, pady=20)
        container.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)

        tk.Label(
            container,
            text="⚙️  Tarifas Dinámicas",
            font=("Segoe UI", 14, "bold"),
            bg=_CARD_BG,
            fg=_TEXT_PRIMARY,
        ).pack(anchor="w", pady=(0, 12))

        stopped_var = tk.StringVar(master=win, value=str(fare.stopped_rate))
        moving_var = tk.StringVar(master=win, value=str(fare.moving_rate))
        threshold_var = tk.StringVar(master=win, value=str(fare.speed_threshold_kmh))
        msg_var = tk.StringVar(master=win, value="")

        for label, var in (
            ("Tarifa parado (€/s):", stopped_var),
            ("Tarifa en movimiento (€/s):", moving_var),
            ("Umbral velocidad (km/h):", threshold_var),
        ):
            tk.Label(
                container,
                text=label,
                font=("Segoe UI", 10, "bold"),
                bg=_CARD_BG,
                fg=_TEXT_MUTED,
                anchor="w",
            ).pack(fill=tk.X)
            tk.Entry(
                container,
                textvariable=var,
                font=("Consolas", 11),
                bg=_INPUT_BG,
                fg=_TEXT_PRIMARY,
                insertbackground=_TEXT_PRIMARY,
                relief=tk.FLAT,
            ).pack(fill=tk.X, ipady=5, pady=(2, 8))

        msg_label = tk.Label(
            container,
            textvariable=msg_var,
            font=("Segoe UI", 9),
            bg=_CARD_BG,
            fg=_RED,
            wraplength=340,
        )
        msg_label.pack(fill=tk.X, pady=(0, 6))

        def apply_fares() -> None:
            try:
                updated = self._service.update_fare_config(
                    stopped_rate=float(stopped_var.get().replace(",", ".")),
                    moving_rate=float(moving_var.get().replace(",", ".")),
                    currency=fare.currency,
                    speed_threshold_kmh=float(threshold_var.get().replace(",", ".")),
                )
            except (ValueError, InvalidFareConfigError, TaximeterError) as exc:
                msg_label.configure(fg=_RED)
                msg_var.set(str(exc))
                return

            msg_label.configure(fg=_EMERALD)
            msg_var.set(
                f"Guardado: Parado {updated.stopped_rate:.2f} €/s · "
                f"Marcha {updated.moving_rate:.2f} €/s"
            )
            self._update_display_once()

        btn_row = tk.Frame(container, bg=_CARD_BG)
        btn_row.pack(fill=tk.X, pady=(4, 0))

        tk.Button(
            btn_row,
            text="Guardar",
            font=("Segoe UI", 10, "bold"),
            bg=_EMERALD,
            fg=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=14,
            pady=6,
            command=apply_fares,
        ).pack(side=tk.LEFT)

        tk.Button(
            btn_row,
            text="Cerrar",
            font=("Segoe UI", 10, "bold"),
            bg=_CARD_BORDER,
            fg=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=14,
            pady=6,
            command=win.destroy,
        ).pack(side=tk.RIGHT)

        return win

    def _on_close(self) -> None:
        self.destroy()

    def run(self) -> None:
        """Enter the Tkinter event loop."""
        if not self._destroyed:
            self.root.mainloop()

    def destroy(self) -> None:
        """Cancel scheduled callbacks and destroy the root window cleanly."""
        if self._destroyed:
            return
        self._destroyed = True
        self._cancel_refresh()
        for win in (self._history_window, self._fares_window):
            if win is not None:
                try:
                    if win.winfo_exists():
                        win.destroy()
                except tk.TclError:
                    pass
        try:
            if self.root.winfo_exists():
                self.root.destroy()
        except tk.TclError:
            pass
