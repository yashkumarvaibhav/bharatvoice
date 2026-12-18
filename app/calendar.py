"""One explicit business date for the SIMULATED bank and its callers."""

import os
from datetime import date


def as_of():
    return date.fromisoformat(os.getenv("BV_AS_OF", "2026-12-31"))
