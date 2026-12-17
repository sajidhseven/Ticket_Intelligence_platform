"""Create or promote an operator locally. Do not expose as an HTTP endpoint."""
import argparse
import getpass
from dotenv import load_dotenv

load_dotenv()
from database.database import Base, SessionLocal, engine
from models.user import UserDB
from auth.security import hash_password

parser = argparse.ArgumentParser()
parser.add_argument("username")
parser.add_argument("--email", required=True)
parser.add_argument("--role", choices=["admin", "support_agent"], default="support_agent")
args = parser.parse_args()
Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    user = db.query(UserDB).filter_by(username=args.username).first()
    if user:
        if user.email.casefold() != args.email.strip().casefold():
            raise SystemExit("Existing username has a different email; no changes made.")
        user.role = args.role
    else:
        password = getpass.getpass("Password (8+ characters): ")
        if len(password) < 8 or len(password.encode()) > 72:
            raise SystemExit("Password must be at least 8 characters and no more than 72 bytes.")
        user = UserDB(username=args.username, email=args.email, password_hash=hash_password(password),
                      role=args.role, is_active=True)
        db.add(user)
    db.commit()
print(f"Operator {args.username} provisioned as {args.role}.")
