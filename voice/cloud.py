"""Mumbai on-demand speech. Shared reservations survive disconnects and process crashes."""

import asyncio
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from xml.sax.saxutils import escape

REGION = "ap-south-1"
LEDGER = Path.home() / ".local/state/bharatvoice/02b.sqlite3"
CAPS = (600, 60, 5000)
# Include pre-change work even if this checkout is used with a fresh ledger.
HISTORICAL = (510, 16803)
LIVE_RESERVED = 30  # both approved smoke attempts already charged


def reserve(seconds=0, characters=0, *, path=LEDGER, live=False, start=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS usage(seconds INTEGER, characters INTEGER)"
        )
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS smoke(seconds INTEGER)")
        s, c = db.execute(
            "SELECT coalesce(sum(seconds),0), coalesce(sum(characters),0) FROM usage"
        ).fetchone()
        m = max(
            LIVE_RESERVED,
            db.execute("SELECT coalesce(sum(seconds),0) FROM smoke").fetchone()[0],
        )
        s = max(s, HISTORICAL[0]) + (0 if live else seconds)
        if live and start and m >= 30:
            raise RuntimeError("02b retry already used")
        m += seconds if live else 0
        c = max(c, HISTORICAL[1]) + characters
        if (
            min(seconds, characters) < 0
            or s > CAPS[0]
            or m > CAPS[1]
            or (characters and c > CAPS[2])
        ):
            raise RuntimeError("02b speech cap exhausted")
        db.execute("DELETE FROM usage")
        db.execute("INSERT INTO usage VALUES (?,?)", (s, c))
        if live and seconds:
            db.execute("DELETE FROM smoke")
            db.execute("INSERT INTO smoke VALUES (?)", (m,))
        return {
            "sample_seconds": s,
            "live_seconds": m,
            "characters": c,
            "estimated_usd": round((s + m) * 0.024 / 60 + c * 0.000016, 6),
        }


def session():
    if os.getenv("CI") or os.getenv("AWS_PROFILE") != "aureka":
        raise RuntimeError("Use AWS_PROFILE=aureka outside CI")
    import boto3
    from botocore.config import Config

    s = boto3.Session(profile_name="aureka", region_name=REGION)
    if s.get_credentials().method != "sso":
        raise RuntimeError("SSO required")
    identity = s.client(
        "sts", config=Config(retries={"total_max_attempts": 1})
    ).get_caller_identity()
    if ":assumed-role/AWSReservedSSO_TeamDeveloper_" not in identity["Arn"]:
        raise RuntimeError("TeamDeveloper required")
    return s


def ssml(text):
    def digits(m):
        return '<say-as interpret-as="digits">' + m[0].replace(",", "") + "</say-as>"

    return "<speak>" + re.sub(r"\d+(?:,\d+)*", digits, escape(text)) + "</speak>"


class Polly:
    def __init__(self, s):
        from botocore.config import Config

        self.client = s.client(
            "polly", config=Config(retries={"total_max_attempts": 1})
        )

    async def speak(self, text, language):
        body = ssml(text)
        reserve(characters=len(body))
        response = await asyncio.to_thread(
            self.client.synthesize_speech,
            Engine="neural",
            VoiceId="Kajal",
            LanguageCode="en-IN" if language == "en" else "hi-IN",
            TextType="ssml",
            Text=body,
            OutputFormat="pcm",
            SampleRate="16000",
        )
        with closing(response["AudioStream"]) as stream:
            while chunk := await asyncio.to_thread(stream.read, 3200):
                yield chunk


class StreamFailure(RuntimeError):
    """Transport failed. Never expose arbitrary service payloads to the socket."""


class Transcribe:
    def __init__(self, s, *, live=True):
        self.session = s
        self.live = live

    async def client(self):
        from aws_sdk_transcribe_streaming.aio.client import (
            AsyncTranscribeStreamingClient,
        )
        from aws_sdk_transcribe_streaming.aio.config import (
            AsyncTranscribeStreamingConfig,
        )
        from smithy_aws_core.aio.identity.static import AsyncStaticCredentialsResolver
        from smithy_aws_core.identity.components import AWSCredentialsIdentity
        from smithy_http.aio.crt import AWSCRTHTTPClient

        creds = self.session.get_credentials().get_frozen_credentials()
        identity = AWSCredentialsIdentity(
            access_key_id=creds.access_key,
            secret_access_key=creds.secret_key,
            session_token=creds.token,
        )
        config = await AsyncTranscribeStreamingConfig.resolve(
            region=REGION,
            transport=AWSCRTHTTPClient(),
            aws_credentials_identity_resolver=AsyncStaticCredentialsResolver(identity),
            max_attempts=1,
        )
        return AsyncTranscribeStreamingClient(config)

    async def listen(self, chunks):
        from aws_sdk_transcribe_streaming.models import (
            AudioEvent,
            AudioStreamAudioEvent,
            TranscriptResultStreamTranscriptEvent,
        )

        from voice.providers import Transcript, language

        client = await self.client()
        reserve(seconds=15, live=self.live, start=True)
        async with await client.start_stream_transcription(
            media_sample_rate_hertz=16000,
            media_encoding="pcm",
            identify_multiple_languages=True,
            language_options="en-IN,hi-IN",
        ) as stream:

            async def send():
                remaining = 15 * 32000
                async for chunk in chunks:
                    while len(chunk) > remaining:
                        reserve(seconds=1, live=self.live)
                        remaining += 32000
                    remaining -= len(chunk)
                    await stream.input_stream.send(
                        AudioStreamAudioEvent(AudioEvent(audio_chunk=chunk))
                    )
                await stream.input_stream.close()

            parts = []
            codes = set()
            async with asyncio.TaskGroup() as group:
                group.create_task(send())
                _, events = await stream.await_output()
                async for event in events:
                    if not isinstance(event, TranscriptResultStreamTranscriptEvent):
                        raise StreamFailure(type(event).__name__)
                    if event.value.transcript is None:
                        continue
                    for r in event.value.transcript.results or []:
                        if not r.alternatives or r.is_partial is None:
                            continue
                        text = r.alternatives[0].transcript or ""
                        code = (r.language_code or "").split("-")[0]
                        if code and not r.is_partial:
                            codes.add(code)
                        if not r.is_partial:
                            parts.append(text)
                        elif text:
                            yield Transcript(
                                " ".join([*parts, text]),
                                language(text, codes | ({code} if code else set())),
                                False,
                            )
            text = " ".join(parts)
            yield Transcript(text, language(text, codes), True)
