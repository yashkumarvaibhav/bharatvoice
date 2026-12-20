"""Two synthetic calls, one SIMULATED write. No secrets or raw audio in reports."""

import argparse

from websockets.asyncio.client import connect

from dialogue import budget
from scripts.callers import identify
from scripts.change_smoke import TURNS as ORIGINAL
from scripts.eval_v2.replay import state
from scripts.profile_04c import OUT, exchange, run
from voice.openai_speech import MiniSpeech
from voice.providers import Transcript

TURNS = ("Please put a temporary block on my debit card.", ORIGINAL[1])
PROBES = [
    ("product", "How is a fixed deposit different from a savings account?"),
    ("balance", "What is my savings account balance?"),
    ("multiple", "Tell me both my account balances separately."),
    ("emi", "When is my next EMI due?"),
    (
        "history",
        "Show me transactions above five thousand rupees in the last seven days.",
    ),
    ("loan", "How much is outstanding on my loan?"),
    ("lost", "I lost my card. Please block it."),
    ("debit", "Debit card."),
]


class Fake:
    def __init__(self):
        self.text = iter([*TURNS, *(t for _, t in PROBES)])

    async def speak(self, *args):
        yield b"\x00\x10" * 1600

    async def listen(self, chunks):
        async for _ in chunks:
            pass
        yield Transcript(next(self.text), "en", True)

    def propose(self, *args):
        raise TimeoutError


async def replay(port, ctx):
    db, demo, report, rows = (ctx[key] for key in ("db", "demo", "report", "rows"))
    db.execute(
        "UPDATE card_controls SET block_state='UNBLOCKED',ecom=true,atm=true,pos=true"
    )
    report["before"] = state(db, demo["customer_id"])
    paid = report["provider"] == "openai"
    caller = MiniSpeech(capped=True, caller=True)

    def connection():
        return connect(f"ws://127.0.0.1:{port}/call", origin=f"http://127.0.0.1:{port}")

    async def key(action, view=None):
        event = {"action": action}
        if view:
            event["cursor"] = view["cursor"]
        if action == "verify":
            event["value"] = demo["code"].get_secret_value()
        if action == "greet":
            event["value"] = "en"
        return await exchange(ws, event, rows)

    async def say(name, text):
        pcm = (
            b"".join([x async for x in caller.speak(text, "en")])
            if paid
            else b"\x00\x10" * 16000
        )
        view = await exchange(ws, pcm, rows)
        rows[-1]["probe"] = name
        print(name, rows[-1], flush=True)
        return view

    def pending():
        return db.execute("SELECT request_id,action FROM pending_action").fetchone()

    try:
        if not ctx.get("repeat"):
            try:
                async with connection() as ws:
                    await identify(ws, db, demo)
                    await key("greet")
                    view = await say("block", TURNS[0])
                    assert view["kind"] == "verify"
                    view = await key("verify", view)
                    old = pending()
                    assert (
                        view["kind"] == "confirm"
                        and old
                        and old[1] == "temporary_block"
                    )
                    await key("cancel", view)
                    assert (
                        not pending()
                        and not db.execute("SELECT 1 FROM card_write").fetchone()
                    )
                    view = await say("replacement", TURNS[1])
                    new = pending()
                    assert (
                        view["kind"] == "confirm"
                        and new
                        and new[0] != old[0]
                        and new[1] == "disable_ecom"
                    )
                    report["fresh"] = True
                    result = await key("confirm", view)
                    assert result["kind"] == "applied"
            except AssertionError:
                # No guessed keypad event on recognition failure. Continue the
                # independent latency sample on a new, unverified socket.
                report["journey_failed"] = True
        if probes := ctx.get("probes", PROBES):
            async with connection() as ws:
                await identify(ws, db, demo)
                await key("greet")
                for name, text in probes:
                    view = await say(name, text)
                    if view["kind"] in {"verify", "confirm"}:
                        await key("cancel", view)
                    if name == "product":
                        assert view["kind"] == "answer" and view["sources"]
    finally:
        await caller.close()
        report["writes"] = [r[0] for r in db.execute("SELECT action FROM card_write")]
        report["after"] = state(db, demo["customer_id"])
    if ctx.get("repeat"):
        assert not report["writes"] and report["after"] == report["before"]
        return
    assert not report.get("journey_failed")
    assert report["writes"] == ["disable_ecom"]
    assert report["after"] == report["before"] | {"ecom": False}


async def repeat(port, ctx):
    await replay(port, ctx | {"repeat": True})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--repeat-probes", action="store_true")
    args = parser.parse_args()
    if args.paid:
        budget.reserve("openai", "socket", 0, limit=3 if args.repeat_probes else 2)
        attempt = next(r[2] for r in budget.totals() if r[1] == "socket")
        run(
            OUT / f"socket-{attempt}.json",
            repeat if args.repeat_probes else replay,
            paid=True,
        )
    else:
        fake = Fake()
        if args.repeat_probes:
            fake.text = iter(text for _, text in PROBES)
            run(OUT / "repeat-fake.json", repeat, fake=fake)
        else:
            run(OUT / "socket-fake.json", replay, fake=fake)
