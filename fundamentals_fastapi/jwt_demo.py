import secrets
from datetime import datetime, timedelta, timezone

import jwt


SECRET_KEY = secrets.token_urlsafe(32)
ALGORITHM = "HS256"
EXPIRE_TIME = 30

payload = {
    "sub": "demo-user",
    "exp": datetime.now(timezone.utc) + timedelta(minutes=EXPIRE_TIME),
}
def jwtt():
    res = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return(res)
