from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from threading import Lock

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
JWT_ALGORITHM = "HS256"

# Process-local throttling is a defense-in-depth fallback; see deployment notes for
# multi-worker deployments, where a shared rate-limit backend is required.
_login_attempts: dict[str, deque[datetime]] = defaultdict(deque)
_login_attempts_lock = Lock()


def _prune_attempts(now: datetime) -> None:
    cutoff = now - timedelta(seconds=settings.login_rate_limit_window_seconds)
    for key in list(_login_attempts):
        while _login_attempts[key] and _login_attempts[key][0] <= cutoff:
            _login_attempts[key].popleft()
        if not _login_attempts[key]:
            del _login_attempts[key]
    if len(_login_attempts) > 10000:
        for key in list(_login_attempts)[: len(_login_attempts) - 10000]:
            del _login_attempts[key]


def check_login_rate_limit(keys: list[str]) -> None:
    now = datetime.now(timezone.utc)
    with _login_attempts_lock:
        _prune_attempts(now)
        if any(len(_login_attempts[key]) >= settings.login_rate_limit_attempts for key in keys):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts. Please try again later.",
                headers={"Retry-After": str(settings.login_rate_limit_window_seconds)},
            )


def record_login_failure(keys: list[str]) -> None:
    now = datetime.now(timezone.utc)
    with _login_attempts_lock:
        _prune_attempts(now)
        for key in keys:
            _login_attempts[key].append(now)


def clear_login_failures(key: str) -> None:
    with _login_attempts_lock:
        _login_attempts.pop(key, None)


def hash_password(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        if len(password.encode("utf-8")) > 72:
            return False
        return pwd_context.verify(password, hashed)
    except (ValueError, TypeError):
        return False


def create_access_token(sub: str) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": sub, "iat": now, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=JWT_ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not isinstance(user_id, str) or not user_id.isdecimal():
            raise credentials_error
        user = db.get(User, int(user_id))
    except (JWTError, ValueError, TypeError, OverflowError):
        raise credentials_error
    if user is None:
        raise credentials_error
    return user


def require_roles(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Not enough permissions")
        return user
    return checker
