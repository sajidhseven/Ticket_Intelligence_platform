"""Authentication and shared safe account creation."""
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, StringConstraints
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from database.database import get_db
from models.user import UserDB
from auth.security import hash_password, verify_password, create_access_token, credential_version
from auth.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])
Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class RegisterRequest(BaseModel):
    username: Username
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    role: str
    is_active: bool
    model_config = {"from_attributes": True}


def validate_password(password):
    if len(password) < 8 or len(password.encode("utf-8")) > 72:
        raise HTTPException(400, "Password must contain at least 8 characters and at most 72 UTF-8 bytes.")


def create_user(db, request, role="viewer"):
    validate_password(request.password)
    username = request.username.strip()
    email = str(request.email).casefold()
    # Prevent ambiguous username/email login identifiers for new accounts.
    existing = db.query(UserDB).filter(or_(
        func.lower(UserDB.username) == username.lower(),
        func.lower(UserDB.email) == email.lower(),
        func.lower(UserDB.username) == email.lower(),
        func.lower(UserDB.email) == username.lower(),
    )).first()
    if existing:
        raise HTTPException(409, "Username or email already exists")
    user = UserDB(username=username, email=email, password_hash=hash_password(request.password),
                  role=role, is_active=True)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username or email already exists")
    return user


def find_login_user(db, identifier):
    username = identifier.strip()
    # Prefer exact usernames, preserving compatibility with existing accounts.
    user = db.query(UserDB).filter(UserDB.username == username).first()
    if user:
        return user
    candidates = db.query(UserDB).filter(or_(
        func.lower(UserDB.username) == username.lower(),
        func.lower(UserDB.email) == username.lower(),
    )).limit(2).all()
    return candidates[0] if len(candidates) == 1 else None


@router.post("/register", response_model=UserResponse)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    # Public registration never grants elevated permissions.
    user = create_user(db, request, role="viewer")
    db.commit()
    db.refresh(user)
    return user


@router.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = find_login_user(db, form_data.username)
    if user is None or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(401, "Incorrect username, email or password", headers={"WWW-Authenticate": "Bearer"})
    if not user.is_active:
        raise HTTPException(403, "User account is inactive")
    token = create_access_token({"sub": str(user.id), "cv": credential_version(user.password_hash)})
    return {"access_token": token, "token_type": "bearer",
            "user": UserResponse.model_validate(user).model_dump()}


@router.get("/me", response_model=UserResponse)
def me(current_user: UserDB = Depends(get_current_user)):
    return current_user
