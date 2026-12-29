"""Create private, random credentials for local professional demo portals."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from secrets import token_urlsafe

ENV_FILE = Path(".env")
ENV_TEMPLATE = Path(".env.example")
ACCOUNTS_KEY = "DEMO_PROFESSIONAL_ACCOUNTS"
FACILITY_ID = "synthetic-lagos-demo-001"


def _set_env_value(content: str, key: str, value: str) -> str:
    """Replace a key once, or append it when absent."""
    lines = [line for line in content.splitlines() if not line.startswith(f"{key}=")]
    lines.append(f"{key}={value}")
    return "\n".join(lines) + "\n"


def main() -> None:
    """Generate credentials once without printing them to the terminal."""
    if not ENV_FILE.exists():
        if not ENV_TEMPLATE.is_file():
            raise FileNotFoundError(".env.example is missing; cannot create local settings.")
        shutil.copyfile(ENV_TEMPLATE, ENV_FILE)

    content = ENV_FILE.read_text(encoding="utf-8")
    configured = next(
        (
            line.partition("=")[2]
            for line in content.splitlines()
            if line.startswith("DEMO_PROFESSIONAL_ACCOUNTS=")
        ),
        "",
    )
    if configured.strip():
        print("Professional demo credentials are already configured in the ignored .env file.")
        return

    clinician_token = token_urlsafe(32)
    facility_token = token_urlsafe(32)
    accounts = f"{clinician_token}:reviewer,{facility_token}:{FACILITY_ID}"
    ENV_FILE.write_text(_set_env_value(content, ACCOUNTS_KEY, accounts), encoding="utf-8")
    if os.name == "posix":
        ENV_FILE.chmod(0o600)
    print(
        "Generated local clinician and facility credentials in ignored .env; "
        "no credentials were printed."
    )


if __name__ == "__main__":
    main()
