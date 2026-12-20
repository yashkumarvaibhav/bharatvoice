# 12c · Ledger recovery and call cleanup

## Progress

- `de38d8a` added [recovery](../../dialogue/ledger.py) for the [speech](../../voice/speech_usage.py) and [dialogue](../../dialogue/budget.py) ledgers. All 18 [recovery cases](../../tests/test_ledger_recovery.py) passed.
- `7cc48b1` fixed a reproducible writer socket race and tightened subprocess and generator cleanup. All six [lifetime regressions](../../tests/test_stream_lifetimes.py) failed on `3149158` and passed after the fixes.
- `13025b3` added the [concurrent stress test](../../tests/test_ledger_stress.py). Both ledgers passed independent integrity checks after 100 calls with local Piper and a separate 50 calls with a stand-in.

All calls, charges and bank interactions in this investigation were SIMULATED. Tests used temporary state, local processes, loopback networking and PostgreSQL 16 with pgvector. No paid requests, AWS actions, deployment or merge.

## How the header was overwritten

On `3149158`, the local loopback TLS fixture sent the writer's final answer and usage, then delayed the final SSE frame. [receive](../../dialogue/cache_writer.py) returned on finish plus usage while the reader was still inside TLS. The [hedge worker](../../dialogue/hedge.py) closed its trial client in `finally`. The coordinator also started a thread to close the response. Either could race the outstanding read. Ordinary end-of-call [Model.close](../../dialogue/llm.py) could close an active client too.

A Linux `strace -f -tt -yy` run showed this sequence on the original build. The table omits all payloads.

| Thread | Observed system call |
|---|---|
| 332705 | Poll for input on loopback TLS socket 12 |
| 332704 | Close socket 12 while the reader is waiting |
| 332652 | Open the temporary speech SQLite file read-write and get descriptor 12 |
| 332705 | Read five bytes from descriptor 12, now the ledger, then write 24 bytes to it |
| 332652 | Reopen the file and find only the first five header bytes intact |

The loopback test failed its independent header assertion without starting Piper or warming any clips. It passed on a copy of `3149158` with only the three dialogue module changes from `7cc48b1`, so recovery and extra lock descriptors cannot explain the pass. With the full fix, the reader finished and closed socket 12 while SQLite used descriptor 15. This demonstrates a mechanism for the reported damage. No live-host trace identifies the writer on the demo machine.

The local TLS fixture was already present as untracked `tests/test_ledger_tls.py`. A further run with `BV_STRESS_CALLS=20` passed 20 protected reads and interruptions, each followed by a delayed loopback response and independent checks of both databases. The committed regression uses an offline HTTPX stream with a blocked tail to check the ordering for both direct and hedged writers. A cancellation now sets the event and wakes the waiting consumer. The reader owns the response context and the model defers client closure until its last active reader leaves. A delayed network read may continue until data or a socket timeout arrives, without making the caller wait for that cleanup.

## Other call-path findings

I compared `ada157f..3149158` and reviewed the surrounding lifetime boundaries.

- [Piper](../../voice/private.py) writes one line to stdin and closes it. The original cleanup used asyncio's managed streams. I found no raw descriptor double-close. The child could exit before its pipe drained. A local child wrote 139,264 bytes and exited. After the first chunk, 134,854 bytes remained buffered and the paused stdout descriptor survived generator close. The fixed path kills only a running child, drains to EOF and waits. The [stock subprocess](../../voice/offline.py) uses the same cleanup on interruption. [eSpeak](../../voice/speak.py) collects samples in memory inside that child.
- Closing [playback](../../voice/playback.py) while paused at a yield could leave the provider generator open, including a producer blocked on its prefetch queue. Cancelling [recognition](../../app/live.py) during caption delivery had the same issue. Both now await generator cleanup. [Gnani](../../voice/gnani.py) already cancels and gathers ASR tasks before leaving its WebSocket context. The live task group retains cancelled playback tasks until exit.
- [Filler writes](../../voice/routing.py) close the named temporary file before replacing a hashed PCM path under `waiting/`. No shared SQLite handle or raw descriptor reuse was found there. Both ledger contexts open, use and close a connection on one thread. Shared OpenAI reservations still commit the attached demo charge and speech record together.

## Recovery and limits

The writable state paths are `/state/.local/state/bharatvoice/02d.sqlite3` and, in hosted mode, `/state/demo.sqlite3`. Stable sibling `.lock` files serialize cooperating threads and processes across checks, replacements and transactions. They also hold the last committed spend grouped by provider or UTC day. The application checks both files before a shared reservation. It detects unreadable files, empty or partial pages, SQLite corruption and failed `PRAGMA quick_check`. A missing file starts normally. Lock contention, disk exhaustion and unrelated SQL errors do not trigger replacement.

Recovery builds and commits the replacement in the same directory, preserves the old inode under a UTC `.damaged-<timestamp>` name, moves SQLite sidecars aside and atomically switches the database path. A denied first reservation cannot roll back the repair. The hosted warning names only the ledger type. No ledger content or raw exception is logged.

The replacement uses the higher valid aggregate per group from readable rows and the checkpoint. With neither available it retains half the configured daily demo cap for today, or half each provider cap for ledgers with provider limits. Recovery rows are reserved against future spending. New ticket numbers avoid reusing outstanding IDs. Old receipts cannot refund a new reservation. Individual receipts and exact scoped usage cannot be reconstructed, so scoped Gnani checks count all recovered Gnani spend. The checkpoint follows SQLite commit and can lag if the process dies between those writes. The half-cap estimate cannot prove actual prior spend. Recovery requires writable local storage with file locks, hard links and rename support.

## Checks

The [stress test](../../tests/test_ledger_stress.py) runs pairs of protected Hinglish reads, pauses the first PCM send and injects a loud microphone frame through `Stream.frame`. A worker reserves SIMULATED writer, ASR and TTS charges and holds both databases open across barge-in. It then settles the receipts. Stock fallback is forbidden. The test checks child exit, stdout EOF, absence of quarantines, both file headers, exact counts and sums and a separate SQLite `PRAGMA integrity_check` on each file.

| Local run | Outcome |
|---|---|
| `BV_LEDGER_CALLS=100 python -m pytest -q tests/test_ledger_stress.py` | Installed Piper and Hindi voice, 100 interruptions, 200 rows per file, both checks returned `ok` |
| `PIPER_DIR="$D/no-piper" BV_LEDGER_CALLS=50 python -m pytest -q tests/test_ledger_stress.py` | Temporary directory without Piper, Python child with piped stdin and continuous PCM, 50 interruptions, 100 rows per file, both checks returned `ok` |
| `CI=true python -m pytest -q -rs` with local `DATABASE_URL` | 2,087 passed including two in the untracked TLS fixture. One Python 3.12 `audioop` deprecation warning |
| `npm test` | 8 Chrome tests passed |
| `python -m scripts.integration` and `python -m scripts.live_check` | Both passed against local PostgreSQL |
| `ruff check .` and `ruff format --check .` on a clean Git archive | Both passed. The pre-existing untracked TLS fixture separately has five lint findings and was left unchanged. |

The initial full run caught two source fingerprint changes. I verified that [cache_writer.py](../../dialogue/cache_writer.py) was byte-identical outside `read_stream` and refreshed that single file digest in the [public manifest](../../tests/fixtures/public_094243f.json). The [legacy manifest](../../tests/fixtures/legacy_bb31a13.json) now pins `BEGIN IMMEDIATE` in the ledger helper, tracks indentation changes in the two otherwise identical table definitions and drops the obsolete hedge attribute name `response`. All rendered prompt and language checks stayed unchanged.
