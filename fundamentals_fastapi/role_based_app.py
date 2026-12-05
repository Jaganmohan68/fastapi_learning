from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

# Demo accounts for learning. We are not using a database yet.
DEMO_USERS = {
    "sam": {
        "password": "sam@123",
        "role": "user",
    },
    "admin": {
        "password": "admin123",
        "role": "admin",
    },
}

class LoginRequest(BaseModel):
    username: str
    password: str


@app.post("/login")
def login(credentials: LoginRequest):
    user = DEMO_USERS.get(credentials.username)

    if user is None or user["password"] != credentials.password:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    return {
        "message": "Login successful",
        "username": credentials.username,
        "role": user["role"],
    }
