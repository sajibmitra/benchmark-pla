"""Load benchmark-pla/IBM-Heron-QC/.env into process environment (no-op if missing)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"


def load_dotenv(path: Path | None = None) -> Path | None:
    """Parse KEY=VALUE lines into os.environ if not already set."""
    import os

    env_file = path or ENV_PATH
    if not env_file.is_file():
        return None
    try:
        from dotenv import load_dotenv as _load
    except ImportError:
        _load = None

    if _load is not None:
        _load(env_file, override=False)
        return env_file

    # Minimal fallback without python-dotenv
    for raw in env_file.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value
    return env_file
