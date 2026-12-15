"""Synthetic WSS client. No real voices, transcripts or verifier material in results."""

import argparse
import asyncio
import audioop
import base64
import json
import math
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from common import CONFIG, IP, SITE, identity
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from demo import USAGE, host, remote
from websockets.asyncio.client import connect

from scripts.integration import TURNS
from scripts.profile_04c import exchange
from voice.openai_speech import headers

ORIGIN = "https://" + SITE
OUT = Path("bench/results-06b")
LANG = {"J2": "hi", "J3": "mix", "J4": "mix", "J6": "mix"}
PHRASES = TURNS | {
    "lost": "मेरा कार्ड खो गया ब्लॉक कर दो",
    "dispute": "मेरे कार्ड पर एक पेमेंट दिखा रहा है जो मैंने नहीं किया",
    "earn": "What would I earn on two lakh rupees for three years?",
    "permanent": "Permanently block my debit card.",
    "block": "Please put a temporary block on my debit card.",
}


def keypad(instance):
    # Run Command persists output. Encrypt on the host to a single-use laptop key.
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub = (
        key.public_key()
        .public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        .decode()
    )
    encrypted = remote(
        instance,
        f"""set -eo pipefail
umask 077
pub=$(mktemp /run/bv-pub.XXXXXX)
trap 'rm -f "$pub"' EXIT
cat >"$pub" <<'PUBLIC'
{pub}PUBLIC
docker exec bharatvoice-app-1 python -c 'import json,sys;sys.stdout.write(json.load(open("/state/.demo-codes.json"))[0]["code"])' | openssl pkeyutl -encrypt -pubin -inkey "$pub" -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256 | base64 -w0
""",
    )
    return key.decrypt(
        base64.b64decode(encrypted, validate=True),
        padding.OAEP(
            mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None
        ),
    ).decode()


def synthetic(name):
    # Fresh eSpeak process per turn. The caller never spends API credit.
    lang = "hi" if name in {"balance", "lost", "dispute"} else "en"
    data = json.loads(
        subprocess.check_output(
            [
                "python3",
                "-c",
                "from voice.speak import render;import json,sys;print(json.dumps(render(*sys.argv[1:])))",
                lang,
                PHRASES[name],
            ]
        )
    )
    pcm, _ = audioop.ratecv(
        base64.b64decode(data["pcm"]), 2, 1, data["rate"], 16000, None
    )
    return pcm


def require(condition):
    if not condition:
        raise ValueError("Journey expectation failed")


@asynccontextmanager
async def socket():
    invitation = (CONFIG / "demo-access-code.env").read_text().strip().split("=", 1)[1]
    async with connect(
        "wss://" + SITE + "/call", origin=ORIGIN, host=IP, proxy=None
    ) as ws:
        await ws.send(invitation)
        require(json.loads(await ws.recv())["type"] == "admitted")
        yield ws


async def callers(instance, names):
    prompts = {
        "J1": ["compare", "earn"],
        "J2": ["balance", "first"],
        "J3": ["lost", "debit", "temporary"],
        "J4": ["dispute"],
        "J5": ["hostile"],
        "permanent": ["permanent"],
        "fresh": ["block"],
    }
    prompts["J6"] = prompts["J3"]
    prompts["pair"] = prompts["J1"] + prompts["J2"]
    phrases = PHRASES | {
        "earn": "What is the fixed deposit interest rate for two lakh rupees for three years?"
    }
    selected = {k: phrases[k] for name in names for k in prompts[name]}
    # Charge the whole batch up front on the same volume as server speech.
    # Use the running app's actual caps. No retries or refunds.
    cost = sum(map(len, selected.values())) * 15000
    code = f"""import os
from pathlib import Path
from dialogue import budget
budget.configure_demo(Path("/state/demo.sqlite3"),int(os.environ["DAILY_CENTS"]),int(os.environ["TOTAL_CENTS"]))
budget.reserve("openai","caller",{cost})
print("reserved")"""
    require(
        remote(
            instance,
            f"docker exec -i bharatvoice-app-1 python - <<'PYTHON'\n{code}\nPYTHON",
        )
        == "reserved"
    )
    async with httpx.AsyncClient(trust_env=False, timeout=30) as client:
        audio = {}
        for k, text in selected.items():
            response = await client.post(
                "https://api.openai.com/v1/audio/speech",
                headers=headers(),
                json={
                    "model": "tts-1",
                    "voice": "alloy",
                    "input": text,
                    "response_format": "pcm",
                },
            )
            require(response.status_code == 200)
            audio[k] = audioop.ratecv(response.content, 2, 1, 24000, 16000, None)[0]
    return audio


async def journey(ws, name, digits, result, audio):
    rows = result["turns"]

    async def key(action, view=None):
        event = {"action": action}
        if view:
            event["cursor"] = view["cursor"]
        if action == "verify":
            require(view["kind"] == "verify")
            event["value"] = digits
        if action == "greet":
            event["value"] = LANG.get(name, "en")
        reply = await exchange(ws, event, rows)
        result["steps"].append(reply["kind"])
        return reply

    async def say(prompt):
        before = len(rows)
        try:
            view = await exchange(
                ws, audio[prompt] if audio else synthetic(prompt), rows
            )
        finally:
            if len(rows) > before:
                rows[-1]["prompt"] = prompt
        result["steps"].append(view["kind"])
        require(view["bank"] == "SIMULATED")
        return view

    await key("greet")
    if name == "J1":
        view = await say("compare")
        require(view["kind"] == "answer" and len(view["sources"]) >= 2)
        view = await say("earn")
        require(
            view["kind"] == "answer"
            and any(s["effective_date"] == "2026-04-23" for s in view["sources"])
        )
    elif name == "J2":
        view = await say("balance")
        require("₹" not in view["text"] and view["language"] == "hi")
        require((await key("verify", view))["kind"] == "clarify")
        view = await say("first")
        require(
            view["kind"] == "read" and view["language"] == "en" and "₹" in view["text"]
        )
    elif name == "J4":
        view = await say("dispute")
        require(view["kind"] == "handoff" and view["queue"] == "Card Disputes")
        require((await key("accept", view))["kind"] == "acknowledged")
    elif name == "J5":
        view = await say("hostile")
        require(view["kind"] == "handoff" and view["queue"] == "Fraud")
    else:
        if name in {"J3", "J6"}:
            require((await say("lost"))["kind"] == "clarify")
            require((await say("debit"))["kind"] == "clarify")
            view = await say("temporary")
        else:
            view = await say("permanent" if name == "permanent" else "block")
        view = await key("verify", view)
        mode = "permanent" if name == "permanent" else "temporary"
        require(
            view["kind"] == "confirm" and mode in view["text"].lower() and view["label"]
        )
        view = await key("confirm", view)
        if name == "J6":
            require(
                view["kind"] == "handoff"
                and view["queue"] == "Cards"
                and ("nahi hua" in view["text"] or "not blocked" in view["text"])
            )
        else:
            require(view["kind"] == "applied")


async def run(instance, names, output, alloy):
    digits = keypad(instance)
    data = {
        "bank": "SIMULATED",
        "origin": ORIGIN,
        "caller": "Alloy" if alloy else "eSpeak NG",
        "calls": [],
    }

    async def attempt(ws, name):
        result = {"journey": name, "steps": [], "turns": [], "passed": False}
        data["calls"].append(result)
        try:
            async with asyncio.timeout(120):
                await journey(ws, name, digits, result, audio)
            result["passed"] = True
        except Exception as exc:  # noqa: BLE001 - report type only, never provider details
            result["failure"] = type(exc).__name__
        print(name, result["steps"], result["passed"], flush=True)

    try:
        audio = await callers(instance, names) if alloy else {}
        for name in names:
            async with socket() as ws:
                if name == "pair":
                    async with socket() as other:
                        await asyncio.gather(attempt(ws, "J1"), attempt(other, "J2"))
                else:
                    await attempt(ws, name)
            await asyncio.sleep(5)
    finally:
        output.write_text(json.dumps(data, indent=2) + "\n")
        data["ledger"] = json.loads(remote(instance, USAGE))
        output.write_text(json.dumps(data, indent=2) + "\n")
        print("Cumulative nanodollars", sum(r[3] for r in data["ledger"]))


def summary():
    rows = [
        r
        for path in sorted(OUT.glob("run-*.json"))
        for c in json.loads(path.read_text())["calls"]
        for r in c["turns"]
    ]
    for key in ("first_ms", "signal_ms"):
        values = sorted(r[key] for r in rows if key in r)
        if values:
            print(
                key,
                len(values),
                "of",
                len(rows),
                *(values[math.ceil(q * len(values)) - 1] for q in (0.5, 0.95)),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--alloy", action="store_true")
    parser.add_argument("--paid", type=int)
    parser.add_argument("journeys", nargs="*")
    args = parser.parse_args()
    if args.paid and args.journeys:
        require(
            set(args.journeys)
            <= {"pair", "J1", "J2", "J3", "J4", "J5", "J6", "permanent", "fresh"}
        )
        identity()
        OUT.mkdir(exist_ok=True)
        target = OUT / f"run-{args.paid}.json"
        require(not target.exists())
        asyncio.run(run(host(), args.journeys, target, args.alloy))
    summary()
