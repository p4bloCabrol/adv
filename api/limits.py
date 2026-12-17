"""Per-person daily limit (D-25, D-18 layer 4).

A person is counted twice, by device ID and by IP, and either one reaching a limit blocks the
request. The IP is stored only as a salted hash. `0` in a setting means no limit.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import sqlite3
from dataclasses import dataclass

from ingestion import store

DEFAULT_DAILY_MESSAGES = 10
DEFAULT_DAILY_PLANS = 1
MIN_SALT_CHARS = 16
TOO_MANY_MESSAGES = "Llegaste al límite de mensajes de hoy. Volvé mañana."
PLANS_USED = "Ya usaste la búsqueda de planes de hoy. Volvé mañana."


class LimitsConfigError(RuntimeError):
    """A limit setting is invalid: the API refuses to start rather than run unprotected."""


@dataclass(frozen=True)
class Limits:
    messages: int  # per day; 0 = no limit
    plans: int  # answers with plans per day; 0 = no limit
    salt: str

    @classmethod
    def from_env(cls) -> Limits:
        """Read once at startup. Bad values stop the API there, not on the first chat."""
        try:
            messages = int(os.environ.get("ADV_DAILY_MESSAGES") or DEFAULT_DAILY_MESSAGES)
            plans = int(os.environ.get("ADV_DAILY_PLANS") or DEFAULT_DAILY_PLANS)
        except ValueError as error:
            raise LimitsConfigError(f"ADV_DAILY_MESSAGES and ADV_DAILY_PLANS: {error}") from error
        if messages < 0 or plans < 0:
            raise LimitsConfigError("daily limits can't be negative (0 means no limit)")
        salt = os.environ.get("ADV_IP_SALT", "")
        if (messages or plans) and len(salt) < MIN_SALT_CHARS:
            # Without a secret salt, an IP's hash can be reversed by hashing every IPv4.
            raise LimitsConfigError(
                f"set ADV_IP_SALT to a random string of {MIN_SALT_CHARS}+ characters"
            )
        return cls(messages=messages, plans=plans, salt=salt)

    def who(self, device_id: str, ip: str) -> tuple[str, str]:
        """The two keys counters are kept under. The IP never leaves this function in clear."""
        ip_hash = hmac.new(self.salt.encode(), ip.encode(), hashlib.sha256).hexdigest()
        return f"device:{device_id}", f"ip:{ip_hash}"

    def admit(self, connection: sqlite3.Connection, who: tuple[str, str], day: str) -> str | None:
        """Count this message, then say why it must be refused, or None if it may go ahead.

        Both keys are counted before checking either, so a refused message counts for the
        IP too (found in review). Each count is one atomic statement that returns the new
        value, so requests sent together can't all slip under the message limit.
        This only checks the plans answer: hold_plans takes it once the stream starts.
        """
        counts = [store.count_usage(connection, key, day, messages=1, plans=0) for key in who]
        for messages, plans in counts:
            if self.plans and plans >= self.plans:
                return PLANS_USED
            if self.messages and messages > self.messages:
                return TOO_MANY_MESSAGES
        return None

    def hold_plans(self, connection: sqlite3.Connection, who: tuple[str, str], day: str) -> bool:
        """Take today's answer with plans for the request starting now; False if it's gone.

        Called when the stream starts, not on admission, so a request that never starts
        streaming (a dependency failed, the client left first) can't keep the slot (found
        in review). Given back with release_plans unless the answer had plans.
        """
        held = []
        for key in who:
            _, plans = store.count_usage(connection, key, day, messages=0, plans=1)
            held.append(key)
            if self.plans and plans > self.plans:
                self._give_back(connection, held, day)
                return False
        return True

    def release_plans(self, connection: sqlite3.Connection, who: tuple[str, str], day: str) -> None:
        """The request ended without plans (a question, out of scope, an error): free its slot."""
        self._give_back(connection, list(who), day)

    @staticmethod
    def _give_back(connection: sqlite3.Connection, keys: list[str], day: str) -> None:
        for key in keys:
            store.count_usage(connection, key, day, messages=0, plans=-1)
