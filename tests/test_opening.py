import asyncio
import json
from unittest.mock import Mock

import httpx
import pytest

from dialogue.answers import approved_passages
from dialogue.claims import choices
from dialogue.generation import stream_response
from scripts.benchmark.semantic import proposal
from voice.early import Opening
from voice.playback import sentences


@pytest.mark.parametrize("valid", [False, True])
def test_stream_check_before_prefetch(valid):
    p = approved_passages()["rates-5-0-29"]
    q = "Credit card late payment charges?"
    fields = next(choices(p, q, "en"))
    part = proposal([p["id"]], fields)
    if not valid:
        part["qualifiers"] = "total due; min ₹1300 max ₹10"
    prefix = '{"claims":[' + json.dumps(part)
    opening = Mock()

    def events():
        for data in (prefix[:-1], prefix[-1:], '],"missing":[]}'):
            yield (
                "data: "
                + json.dumps({"choices": [{"delta": {"content": data}}]})
                + "\n\n"
            ).encode()
            if data == prefix[:-1]:
                opening.submit.assert_not_called()
            if data == prefix[-1:]:
                assert opening.submit.called == valid
        yield b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":10}}\n\ndata: [DONE]\n'

    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=events()))
    ) as client:
        response = stream_response(
            client,
            "https://example.invalid/",
            {},
            {"rows": [[p["id"], []]], "question": q, "language": "en"},
            opening,
        )
    assert response["choices"][0]["finish_reason"] == "stop"
    if valid:
        opening.submit.assert_called_once_with(part["text"], "en")


def test_cancellable_prefetch_and_no_mismatched_audio():
    class Engine:
        def verified_audio(self, *args):
            return None

        async def speak(self, text, lang):
            if text == "slow":
                await asyncio.sleep(5)
            yield text.encode()

    async def run():
        tts = Engine()
        first = Opening(tts)
        first.start("slow", "en")
        await asyncio.sleep(0)
        await first.close()
        first.start("stale", "en")
        assert not first.task
        for expected in ("First.", "Different."):
            pre = Opening(tts)
            pre.start("First.", "en")
            await asyncio.sleep(0)
            assert pre.task.done()
            chunks = [
                p
                async for p in sentences(
                    tts, expected + " Last.", "en", public=True, opening=pre
                )
            ]
            assert chunks == [expected.encode(), b"Last."]
            assert pre.closed

    asyncio.run(run())
