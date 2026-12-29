"""Prepare private local settings for the loopback Docker Compose stack."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import quote

ENV_FILE = Path(".env")
ENV_TEMPLATE = Path(".env.example")


def _value(content: str, key: str, fallback: str = "") -> str:
    return next(
        (line.partition("=")[2] for line in content.splitlines() if line.startswith(f"{key}=")),
        fallback,
    )


def _set(content: str, key: str, value: str) -> str:
    lines = [line for line in content.splitlines() if not line.startswith(f"{key}=")]
    lines.append(f"{key}={value}")
    return "\n".join(lines) + "\n"


def main() -> None:
    """Create a random local database password without printing it."""
    if not ENV_FILE.exists():
        if not ENV_TEMPLATE.is_file():
            raise FileNotFoundError(".env.example is missing; cannot create local settings.")
        shutil.copyfile(ENV_TEMPLATE, ENV_FILE)

    content = ENV_FILE.read_text(encoding="utf-8")
    password = _value(content, "POSTGRES_PASSWORD").strip()
    generated = not password
    if generated:
        password = token_urlsafe(32)
        content = _set(content, "POSTGRES_PASSWORD", password)

    database_url = _value(content, "DATABASE_URL")
    if generated or not database_url.startswith("postgresql+psycopg://"):
        port = _value(content, "POSTGRES_PORT", "5432").strip() or "5432"
        database_url = (
            "postgresql+psycopg://community_health_ai:"
            f"{quote(password, safe='')}@127.0.0.1:{port}/community_health_ai"
        )
        content = _set(content, "DATABASE_URL", database_url)

    ENV_FILE.write_text(content, encoding="utf-8")
    if os.name == "posix":
        ENV_FILE.chmod(0o600)
    print("Local Compose settings are ready in ignored .env; no credentials were printed.")


if __name__ == "__main__":
    main()
