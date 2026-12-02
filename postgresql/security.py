import os
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()
JWT_ALGORITHM = "HS256"

try:
    ACCESS_TOKEN_EXPIRE_MINUTES = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    )
except ValueError as exc:
    raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be a whole number") from exc

if ACCESS_TOKEN_EXPIRE_MINUTES < 1:
    raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be at least 1")


def _get_secret_key() -> str:
    secret_key = os.getenv("SECRET_KEY")
    if not secret_key:
        raise RuntimeError("Set the SECRET_KEY environment variable before using authentication")
    if len(secret_key.encode("utf-8")) < 32:
        raise RuntimeError("SECRET_KEY must contain at least 32 bytes; generate a random key")
    return secret_key


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(subject: str) -> str:
    secret_key = _get_secret_key()
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    token_data = {"sub": subject, "exp": expires_at}
    return jwt.encode(token_data, secret_key, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    secret_key = _get_secret_key()
    try:
        return jwt.decode(
            token,
            secret_key,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError as exc:
        raise ValueError("Invalid or expired access token") from exc

# Here’s what each part does:

# - from pwdlib import PasswordHash imports the password hashing tool.
# - PasswordHash.recommended() sets up its recommended hashing method.
# - hash_password(...) turns a plain password into a hash for storage.
# - verify_password(...) checks a login password against its stored hash and returns True or False.
