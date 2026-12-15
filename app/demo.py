"""Admission for the single hosted SIMULATED phone worker."""

import asyncio
import hmac
import os
import re
from contextlib import asynccontextmanager
from datetime import datetime
from time import time
from urllib.parse import urlsplit

from dialogue.budget import Limit


class AccessDenied(Exception):
    pass


def positive(name, default):
    value = int(os.getenv(name, default))
    if value < 1:
        raise ValueError(name)
    return value


class Demo:
    def __init__(self):
        self.origins = set(os.environ["DEMO_ORIGINS"].split(","))
        if not all(
            re.fullmatch(r"https://[a-z0-9.-]+(:[0-9]+)?", o) for o in self.origins
        ):
            raise ValueError("DEMO_ORIGINS")
        self.hosts = [urlsplit(o).hostname for o in self.origins]
        self.code = os.environ["DEMO_ACCESS_CODE"].encode()
        if not 16 <= len(self.code) <= 256:
            raise ValueError("DEMO_ACCESS_CODE")
        expiry = datetime.fromisoformat(os.environ["DEMO_EXPIRES_AT"])
        if expiry.tzinfo is None:
            raise ValueError("DEMO_EXPIRES_AT requires timezone")
        self.expires = expiry.timestamp()
        self.seconds = positive("DEMO_SECONDS", 300)
        self.turns = positive("DEMO_TURNS", 24)
        self.slots = positive("DEMO_CONCURRENCY", 2)

    def allows(self, headers):
        origins = headers.getlist("origin")
        return (
            len(origins) == 1
            and origins[0] in self.origins
            and headers.getlist("host") == [urlsplit(origins[0]).netloc]
        )

    @asynccontextmanager
    async def admit(self, ws):
        # One attempt per socket. No cookies, credentials in URLs or resumable proofs.
        async with asyncio.timeout(10):
            code = await ws.receive_text()
        if not hmac.compare_digest(code.encode(), self.code):
            raise AccessDenied
        remaining = min(self.seconds, self.expires - time())
        if remaining <= 0 or not self.slots:
            raise Limit
        self.slots -= 1
        timer = asyncio.timeout(remaining)
        try:
            async with timer:
                yield
        except TimeoutError:
            if timer.expired():
                raise Limit from None
            raise
        finally:
            self.slots += 1
