import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

settings = get_settings()
password_hasher = PasswordHash.recommended()

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hasher.verify(plain_password, hashed_password)


def create_access_token(
    subject: str | int,
    role: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[dict[str, Any]]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None


def generate_random_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _derive_stream_key(nonce: bytes) -> bytes:
    return hashlib.sha256(settings.SECRET_KEY.encode("utf-8") + nonce).digest()


def encrypt_qr_token(token: str) -> str:
    """Authenticated stream-cipher encryption for QR token display/re-rendering."""
    nonce = secrets.token_bytes(16)
    plain = token.encode("utf-8")
    key = _derive_stream_key(nonce)
    cipher = bytes(b ^ key[i % len(key)] for i, b in enumerate(plain))
    mac = hmac.new(settings.SECRET_KEY.encode("utf-8"), nonce + cipher, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + mac + cipher).decode("ascii")


def decrypt_qr_token(encrypted: str) -> Optional[str]:
    try:
        raw = base64.urlsafe_b64decode(encrypted.encode("ascii"))
        nonce, mac, cipher = raw[:16], raw[16:48], raw[48:]
        expected_mac = hmac.new(
            settings.SECRET_KEY.encode("utf-8"), nonce + cipher, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(mac, expected_mac):
            return None
        key = _derive_stream_key(nonce)
        plain = bytes(b ^ key[i % len(key)] for i, b in enumerate(cipher))
        return plain.decode("utf-8")
    except Exception:
        return None
