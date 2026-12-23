"""Unified launcher for TaxiTech Solutions digital taximeter (TTX-247)."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional, Sequence


def _reconfigure_utf8_streams() -> None:
    """Safely configure stdout/stderr to UTF-8 on Windows consoles and pipes."""
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _ensure_src_on_path() -> None:
    src_dir = str(Path(__file__).resolve().parent / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)


_PHASE_PRESETS: dict[int, dict[str, object]] = {
    1: {"mode": "cli", "storage": "memory", "require_auth": False},
    2: {"mode": "cli", "storage": "file", "require_auth": False},
    3: {"mode": "gui", "storage": "file", "require_auth": True},
    4: {"mode": "api", "storage": "sql", "require_auth": True},
}


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser for taximeter.py."""
    parser = argparse.ArgumentParser(
        prog="taximeter.py",
        description="TaxiTech Solutions (TTX-247) — Lanzador unificado de taxímetro digital.",
    )
    parser.add_argument(
        "--phase",
        type=int,
        choices=(1, 2, 3, 4),
        default=None,
        help=(
            "Preajuste por fase: "
            "1=CLI memoria sin auth, 2=CLI fichero sin auth, "
            "3=GUI tablet con auth, 4=API FastAPI + Web SQL con auth."
        ),
    )
    parser.add_argument(
        "--storage",
        choices=("memory", "file", "sql"),
        default=None,
        help="Motor de persistencia (memory, file, sql).",
    )
    parser.add_argument(
        "--no-auth",
        action="store_true",
        help="Desactivar pantalla de autenticación.",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Ruta al archivo config.json.",
    )
    parser.add_argument(
        "--db-url",
        default=None,
        help="URL de base de datos SQLAlchemy (ej. sqlite:///data/taxitech.db).",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host para el servidor API/Web (por defecto 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Puerto para el servidor API/Web (por defecto 8000).",
    )

    subparsers = parser.add_subparsers(dest="command")

    cli_parser = subparsers.add_parser("cli", help="Ejecutar interfaz CLI interactiva.")
    cli_parser.add_argument(
        "--storage", choices=("memory", "file", "sql"), default=argparse.SUPPRESS
    )
    cli_parser.add_argument("--no-auth", action="store_true", default=argparse.SUPPRESS)
    cli_parser.add_argument("--config", default=argparse.SUPPRESS)
    cli_parser.add_argument("--db-url", default=argparse.SUPPRESS)

    gui_parser = subparsers.add_parser(
        "gui", help="Ejecutar interfaz gráfica Tkinter para tablet."
    )
    gui_parser.add_argument(
        "--storage", choices=("file", "sql", "memory"), default=argparse.SUPPRESS
    )
    gui_parser.add_argument("--no-auth", action="store_true", default=argparse.SUPPRESS)
    gui_parser.add_argument("--config", default=argparse.SUPPRESS)
    gui_parser.add_argument("--db-url", default=argparse.SUPPRESS)

    api_parser = subparsers.add_parser(
        "api", help="Ejecutar API REST FastAPI + panel web."
    )
    api_parser.add_argument("--host", default=argparse.SUPPRESS)
    api_parser.add_argument("--port", type=int, default=argparse.SUPPRESS)
    api_parser.add_argument(
        "--storage", choices=("sql", "file", "memory"), default=argparse.SUPPRESS
    )
    api_parser.add_argument("--config", default=argparse.SUPPRESS)
    api_parser.add_argument("--db-url", default=argparse.SUPPRESS)

    return parser


def _resolve_options(args: argparse.Namespace) -> dict[str, object]:
    """Resolve effective mode, storage, auth, and connection options."""
    if args.phase is not None:
        preset = _PHASE_PRESETS[args.phase]
        mode = str(preset["mode"])
        storage = args.storage if args.storage is not None else str(preset["storage"])
        require_auth = False if args.no_auth else bool(preset["require_auth"])
    elif args.command is not None:
        mode = str(args.command)
        default_storage = "sql" if mode == "api" else "file"
        storage = args.storage if args.storage is not None else default_storage
        require_auth = False if getattr(args, "no_auth", False) else True
    else:
        mode = "cli"
        storage = args.storage if args.storage is not None else "file"
        require_auth = False if args.no_auth else True

    return {
        "mode": mode,
        "storage": storage,
        "require_auth": require_auth,
        "config": getattr(args, "config", None),
        "db_url": getattr(args, "db_url", None),
        "host": getattr(args, "host", "127.0.0.1"),
        "port": getattr(args, "port", 8000),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Entry point for the unified TaxiTech launcher."""
    _reconfigure_utf8_streams()
    _ensure_src_on_path()

    parser = build_parser()
    args = parser.parse_args(argv)
    opts = _resolve_options(args)

    from taxitech.bootstrap import build_container

    mode = str(opts["mode"])
    console_level = logging.INFO if mode == "api" else logging.WARNING
    container = build_container(
        storage=str(opts["storage"]),
        config_path=opts["config"] if opts["config"] else None,
        db_url=opts["db_url"] if opts["db_url"] else None,
        console_log_level=console_level,
    )

    try:
        if mode == "cli":
            from taxitech.interfaces.cli.app import CLIApp

            cli_app = CLIApp(
                service=container.taximeter_service,
                auth_service=container.auth_service,
                require_auth=bool(opts["require_auth"]),
            )
            return cli_app.run()

        if mode == "gui":
            from taxitech.interfaces.gui.app import TaximeterGUI

            gui_app = TaximeterGUI(
                service=container.taximeter_service,
                auth_service=container.auth_service,
                require_auth=bool(opts["require_auth"]),
            )
            try:
                gui_app.run()
            finally:
                gui_app.destroy()
            return 0

        if mode == "api":
            import uvicorn

            from taxitech.interfaces.api.app import create_app

            api_app = create_app(container)
            uvicorn.run(
                api_app,
                host=str(opts["host"]),
                port=int(opts["port"]),
            )
            return 0

        parser.error(f"Modo desconocido: {mode}")
        return 2
    finally:
        container.close()


if __name__ == "__main__":
    raise SystemExit(main())
