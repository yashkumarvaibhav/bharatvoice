"""Race isolated SIMULATED public plans. Only the main thread can publish or commit."""

import os
from copy import copy, deepcopy
from queue import Empty, Queue
from threading import Event, Lock, Thread
from time import monotonic

from dialogue import accessibility
from voice.early import current_claim
from voice.timing import mark


def delay(model):
    if (
        getattr(model, "stage", None) != "live"
        or getattr(model, "comparison_writer", None)
        or not os.getenv("META_MODEL_API_KEY")
        or hasattr(model, "race")
    ):
        return 0
    try:
        return float(os.getenv("BV_HEDGE_SECONDS", "3.5"))
    except ValueError:
        return 0


class Race:
    def __init__(self, deadline, evidence):
        self.deadline = deadline
        self.evidence = evidence
        self.lock = Lock()
        self.backup = None

    def claim(self, reason):
        # A fast serial failure and the slow-primary timer share one Ember slot.
        with self.lock:
            if self.backup or monotonic() >= self.deadline:
                return False
            self.backup = reason
            return True


def run(model, history, data, diag, seconds, evaluate):
    race = Race(data["deadline"], (data["compact"], diag["evidence_ids"]))
    done = Queue()
    trials = []
    publication = current_claim.get()
    simple = accessibility.simple_answers.get()
    start_index = len(model.samples)

    def launch(backup):
        trial = copy(model)
        trial.race = race
        trial.backup = backup
        trial.cancel = Event()
        trial.samples = []
        trial.inflight = None
        trial.init_client()
        state = deepcopy(history)
        trials.append(trial)

        def attempt():
            claims = []
            # Worker threads have no inherited speech callback.
            token = current_claim.set(lambda *args: claims.append(args))
            try:
                with accessibility.writing(simple):
                    result = evaluate(trial, state)
                done.put((trial, state, result, claims))
            except Exception:  # noqa: BLE001 - provider payloads are never propagated
                done.put((trial, state, None, []))
            finally:
                current_claim.reset(token)
                trial.close_client()

        Thread(target=attempt, daemon=True).start()

    launch(False)
    # Even a short per-turn deadline must leave time for a second attempt.
    now = monotonic()
    point = min(now + seconds, now + max(0, race.deadline - now) * 0.65)
    winner = fallback = None
    finished = 0
    try:
        while finished < len(trials):
            limit = race.deadline if race.backup else min(point, race.deadline)
            try:
                item = done.get(timeout=max(0, limit - monotonic()))
            except Empty:
                if monotonic() >= race.deadline:
                    break
                if race.claim("hedge"):
                    launch(True)
                continue
            if monotonic() >= race.deadline:
                break
            finished += 1
            trial, state, result, claims = item
            if result:
                check = trial.samples[-1]
                # A rejected candidate may supply the existing safe question,
                # never a price, a transfer or a private operation.
                if all(
                    part.reply and part.reply.kind == "clarify" for part in result
                ) and (not fallback or not check["blocked"]):
                    fallback = item
                if (
                    check["status"] == "checked"
                    and not check["rejections"]
                    and not check["blocked"]
                    and check.get("answered_by")
                    and monotonic() <= race.deadline
                ):
                    winner = item
                    break
            if race.claim("grounding"):
                launch(True)
    finally:
        # Signal cancellation without closing another thread's live response.
        for trial in trials:
            trial.cancel.set()
            if wake := getattr(trial, "wake", None):
                wake.put(TimeoutError())
        for trial in sorted(trials, key=lambda t: bool(winner and winner[0] is t)):
            samples = list(trial.samples)
            active = trial.inflight
            if active and not any(s is active for s in samples):
                samples.append(active | {"status": "cancelled"})
            model.samples.extend(s for s in samples if s["stage"] != "grounding")
    diag["hedged"] = race.backup == "hedge"
    if diag["hedged"]:
        attempts = [
            s for s in model.samples[start_index:] if s.get("provider") == "meta"
        ]
        diag["hedge_meta_nanodollars"] = sum(
            s.get("nanodollars") or 0 for s in attempts
        )
        diag["hedge_meta_unreceipted_bound"] = sum(
            s.get("unreceipted_bound", 0) for s in attempts
        )
    if not (winner or fallback):
        raise TimeoutError
    trial, state, result, claims = winner or fallback
    check = trial.samples[-1]
    diag.update(check)
    data["answered_by"] = check.get("answered_by") if winner else None
    data["fallback_reason"] = check.get("fallback_reason")
    if winner and history is not None:
        history[:] = state
        if hasattr(history, "__dict__"):
            history.__dict__.update(state.__dict__)
    if winner and publication and claims:
        mark("first_claim")
        publication(*claims[0])
    return result
