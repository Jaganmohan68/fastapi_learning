from collections import defaultdict, deque
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request, status

LOGIN_ATTEMPT_LIMIT = 3
LOGIN_WINDOW_SECONDS = 30

_attempts_by_ip: dict[str, deque[float]] = defaultdict(deque)
_attempts_lock = Lock()


def check_login_rate_limit(request: Request) -> None:
    """Allow at most five login requests per client IP in each 60-second window."""
    client_ip = request.client.host if request.client else "unknown"
    now = monotonic()
    cutoff = now - LOGIN_WINDOW_SECONDS

    with _attempts_lock:
        # Remove old attempts and IP entries so this in-memory store stays small.
        for ip, attempts in list(_attempts_by_ip.items()):
            while attempts and attempts[0] <= cutoff:
                attempts.popleft()
            if not attempts:
                del _attempts_by_ip[ip]

        attempts = _attempts_by_ip[client_ip]
        if len(attempts) >= LOGIN_ATTEMPT_LIMIT:
            retry_after = ceil(LOGIN_WINDOW_SECONDS - (now - attempts[0]))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts. Try again shortly.",
                headers={"Retry-After": str(retry_after)},
            )

        attempts.append(now)
