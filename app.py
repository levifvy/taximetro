"""Punto de entrada ASGI/FastAPI para Vercel Fluid Compute y plataformas cloud."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from taxitech.interfaces.api.app import create_app

app = create_app()

__all__ = ["app"]
