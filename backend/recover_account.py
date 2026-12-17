"""Local interactive password recovery; run from backend with its existing .env."""
import argparse
import getpass
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

from database.database import Base, SessionLocal, engine
from models.user import UserDB
from auth.routes import find_login_user
from auth.security import hash_password

parser = argparse.ArgumentParser(description="List local accounts or reset an existing account password.")
group = parser.add_mutually_exclusive_group(required=True)
group.add_argument("--list", action="store_true", help="List local usernames, roles and active status")
group.add_argument("--reset", metavar="USERNAME_OR_EMAIL", help="Interactively reset an existing password")
args = parser.parse_args()
Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    if args.list:
        rows = db.query(UserDB).order_by(UserDB.id).all()
        print("Accounts in the database configured for this backend:")
        if engine.url.get_backend_name() == "sqlite" and engine.url.database:
            print(f"SQLite file: {Path(engine.url.database).resolve()}")
        for user in rows:
            print(f"{user.username} | {user.role} | {'active' if user.is_active else 'inactive'}")
        if not rows:
            print("No accounts found. Register or provision an operator using the same backend configuration.")
    else:
        user = find_login_user(db, args.reset)
        if not user:
            raise SystemExit("Account not found. Verify the username and DATABASE_URL.")
        password = getpass.getpass("New password (8+ characters): ")
        confirm = getpass.getpass("Repeat new password: ")
        if password != confirm or len(password) < 8 or len(password.encode()) > 72:
            raise SystemExit("Passwords must match and contain 8+ characters, maximum 72 bytes.")
        user.password_hash = hash_password(password)
        db.commit()
        print(f"Password reset for {user.username}. Account status and role are unchanged.")
