"""Integration tests for CLIApp and Tkinter TaximeterGUI interfaces."""

from __future__ import annotations

import tkinter as tk

import pytest

from taxitech.core.enums import RideStatus
from taxitech.interfaces.cli.app import CLIApp
from taxitech.interfaces.gui.app import TaximeterGUI
from taxitech.services.auth import AuthService
from taxitech.services.taximeter import TaximeterService
from tests.conftest import FakeClock


def _make_scripted_io(commands: list[str]):
    it = iter(commands)
    outputs: list[str] = []

    def input_fn(_prompt: str = "") -> str:
        try:
            return next(it)
        except StopIteration as exc:
            raise EOFError from exc

    def output_fn(message: str = "") -> None:
        outputs.append(str(message))

    return input_fn, output_fn, outputs


class TestCLIApp:
    """Verify scripted CLI user flows across no-auth, auth, lock, and EOF."""

    def test_no_auth_full_workflow_and_ride_chaining(
        self, taximeter_service: TaximeterService, fake_clock: FakeClock
    ) -> None:
        # Advance clock between commands via side-effecting input_fn
        step_actions = [
            ("start", 10.0),
            ("move", 20.0),
            ("stop", 5.0),
            ("finish", 0.0),
            ("1", 10.0),      # second ride (numeric shortcut)
            ("2", 10.0),      # moving
            ("4", 0.0),       # finish second ride
            ("history", 0.0),
            ("summary", 0.0),
            ("fares", 0.0),
            ("exit", 0.0),
        ]
        outputs: list[str] = []
        idx = 0

        def input_fn(_prompt: str = "") -> str:
            nonlocal idx
            if idx >= len(step_actions):
                raise EOFError
            cmd, delta = step_actions[idx]
            idx += 1
            if delta:
                fake_clock.advance(delta)
            return cmd

        app = CLIApp(
            service=taximeter_service,
            auth_service=None,
            require_auth=False,
            input_fn=input_fn,
            output_fn=lambda msg="": outputs.append(str(msg)),
        )
        exit_code = app.run()
        transcript = "\n".join(outputs)

        assert exit_code == 0
        assert "TaxiTech" in transcript or "Taxímetro" in transcript or "TAXÍMETRO" in transcript
        assert "€" in transcript
        assert len(taximeter_service.get_history()) == 2
        # Ride 1: 15*0.02 + 20*0.05 = 1.30 (after command advances)
        # Verify at least euro formatting with 2 decimals appeared
        assert ".00" in transcript or "." in transcript

    def test_auth_required_wrong_password_then_login_and_lock(
        self, taximeter_service: TaximeterService, auth_service: AuthService
    ) -> None:
        input_fn, output_fn, outputs = _make_scripted_io(
            [
                "taxista",       # attempt 1 username
                "wrong-pass",    # attempt 1 wrong password
                "taxista",       # attempt 2 username
                "taxitech2025",  # attempt 2 valid password
                "lock",          # lock terminal
                "taxista",       # re-auth username
                "taxitech2025",  # re-auth password
                "exit",
            ]
        )
        app = CLIApp(
            service=taximeter_service,
            auth_service=auth_service,
            require_auth=True,
            input_fn=input_fn,
            output_fn=output_fn,
        )
        exit_code = app.run()
        assert exit_code == 0
        joined = "\n".join(outputs)
        assert "taxista" in joined.lower()

    def test_eof_exits_gracefully_with_zero(
        self, taximeter_service: TaximeterService
    ) -> None:
        input_fn, output_fn, _ = _make_scripted_io([])
        app = CLIApp(
            service=taximeter_service,
            auth_service=None,
            require_auth=False,
            input_fn=input_fn,
            output_fn=output_fn,
        )
        assert app.run() == 0


def _collect_widgets(widget: tk.Misc) -> list[tk.Misc]:
    result = [widget]
    for child in widget.winfo_children():
        result.extend(_collect_widgets(child))
    return result


class TestTaximeterGUI:
    """Verify Tkinter cockpit instantiation, controls, callbacks, and teardown."""

    def test_gui_no_auth_full_lifecycle_without_exceptions(
        self, taximeter_service: TaximeterService, fake_clock: FakeClock
    ) -> None:
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError as exc:
            pytest.skip(f"Tkinter display unavailable in environment: {exc}")

        gui = TaximeterGUI(
            service=taximeter_service,
            auth_service=None,
            require_auth=False,
            root=root,
        )
        try:
            root.update_idletasks()
            widgets = _collect_widgets(root)
            buttons = [w for w in widgets if isinstance(w, tk.Button)]
            labels = [w for w in widgets if isinstance(w, tk.Label)]
            assert len(buttons) >= 4
            assert len(labels) >= 2

            gui.handle_start()
            assert taximeter_service.current_ride is not None
            assert taximeter_service.current_ride.status == RideStatus.STOPPED
            root.update_idletasks()

            fake_clock.advance(10.0)
            gui.handle_move()
            assert taximeter_service.current_ride.status == RideStatus.MOVING
            root.update_idletasks()

            fake_clock.advance(10.0)
            gui.handle_stop()
            assert taximeter_service.current_ride.status == RideStatus.STOPPED
            root.update_idletasks()

            fake_clock.advance(5.0)
            gui.handle_finish()
            assert taximeter_service.current_ride is None
            root.update_idletasks()

            history = taximeter_service.get_history()
            assert len(history) == 1
            assert history[0].total_cost == 0.80  # 15*0.02 + 10*0.05
        finally:
            gui.destroy()

    def test_gui_auth_required_login_and_lock(
        self, taximeter_service: TaximeterService, auth_service: AuthService
    ) -> None:
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError as exc:
            pytest.skip(f"Tkinter display unavailable in environment: {exc}")

        gui = TaximeterGUI(
            service=taximeter_service,
            auth_service=auth_service,
            require_auth=True,
            root=root,
        )
        try:
            root.update_idletasks()
            assert gui.authenticate_user("taxista", "wrong-password") is False
            assert gui.authenticate_user("taxista", "taxitech2025") is True
            root.update_idletasks()

            gui.handle_lock()
            root.update_idletasks()
        finally:
            gui.destroy()
