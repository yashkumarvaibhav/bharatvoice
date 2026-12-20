"""Install the verified Linux Piper runtime and two 22,050 Hz mono voices."""

import hashlib
import os
import platform
import shutil
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from urllib.request import urlopen

RELEASE = "2023.11.14-2"
REVISION = "c6f97394e50f7b497d4c739188a49a0f1b532767"
ARCHIVES = {
    "aarch64": "fea0fd2d87c54dbc7078d0f878289f404bd4d6eea6e7444a77835d1537ab88eb",
    "x86_64": "a50cb45f355b7af1f6d758c1b360717877ba0a398cc8cbe6d2a7a3a26e225992",
}
MODELS = {
    "en": "en_US-ljspeech-medium",
    "hi": "hi_IN-priyamvada-medium",
}
FILES = {
    "en_US-ljspeech-medium.onnx": "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
    "en_US-ljspeech-medium.onnx.json": "141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
    "hi_IN-priyamvada-medium.onnx": "aa63bcf2cd493b55a450f280e23cf77f03afc9af7015e6e5acd43b652f166c88",
    "hi_IN-priyamvada-medium.onnx.json": "5efc0ccf7529f3528996d46e0fac1f969f681d44a8e55bfa6236ff8841b5d52d",
}


def directory():
    return Path(
        os.environ.get("PIPER_DIR", Path.home() / ".local/share/bharatvoice/piper")
    )


def fetch(url, path, expected):
    for attempt in range(3):
        try:
            with urlopen(url, timeout=60) as response, path.open("wb") as out:
                shutil.copyfileobj(response, out)
            break
        except OSError:
            if attempt == 2:
                raise
            sleep(2**attempt)
    with path.open("rb") as data:
        if hashlib.file_digest(data, "sha256").hexdigest() != expected:
            raise ValueError(f"SHA256 mismatch for {path.name}")


def install(target):
    arch = platform.machine()
    name = f"piper_linux_{arch}.tar.gz"
    release = f"https://github.com/rhasspy/piper/releases/download/{RELEASE}"
    voices = f"https://huggingface.co/rhasspy/piper-voices/resolve/{REVISION}"
    with TemporaryDirectory() as tmp, ThreadPoolExecutor(3) as pool:
        root = Path(tmp)
        archive = root / name
        requests = [pool.submit(fetch, f"{release}/{name}", archive, ARCHIVES[arch])]
        for filename, digest in FILES.items():
            locale, speaker, quality = filename.split(".")[0].split("-")
            url = f"{voices}/{locale[:2]}/{locale}/{speaker}/{quality}/{filename}"
            requests.append(pool.submit(fetch, url, root / filename, digest))
        for request in requests:
            request.result()
        with tarfile.open(archive) as bundle:
            bundle.extractall(root, filter="data")
        for filename in FILES:
            (root / filename).rename(root / "piper" / filename)
        # copytree cannot recreate identical library links on reinstall.
        for link in (root / "piper").glob("*.so*"):
            existing = target / link.name
            if (
                link.is_symlink()
                and existing.is_symlink()
                and link.readlink() == existing.readlink()
            ):
                link.unlink()
        shutil.copytree(root / "piper", target, symlinks=True, dirs_exist_ok=True)


if __name__ == "__main__":
    install(directory())
