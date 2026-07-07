"""
Authentication & authorization (Priority 13).

  - Password hashing via bcrypt (passlib).
  - JWT issuance/verification (python-jose).
  - Role hierarchy: admin > operator > viewer.
  - FastAPI dependencies for "require logged in" and "require role".
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from models import User

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

ROLE_RANK = {"viewer": 0, "operator": 1, "admin": 2}


def hash_password(raw: str) -> str:
    return pwd_ctx.hash(raw)


def verify_password(raw: str, hashed: str) -> bool:
    return pwd_ctx.verify(raw, hashed)


def create_access_token(username: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.auth.access_token_minutes
    )
    payload = {"sub": username, "role": role, "exp": expire}
    return jwt.encode(
        payload, settings.auth.secret_key, algorithm=settings.auth.algorithm
    )


def _decode(token: str) -> dict:
    return jwt.decode(
        token, settings.auth.secret_key, algorithms=[settings.auth.algorithm]
    )


def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    cred_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise cred_exc
    try:
        payload = _decode(token)
        username = payload.get("sub")
        if not username:
            raise cred_exc
    except JWTError:
        raise cred_exc
    user = db.query(User).filter(User.username == username).first()
    if user is None or not user.active:
        raise cred_exc
    return user


def require_role(min_role: str):
    """Dependency factory enforcing a minimum role rank."""
    threshold = ROLE_RANK[min_role]

    def _dep(user: User = Depends(get_current_user)) -> User:
        if ROLE_RANK.get(user.role, -1) < threshold:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role >= {min_role}",
            )
        return user

    return _dep


def bootstrap_admin(db: Session) -> None:
    """Create a seed admin if the users table is empty."""
    if db.query(User).count() > 0:
        return
    admin = User(
        username=settings.auth.bootstrap_admin_user,
        password_hash=hash_password(settings.auth.bootstrap_admin_pass),
        role="admin",
        active=True,
    )
    db.add(admin)
    db.commit()
