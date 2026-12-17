"""Use one loopback-only server for the API and bundled React interface."""
import argparse
from pathlib import Path
import secrets
import socket
import threading
import time
from urllib.request import build_opener, ProxyHandler
import webbrowser
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"), override=True)
import uvicorn
from local_app import app
from database.database import SessionLocal
from models.user import UserDB
from auth.security import hash_password


def ensure_admin():
    with SessionLocal() as db:
        if db.query(UserDB).filter_by(role="admin", is_active=True).first():
            print("Existing administrator found. Log in with your current username/password.", flush=True)
            return
        # Fresh demo: unique random password, never hard-coded in the package.
        username = "admin"
        while db.query(UserDB).filter_by(username=username).first():
            username = "admin-" + secrets.token_hex(3)
        password = secrets.token_urlsafe(15)
        db.add(UserDB(username=username, email=f"{username}@resolvemind.example",
                       password_hash=hash_password(password), role="admin", is_active=True))
        db.commit()
        print("\n===== FIRST LOCAL LOGIN =====", flush=True)
        print("Username:", username, flush=True)
        print("Password:", password, flush=True)
        print("Save this password privately. It is not printed again.", flush=True)
        print("============================\n", flush=True)


def open_when_ready(url):
    opener = build_opener(ProxyHandler({}))
    for _ in range(80):
        try:
            with opener.open(url + "/api/health", timeout=1) as result:
                if result.status == 200:
                    webbrowser.open(url + "/incidents")
                    return
        except Exception:
            time.sleep(0.25)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    ensure_admin()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        try:
            sock.bind(("127.0.0.1", args.port))
        except OSError:
            sock.bind(("127.0.0.1", 0))
        sock.listen(128)
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        print("\nResolveMind AI:", url + "/incidents", flush=True)
        print("API documentation:", url + "/api/docs", flush=True)
        print("Keep this window open. Ctrl+C stops the application.", flush=True)
        if not args.no_browser:
            threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
        uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=sock.getsockname()[1], log_level="info")).run(sockets=[sock])
    finally:
        sock.close()


if __name__ == "__main__":
    main()
