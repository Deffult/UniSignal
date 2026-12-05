"""Deterministic sliding-window rate limiter with an injectable clock (caller passes `now`).

Thread-safe: FastAPI runs sync endpoints in a thread pool, so every access goes through one lock.

NOTE: state is in process memory. Run ONE API worker (or put a shared limiter such as Redis behind this class)
otherwise each worker enforces its own limits."""
import threading
from collections import defaultdict, deque
from datetime import datetime

PURGE_EVERY = 500        # checks between sweeps of idle keys
IDLE_SECONDS = 3600      # keys unused for this long (or longer than their own window) are dropped (bounds memory)


class RateLimiter:
    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._win: dict[str, int] = {}
        self._ops = 0
        self._lock = threading.Lock()

    def _sweep(self, now: datetime) -> None:  # caller holds the lock
        stale = [k for k, q in self._hits.items()
                 if not q or (now - q[-1]).total_seconds() >= max(IDLE_SECONDS, self._win.get(k, 0))]
        for k in stale:
            del self._hits[k]
            self._win.pop(k, None)

    def blocked(self, key: str, limit: int, window_s: int, now: datetime) -> tuple[bool, int]:
        """Read-only check: would `key` be refused right now? Does not record a hit."""
        with self._lock:
            q = self._hits.get(key)
            if not q:
                return False, 0
            live = [t for t in q if (now - t).total_seconds() < window_s]
            if len(live) >= limit:
                return True, max(1, int(window_s - (now - live[0]).total_seconds()))
            return False, 0

    def check(self, key: str, limit: int, window_s: int, now: datetime) -> tuple[bool, int]:
        """Records a hit if allowed. Returns (allowed, retry_after_seconds)."""
        with self._lock:
            self._ops += 1
            if self._ops % PURGE_EVERY == 0:
                self._sweep(now)
            q = self._hits[key]
            self._win[key] = window_s
            while q and (now - q[0]).total_seconds() >= window_s:
                q.popleft()
            if len(q) >= limit:
                return False, max(1, int(window_s - (now - q[0]).total_seconds()))
            q.append(now)
            return True, 0

    def size(self) -> int:
        with self._lock:
            return len(self._hits)
