"""Request limits per user (asking) and per client IP (sign-in), in memory.

ponytail: one process only; with several workers or servers each counts alone, move the counts to Postgres or Redis then.
"""
import time
from collections import defaultdict, deque
from threading import Lock

from app.api.errors import ApiError
from app.api.settings import ASK_LIMIT, AUTH_LIMIT


class Limiter:
    def __init__(self, count: int, seconds: int):
        self.count, self.seconds = count, seconds
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = Lock()

    def hit(self, key: str) -> None:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and q[0] <= now - self.seconds:
                q.popleft()
            if len(q) >= self.count:
                raise ApiError(429, "rate_limited", "Слишком много запросов, подождите немного")
            q.append(now)


ask = Limiter(*ASK_LIMIT)
auth = Limiter(*AUTH_LIMIT)
