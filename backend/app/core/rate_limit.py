import time
from collections import defaultdict
from fastapi import HTTPException, status
from app.core.config import settings


class LoginRateLimiter:
    """In-memory sliding window rate limiter for login brute-force protection."""

    def __init__(
        self,
        max_attempts: int | None = None,
        window_seconds: int | None = None,
    ) -> None:
        self.max_attempts = max_attempts or settings.LOGIN_MAX_FAILED_ATTEMPTS
        self.window_seconds = window_seconds or settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
        self._attempts: dict[str, list[float]] = defaultdict(list)

    def check_rate_limit(self, key: str) -> None:
        """Check if key (e.g. email or client IP) has exceeded failed attempt limits."""
        now = time.time()
        # Filter attempts within window
        recent_attempts = [t for t in self._attempts[key] if now - t < self.window_seconds]
        self._attempts[key] = recent_attempts

        if len(recent_attempts) >= self.max_attempts:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Please try again later.",
                headers={"Retry-After": str(self.window_seconds)},
            )

    def record_failure(self, key: str) -> None:
        """Record a failed login attempt."""
        self._attempts[key].append(time.time())

    def reset(self, key: str) -> None:
        """Reset attempts for a key on successful login."""
        if key in self._attempts:
            del self._attempts[key]


login_rate_limiter = LoginRateLimiter()
