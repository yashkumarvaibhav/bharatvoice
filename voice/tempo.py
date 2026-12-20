"""Pitch-preserving tempo for streaming 16 kHz mono PCM16, one stream per reply."""

import ctypes as c
from contextlib import contextmanager
from functools import cache


@cache
def library():
    # Available alongside system eSpeak NG on Debian. Other local setups
    # may have only the remote voice, in which case keep provider speed.
    try:
        lib = c.CDLL("libsonic.so.0")
    except OSError:
        return None
    stream = c.c_void_p
    lib.sonicCreateStream.argtypes = [c.c_int, c.c_int]
    lib.sonicCreateStream.restype = stream
    lib.sonicSetSpeed.argtypes = [stream, c.c_float]
    lib.sonicSetSpeed.restype = None
    lib.sonicWriteShortToStream.argtypes = [stream, c.c_void_p, c.c_int]
    lib.sonicReadShortFromStream.argtypes = [stream, c.c_void_p, c.c_int]
    lib.sonicFlushStream.argtypes = [stream]
    lib.sonicSamplesAvailable.argtypes = [stream]
    lib.sonicDestroyStream.argtypes = [stream]
    lib.sonicDestroyStream.restype = None
    return lib


@contextmanager
def tempo(speed):
    lib = library() if speed else None
    if lib is None:
        yield None
        return
    handle = lib.sonicCreateStream(16000, 1)
    if not handle:
        raise RuntimeError("Cannot create tempo stream")

    def convert(pcm=None):
        if pcm is None:
            ok = lib.sonicFlushStream(handle)
        else:
            if len(pcm) % 2:
                raise ValueError("Incomplete PCM16 sample")
            ok = lib.sonicWriteShortToStream(handle, pcm, len(pcm) // 2)
        if not ok:
            raise RuntimeError("Tempo conversion failed")
        size = lib.sonicSamplesAvailable(handle)
        if not size:
            return b""
        out = c.create_string_buffer(2 * size)
        if lib.sonicReadShortFromStream(handle, out, size) != size:
            raise RuntimeError("Incomplete tempo stream")
        return out.raw

    try:
        lib.sonicSetSpeed(handle, speed)
        yield convert
    finally:
        lib.sonicDestroyStream(handle)
