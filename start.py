"""One-command upgrade/launch. Uses stdlib only until backend dependencies are ready."""
import argparse
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
from contextlib import closing
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
ENV = BACKEND / ".env"
DB = BACKEND / "tickets.db"


def find_previous():
    for parent in (ROOT.parent, ROOT.parent.parent, Path.home() / "Downloads"):
        for candidate in (
            parent / "ResolveMind-AI-Phase2" / "ResolveMind-AI" / "backend",
            parent / "ResolveMind-AI-Phase2" / "backend",
        ):
            if candidate != BACKEND and (candidate / ".env").is_file():
                return candidate
    return None


def value(text, name):
    match = re.search(r"(?m)^\s*" + re.escape(name) + r"\s*=([^\r\n]*)", text)
    return match.group(1).strip().strip("\"'") if match else ""


def set_value(text, name, val):
    pattern = re.compile(r"(?m)^\s*" + re.escape(name) + r"\s*=[^\r\n]*")
    if pattern.search(text):
        return pattern.sub(lambda _: name + "=" + val, text)
    return text.rstrip() + "\n" + name + "=" + val + "\n"


def initialize(previous):
    # Never overwrite a local database or a previous installation. Copy SQLite via
    # its backup API (including committed WAL changes), so a running Phase 2 is safe.
    if ENV.exists():
        config = ENV.read_text(encoding="utf-8-sig")
    else:
        if previous:
            config = (previous / ".env").read_text(encoding="utf-8-sig")
            old_url = value(config, "DATABASE_URL") or "sqlite:///./tickets.db"
            if not old_url.startswith("sqlite:///"):
                raise SystemExit("Previous database is not a local SQLite file. Use --no-import for a fresh demo.")
            path = Path(old_url[len("sqlite:///"):])
            old_db = path if path.is_absolute() else previous / path
            if old_db.resolve() != DB.resolve() and old_db.is_file() and not DB.exists():
                print("Copying committed Phase 2 account and incident records (old database stays untouched).", flush=True)
                temp = DB.with_suffix(".importing")
                try:
                    with closing(sqlite3.connect(old_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=15)) as source:
                        with closing(sqlite3.connect(temp)) as dest:
                            source.backup(dest)
                    temp.replace(DB)
                finally:
                    if temp.exists():
                        temp.unlink()
            print("Reusing your existing Phase 2 settings locally (including Cloud memory configuration).", flush=True)
        else:
            config = (BACKEND / ".env.example").read_text(encoding="utf-8-sig")
            print("No previous installation found. Starting a fresh local demo.", flush=True)
        config = set_value(config, "DATABASE_URL", "sqlite:///./tickets.db")
        # New local app has its own sessions. Existing password hashes remain valid.
        config = set_value(config, "JWT_SECRET_KEY", secrets.token_urlsafe(48))

    if value(config, "JWT_SECRET_KEY") in ("", "replace-with-a-long-random-secret"):
        config = set_value(config, "JWT_SECRET_KEY", secrets.token_urlsafe(48))
    if not value(config, "ALERT_WEBHOOK_KEY"):
        config = set_value(config, "ALERT_WEBHOOK_KEY", secrets.token_urlsafe(32))
    # Use canonical Cloud base only when the old public Cloud URL was configured.
    if value(config, "HINDSIGHT_API_URL").rstrip("/") == "https://api.hindsight.vectorize.io":
        config = set_value(config, "HINDSIGHT_API_URL", "https://api.hindsight.ai")
    ENV.write_text(config.rstrip() + "\n", encoding="utf-8")
    try:
        ENV.chmod(0o600)
    except OSError:
        pass


def venv_python(folder):
    return folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


PROBE = ("import fastapi, uvicorn, pydantic, sqlalchemy, dotenv, jose, bcrypt, "
         "multipart, email_validator, httpx, hindsight_client, chromadb; from google import genai")


def ready(executable):
    if not Path(executable).is_file():
        return False
    try:
        return subprocess.run([str(executable), "-c", PROBE],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=40).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def choose_python(previous):
    own = venv_python(BACKEND / ".venv")
    if ready(own):
        return own
    if previous:
        prior = venv_python(previous / ".venv")
        if ready(prior):
            print("Using your existing Phase 2 Python dependencies (no reinstall).", flush=True)
            return prior
    if ready(sys.executable):
        return Path(sys.executable)
    print("Installing Python dependencies. Internet access is required only for first-time installation.", flush=True)
    if not own.is_file():
        subprocess.check_call([sys.executable, "-m", "venv", str(BACKEND / ".venv")])
    subprocess.check_call([str(own), "-m", "pip", "install", "-r", str(BACKEND / "requirements.txt")])
    if not ready(own):
        raise SystemExit("Dependency check did not pass. Check the installation output.")
    return own


def main():
    parser = argparse.ArgumentParser(description="Launch ResolveMind AI.")
    parser.add_argument("--from", dest="previous", type=Path, help="Path to previous Phase 2 backend folder")
    parser.add_argument("--no-import", action="store_true", help="Don't discover/import Phase 2 automatically")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--reset", metavar="USERNAME", help="Reset a local account password")
    options = parser.parse_args()
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10+ required; Python 3.11/3.12 recommended.")
    previous = None if options.no_import else (options.previous.resolve() if options.previous else find_previous())
    if previous and not (previous / ".env").is_file():
        raise SystemExit("Previous backend must contain its .env file.")
    initialize(previous)
    interpreter = choose_python(previous)
    if options.reset:
        # Run recovery with the same configuration as the launcher.
        env = os.environ.copy()
        for name in ("DATABASE_URL", "JWT_SECRET_KEY"):
            env.pop(name, None)
        return subprocess.call([str(interpreter), "recover_account.py", "--reset", options.reset], cwd=BACKEND, env=env)
    args = [str(interpreter), "run_local.py", "--port", str(options.port)]
    if options.no_browser:
        args.append("--no-browser")
    return subprocess.call(args, cwd=BACKEND)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nStopped.")
    except (OSError, subprocess.CalledProcessError, sqlite3.Error) as exc:
        print(f"Startup failed: {type(exc).__name__}. {exc}", file=sys.stderr)
        raise SystemExit(1)
