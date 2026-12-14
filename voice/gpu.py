"""Development only, over an explicit loopback SSH forward."""

import http.client
import json
import os

from voice.providers import Transcript, Whisper, language


class Tunnel(Whisper):
    def __init__(self):
        self.token = os.environ["AUREKA_TUNNEL_TOKEN"]

    def decode(self, pcm, final):
        conn = http.client.HTTPConnection("127.0.0.1", 18763, timeout=120)
        try:
            conn.request("POST", "/", body=pcm, headers={"Authorization": self.token})
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError("GPU unavailable")
            text, code = json.loads(response.read())
            return Transcript(text.strip(), language(text, {code}), final)
        finally:
            conn.close()
