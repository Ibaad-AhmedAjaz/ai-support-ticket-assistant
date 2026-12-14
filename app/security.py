
import os
import time

from collections import deque
from threading import Lock

from dotenv import load_dotenv
from fastapi import HTTPException


load_dotenv()


# Configurable security limits
ANALYSIS_RATE_LIMIT = int(
    os.getenv("ANALYSIS_RATE_LIMIT", "5")
)

DAILY_ANALYSIS_LIMIT = int(
    os.getenv("DAILY_ANALYSIS_LIMIT", "100")
)

REVIEW_RATE_LIMIT = int(
    os.getenv("REVIEW_RATE_LIMIT", "20")
)

HISTORY_RATE_LIMIT = int(
    os.getenv("HISTORY_RATE_LIMIT", "30")
)


class RateLimiter:
    """Thread-safe, in-memory sliding-window rate limiter."""

    def __init__(self):
        self.requests = {}
        self.lock = Lock()
        self.last_cleanup = time.monotonic()

    def cleanup(self, now: float):
        """Remove expired request records."""

        expired_keys = []

        for key, record in self.requests.items():

            timestamps, window_seconds = record

            while (
                timestamps
                and now - timestamps[0] >= window_seconds
            ):
                timestamps.popleft()

            if not timestamps:
                expired_keys.append(key)

        for key in expired_keys:
            del self.requests[key]

        self.last_cleanup = now

    def check_many(self, limits):
        """Check and consume multiple limits atomically."""

        with self.lock:

            now = time.monotonic()

            # Periodically remove expired records
            if now - self.last_cleanup >= 60:
                self.cleanup(now)

            pending = []

            for key, limit, window_seconds in limits:

                if limit < 1 or window_seconds < 1:
                    raise ValueError(
                        "Rate limits and windows must be positive."
                    )

                if key not in self.requests:
                    self.requests[key] = (
                        deque(),
                        window_seconds
                    )

                timestamps, _ = self.requests[key]

                # Remove expired timestamps
                while (
                    timestamps
                    and now - timestamps[0] >= window_seconds
                ):
                    timestamps.popleft()

                # Reject excessive requests
                if len(timestamps) >= limit:

                    retry_after = max(
                        1,
                        int(
                            window_seconds
                            - (now - timestamps[0])
                        ) + 1
                    )

                    raise HTTPException(
                        status_code=429,
                        detail=(
                            "Request limit reached. "
                            "Please try again later."
                        ),
                        headers={
                            "Retry-After": str(retry_after)
                        }
                    )

                pending.append(timestamps)

            # Record requests only when all limits pass
            for timestamps in pending:
                timestamps.append(now)

    def check(
        self,
        key: str,
        limit: int,
        window_seconds: int
    ):
        """Check a single rate limit."""

        self.check_many([
            (key, limit, window_seconds)
        ])

    def reset(self):
        """Reset rate limiter state for automated testing."""

        with self.lock:
            self.requests.clear()
            self.last_cleanup = time.monotonic()


# Shared application rate limiter
rate_limiter = RateLimiter()


def protect_ticket_analysis(client_ip: str):
    """Limit individual and global ticket analysis requests."""

    rate_limiter.check_many([
        (
            f"analysis:{client_ip}",
            ANALYSIS_RATE_LIMIT,
            60
        ),
        (
            "analysis:global",
            DAILY_ANALYSIS_LIMIT,
            86400
        )
    ])


def protect_review(client_ip: str):
    """Limit human review requests."""

    rate_limiter.check(
        key=f"review:{client_ip}",
        limit=REVIEW_RATE_LIMIT,
        window_seconds=60
    )


def protect_review_history(client_ip: str):
    """Limit review history requests."""

    rate_limiter.check(
        key=f"history:{client_ip}",
        limit=HISTORY_RATE_LIMIT,
        window_seconds=60
    )
