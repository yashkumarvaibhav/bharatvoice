"""Per-generation monotonic milestones. Never record transcript, audio or identity."""

from contextvars import ContextVar
from time import monotonic

current = ContextVar("turn_timer", default=None)


def mark(stage):
    timer = current.get()
    if timer is not None:
        timer.setdefault(stage, monotonic())


def relative(timer):
    return {
        key: round((value - timer["speech_end"]) * 1000, 2)
        for key, value in timer.items()
    }
