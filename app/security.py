from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from threading import Lock
from uuid import uuid4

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

_login_attempts: dict[str, deque[datetime]] = defaultdict(deque)
_login_attempts_lock = Lock()
_redis_client = None
_redis_client_url = None

# Atomically prune/check/add every key. Login attempts are counted before password
# verification so parallel requests cannot race through the check then increment.
_REDIS_CONSUME_SCRIPT = """
local window = tonumber(ARGV[1])
local now = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]
for i, key in ipairs(KEYS) do
  redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
  if redis.call('ZCARD', key) >= limit then return 0 end
end
for i, key in ipairs(KEYS) do
  redis.call('ZADD', key, now, member .. ':' .. i)
  redis.call('EXPIRE', key, window + 1)
end
return 1
"""


def _rate_limit_keys(keys: list[str]) -> list[str]:
    # Do not expose phone numbers or IPs as Redis key names.
    return [f"nova:login:{sha256(key.encode()).hexdigest()}" for key in keys]


def _get_redis_client():
    global _redis_client, _redis_client_url
    if not settings.rate_limit_redis_url:
        return None
    if _redis_client is None or _redis_client_url != settings.rate_limit_redis_url:
        from redis import Redis

        _redis_client = Redis.from_url(settings.rate_limit_redis_url, decode_responses=True, socket_connect_timeout=2, socket_timeout=2)
        _redis_client_url = settings.rate_limit_redis_url
    return _redis_client


def check_login_rate_limit(keys: list[str]) -> None:
    now = datetime.now(timezone.utc)
    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            allowed = redis_client.eval(
                _REDIS_CONSUME_SCRIPT,
                len(keys),
                *_rate_limit_keys(keys),
                settings.login_rate_limit_window_seconds,
                now.timestamp(),
                settings.login_rate_limit_attempts,
                uuid4().hex,
            )
        except Exception as error:
            # Never silently fall back to per-process state when Redis was configured.
            raise HTTPException(status_code=503, detail="Login protection is temporarily unavailable") from error
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts. Please try again later.",
                headers={"Retry-After": str(settings.login_rate_limit_window_seconds)},
            )
        return

    cutoff = now - timedelta(seconds=settings.login_rate_limit_window_seconds)
    with _login_attempts_lock:
        for key in list(_login_attempts):
            while _login_attempts[key] and _login_attempts[key][0] <= cutoff:
                _login_attempts[key].popleft()
            if not _login_attempts[key]:
                del _login_attempts[key]
        if any(len(_login_attempts[key]) >= settings.login_rate_limit_attempts for key in keys):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts. Please try again later.",
                headers={"Retry-After": str(settings.login_rate_limit_window_seconds)},
            )
        for key in keys:
            _login_attempts[key].append(now)


def record_login_failure(keys: list[str]) -> None:
    """Deprecated compatibility no-op: check_login_rate_limit now consumes atomically."""
    return None


def clear_login_failures(key: str) -> None:
    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            redis_client.delete(*_rate_limit_keys([key]))
        except Exception as error:
            raise HTTPException(status_code=503, detail="Login protection is temporarily unavailable") from error
        return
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
