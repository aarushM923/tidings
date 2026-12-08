"""Copy the keys the scheduled jobs need from .env into GitHub Actions secrets.

Run it from the repo root with:  make github-secrets

Each value is read from .env and handed to the GitHub CLI (`gh secret set`) on its standard
input, so it is never printed or put on a command line. Needs `gh auth login` done once.
Phase 3 needs only these four; later phases add theirs here.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

NEEDED = ("DATABASE_URL", "SEC_CONTACT_EMAIL", "FINNHUB_API_KEY", "ANTHROPIC_API_KEY")
OPTIONAL = ("TIINGO_API_KEY",)  # copied when filled in; the jobs work without it
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#") and "=" in line:
            name, _, value = line.partition("=")
            values[name.strip()] = value.strip()
    return values


def main() -> int:
    env = read_env(ENV_FILE)
    missing = [name for name in NEEDED if not env.get(name)]
    if missing:
        print(f"Fill these in .env first: {', '.join(missing)}")
        return 1
    gh = shutil.which("gh")
    if gh is None:
        print("The GitHub CLI is not installed. Install it with: brew install gh")
        return 1
    for name in NEEDED + tuple(n for n in OPTIONAL if env.get(n)):
        # Fixed arguments; the value goes in on standard input, never on the command line.
        result = subprocess.run([gh, "secret", "set", name], input=env[name], text=True)  # noqa: S603
        if result.returncode != 0:
            print(f"Could not set {name}. Is the GitHub CLI signed in? Try: gh auth status")
            return 1
    print("Done. The names now in GitHub (values are never shown):")
    return subprocess.run([gh, "secret", "list"]).returncode  # noqa: S603


if __name__ == "__main__":
    sys.exit(main())
