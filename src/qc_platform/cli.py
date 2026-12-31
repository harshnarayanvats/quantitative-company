"""Minimal command-line entrypoint for qc_platform."""

import argparse
import json
import sys
from collections.abc import Sequence

import uvicorn
from pydantic import ValidationError

from qc_platform import __version__
from qc_platform.config import Settings


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qc_platform",
        description="Minimal CLI for the qc_platform engineering foundation.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("version", help="Print package version.")
    subparsers.add_parser("check-config", help="Validate environment settings safely.")
    subparsers.add_parser("serve", help="Run the minimal FastAPI server via Uvicorn.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the CLI command and return a process exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "version":
        print(f"qc_platform {__version__}")
        return 0

    try:
        settings = Settings()
    except ValidationError:
        print("Configuration validation failed.", file=sys.stderr)
        return 1

    if args.command == "check-config":
        summary = {
            "app_name": settings.app_name,
            "app_env": settings.app_env.value,
            "host": settings.host,
            "port": settings.port,
            "log_level": settings.log_level.value,
            "log_json": settings.log_json,
            "database_configured": settings.database_url is not None,
        }
        print(json.dumps(summary, sort_keys=True))
        return 0

    if args.command == "serve":
        uvicorn.run(
            "qc_platform.api:create_app",
            factory=True,
            host=settings.host,
            port=settings.port,
            log_config=None,
            access_log=False,
        )
        return 0

    return 2
