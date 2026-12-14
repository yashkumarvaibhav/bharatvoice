"""Development only. Dedicated loopback listener, no files or request logs for audio."""

import hmac
import json
import os
import secrets
import signal
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np
import torch
import whisper


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        if not hmac.compare_digest(self.headers.get("Authorization", ""), token):
            self.send_error(403)
            return
        size = int(self.headers["Content-Length"])
        if size <= 0 or size > 32000 * 240 or size % 2:
            self.send_error(400)
            return
        audio = (
            np.frombuffer(self.rfile.read(size), dtype="<i2").astype("float32") / 32768
        )
        with torch.inference_mode():
            result = model.transcribe(
                audio, temperature=0.0, condition_on_previous_text=False, verbose=None
            )
        body = json.dumps([result["text"], result["language"]]).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def finish(*_args):
    raise SystemExit


if __name__ == "__main__":
    token = secrets.token_urlsafe()
    signal.signal(signal.SIGTERM, finish)
    start = time.time()
    torch.cuda.set_per_process_memory_fraction(0.45, 0)
    try:
        model = whisper.load_model(
            "large-v3", device="cuda", download_root="cache/whisper"
        )
        with HTTPServer(("127.0.0.1", 18763), Handler) as server:
            Path("token").write_text(token)
            Path("server.pid").write_text(str(os.getpid()))
            server.serve_forever()
    finally:
        Path("token").unlink(missing_ok=True)
        Path("server.pid").unlink(missing_ok=True)
        with Path("usage.jsonl").open("a") as f:
            print(
                json.dumps(
                    {
                        "start": start,
                        "end": time.time(),
                        "peak_bytes": torch.cuda.max_memory_allocated(),
                    }
                ),
                file=f,
            )
