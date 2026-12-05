from datetime import datetime, timedelta, timezone
import secrets

import jwt
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

# Demo credentials for learning only. No database is used.
DEMO_USERNAME = "sam"
DEMO_PASSWORD = "sam@123"

# A signing key lets the backend create and verify JWTs.
# This demo key changes each time the server starts.
SECRET_KEY = secrets.token_urlsafe(32)
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


class LoginRequest(BaseModel):  # Pydantic validates the incoming JSON.
    username: str
    password: str


def create_access_token(username: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    claims = {
        "sub": username,  # subject: who this token represents
        "exp": expires_at,  # expiry: jwt.decode will check this automatically
    }
    return jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)


@app.post("/login")
def login(credentials: LoginRequest):
    """Check credentials and issue a signed JWT when they are correct."""
    if (
        credentials.username != DEMO_USERNAME
        or credentials.password != DEMO_PASSWORD
    ):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    access_token = create_access_token(credentials.username)
    return {
        "access_token": access_token,
        "token_type": "bearer",
    }
