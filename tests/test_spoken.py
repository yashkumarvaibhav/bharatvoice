"""Localized SIMULATED replies and human handoff speech."""

import json

import pytest

from dialogue.answers import approved_passages
from dialogue.generation import propose
from dialogue.grounding import Rejected
from dialogue.llm import Model
from dialogue.spoken import subject, translation
from kb import compact
from tests.test_cache_stream import fake
from voice.early import current_claim


@pytest.mark.parametrize(
    "lang,q,say",
    [
        (
            "en",
            "Where is Video KYC available?",
            "Video KYC is available in eligible locations.",
        ),
        ("hi", "वीडियो केवाईसी कहाँ उपलब्ध है?", "वीडियो केवाईसी पात्र स्थानों पर उपलब्ध है।"),
        (
            "hinglish",
            "Video KYC kahan milta hai?",
            "Video KYC eligible locations par milta hai.",
        ),
    ],
)
def test_voice_and_evidence(monkeypatch, lang, q, say):
    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["casa-p192"]])
    )
    row = approved_passages()["casa-p192"]
    claim = {"passage_id": row["id"], "quote": row["text"], "say": say}
    part = {
        "type": "public",
        "question": q,
        "claims": [claim],
        "scope": "specific",
    }
    model = Model("openai")
    model.knowledge_mode = "compact"
    model.kb_dsn = "test"
    fake(monkeypatch, [json.dumps({"parts": [part]})])
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    try:
        reply = propose(model, q, lang)[0].reply
    finally:
        current_claim.reset(token)
    assert reply.text == say and heard == [say] and reply.citations == (row,)
    assert all(
        "enquiry" not in subject(label, lang)
        for label in ("mutual enquiry", "general enquiry")
    )
    assert (
        "RTGS" in subject("rtgs fee", lang) and subject("rtgs fee", lang) != "rtgs fee"
    )


@pytest.mark.parametrize(
    "bad",
    [
        "हर जगह उपलब्ध है।",
        "वीडियो केवाईसी उपलब्ध है।",
        "Available everywhere.",
        "पात्र स्थानों पर ₹500 में उपलब्ध है।",
    ],
)
def test_unsupported_translation(bad):
    with pytest.raises(Rejected):
        translation(approved_passages()["casa-p192"]["text"], bad, "hi")
