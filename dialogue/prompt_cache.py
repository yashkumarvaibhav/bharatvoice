"""Shared SIMULATED publication boundary and process-wide OpenAI KB telemetry."""

import logging
from collections import deque
from functools import cache
from hashlib import sha256
from threading import Lock

from dialogue import answers

LOG = logging.getLogger(__name__)
WINDOW = 10
THRESHOLD = 0.6


@cache
def _key(digest, publication):
    return sha256((digest + publication).encode()).hexdigest()


def leading_messages(instruction):
    """Give the entire publication its own immutable message on every KB path."""
    # The probe imports both writers. Resolve its pinned publication at use.
    from dialogue.probe import prefix

    publication = prefix()
    result = [{"role": "system", "content": publication}]
    # A stage can restrict the following task but cannot replace the publication
    # or put its language, selected rows or schema into the routing key.
    extra = instruction.removeprefix(publication).strip()
    if extra:
        result.append({"role": "system", "content": extra})
    return result


def key(publication=None):
    from dialogue.probe import prefix

    return _key(answers.DIGEST, publication or prefix())


def openai_options(publication=None):
    return {"prompt_cache_key": key(publication), "prompt_cache_retention": "24h"}


class CacheWindow:
    """Ten completed usage receipts, independent of individual phone sessions."""

    def __init__(self):
        self.receipts = deque(maxlen=WINDOW)
        self.lock = Lock()

    def record(self, sample, prompt, cached):
        # Missing receipts are unknown. Never invent usage for a timeout.
        if (
            type(prompt) is not int
            or type(cached) is not int
            or not (0 <= cached <= prompt and prompt)
        ):
            return
        ratio = cached / prompt
        with self.lock:
            self.receipts.append((cached, prompt))
            full = len(self.receipts) == WINDOW
            rolling = sum(c for c, _ in self.receipts) / sum(
                n for _, n in self.receipts
            )
        sample["cache_ratio"] = ratio
        sample["cache_ratio_10"] = rolling if full else None
        low = full and rolling < THRESHOLD
        LOG.log(
            logging.WARNING if low else logging.INFO,
            "OpenAI KB cache_ratio=%.6f cache_ratio_10=%s%s",
            ratio,
            f"{rolling:.6f}" if full else "pending",
            " below 0.6" if low else "",
            extra={"cache_ratio": ratio, "cache_ratio_10": sample["cache_ratio_10"]},
        )


window = CacheWindow()
