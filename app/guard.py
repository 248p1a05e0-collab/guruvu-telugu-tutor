"""Who may spend Sarvam credits on this demo, and how much.

Two guards, both in front of every route that would make a paid model call:

- An access key. A live call needs the key in the link (``?key=...``), in an
  ``X-Guruvu-Key`` header, or as a short signed token minted from it, so a
  stranger who finds the URL cannot spend the owner's credits. It fails closed:
  live mode with no key configured refuses to answer at all.
- Caps. A per-IP hourly cap and a global daily cap, both hard stops. They return
  429 and never fall through to a model call.

The keyless demo never reaches this module's spending path: mock mode answers
from local text, so anyone can still open the page and try it.
"""
from __future__ import annotations

import hashlib
import hmac
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field


def _signature(secret: str, expiry: int) -> str:
    return hmac.new(secret.encode("utf-8"), str(expiry).encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def mint_token(secret: str, ttl_seconds: int = 86400, now: float | None = None) -> str:
    """A link token that stops working on its own, so a shared link can expire."""
    expiry = int((time.time() if now is None else now) + ttl_seconds)
    return f"{expiry}.{_signature(secret, expiry)}"


def token_ok(secret: str, token: str, now: float | None = None) -> bool:
    expiry_raw, _, signature = token.partition(".")
    if not secret or not expiry_raw.isdigit() or not signature:
        return False
    expiry = int(expiry_raw)
    if expiry < int(time.time() if now is None else now):
        return False
    return hmac.compare_digest(signature, _signature(secret, expiry))


@dataclass
class Decision:
    allowed: bool
    status: int = 200
    code: str = ""
    message: str = ""


@dataclass
class SpendGuard:
    secret: str = ""
    ip_hourly: int = 20
    daily: int = 400
    window_seconds: int = 3600
    _now: object = field(default=time.time, repr=False)
    _hits: dict = field(default_factory=lambda: defaultdict(deque), repr=False)
    _day: int = field(default=-1, repr=False)
    _day_count: int = field(default=0, repr=False)

    # ------------------------------------------------------------------ access
    def authorised(self, supplied: str | None) -> Decision:
        """Is this caller allowed to make a live call at all?"""
        if not self.secret:
            return Decision(
                False,
                503,
                "locked",
                "Live mode is on but no access key is configured, so Guruvu will not spend credits. "
                "Set GURUVU_ACCESS_KEY, or open the keyless demo instead.",
            )
        value = (supplied or "").strip()
        if not value:
            return Decision(
                False,
                401,
                "access_key_required",
                "This live demo needs its access link. Open the link you were given, which carries the key.",
            )
        if hmac.compare_digest(value, self.secret) or token_ok(self.secret, value, self._now()):
            return Decision(True)
        return Decision(False, 401, "access_key_invalid", "That access key is not valid for this demo.")

    # -------------------------------------------------------------------- caps
    def _roll_day(self) -> None:
        day = int(self._now() // 86400)
        if day != self._day:
            self._day = day
            self._day_count = 0

    def _recent(self, ip: str) -> deque:
        hits = self._hits[ip]
        cutoff = self._now() - self.window_seconds
        while hits and hits[0] < cutoff:
            hits.popleft()
        return hits

    def take(self, ip: str) -> Decision:
        """Count one model call for this IP, or refuse it."""
        self._roll_day()
        if self.daily and self._day_count >= self.daily:
            return Decision(
                False,
                429,
                "daily_cap_reached",
                "Guruvu has used its daily share of live answers. The offline demo still works, and live answers come back tomorrow.",
            )
        hits = self._recent(ip)
        if self.ip_hourly and len(hits) >= self.ip_hourly:
            return Decision(
                False,
                429,
                "ip_cap_reached",
                "This browser has used its share of live answers for the hour. Try again a little later, or use the offline demo.",
            )
        hits.append(self._now())
        self._day_count += 1
        return Decision(True)

    # ---------------------------------------------------------------- reporting
    def snapshot(self) -> dict:
        self._roll_day()
        return {
            "secret_set": bool(self.secret),
            "ip_hourly_cap": self.ip_hourly,
            "daily_cap": self.daily,
            "used_today": self._day_count,
            "ips_this_hour": sum(1 for ip in list(self._hits) if self._recent(ip)),
        }
