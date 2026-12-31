"""Minimal FastAPI application package (health, readiness, and version endpoints only)."""

from qc_platform.api.app import create_app

__all__ = ["create_app"]
