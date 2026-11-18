"""Measure cumulative TCP acknowledgment of the initial TLS ClientHello on macOS."""

import ctypes
from functools import lru_cache
from pathlib import Path
import socket
import sys
import threading
import time


@lru_cache(maxsize=1)
def _cursor_function():
    """Load the optional SDK-built observer once; absence must never stop gameplay."""
    if sys.platform == "darwin":
        try:
            fn = ctypes.CDLL(str(Path(sys.prefix) / "lib" / "sdv_tcp_ack.dylib")).tcp_progress
        except (OSError, AttributeError):
            return None
        fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p,
                       ctypes.c_int, ctypes.POINTER(ctypes.c_uint32)]
        return fn


def _socket_reader(sock):
    """Bind the kernel query to this TCP connection before SSL takes over the descriptor."""
    fn = _cursor_function()
    if fn is None or sock.family not in (socket.AF_INET, socket.AF_INET6):
        return None
    try:
        local, remote = sock.getsockname(), sock.getpeername()
    except OSError:
        return None
    fields = sock.family, local[0].encode(), local[1], remote[0].encode(), remote[1]

    def read():
        values = (ctypes.c_uint32 * 3)()
        if fn(*fields, values) == 1:
            return tuple(values)

    return read


class ClientHelloACK:
    """Sample before, during and after TLS so a disappearing socket retains its last evidence."""

    def __init__(self, sock):
        self.read = _socket_reader(sock)
        self.base = self.read() if self.read else None
        self.record_sizes = []
        self.message_size = None
        self.received = False
        self.sample = None
        self.thread = None
        self.stop = threading.Event()
        if self.base and self.base[0] == self.base[1] and self.base[2] == 4:  # ESTABLISHED, before TLS
            self.thread = threading.Thread(target=self._monitor, daemon=True)
            try:
                self.thread.start()
            except RuntimeError:
                # A constrained process may still complete TLS and take a synchronous end sample.
                self.thread = None

    def message(self, direction, content_type, message_type, data):
        """Count initial outbound handshake record bytes, including the five-byte record headers."""
        if direction == "read":
            self.received = True
        elif direction == "write" and not self.received:
            if content_type == 256 and len(data) == 5 and data[0] == 22:
                self.record_sizes.append(5 + int.from_bytes(data[-2:], "big"))
            elif content_type == 22 and message_type == 1:  # ClientHello
                self.message_size = len(data)

    def _measure(self):
        """Keep the most recent valid cumulative ACK and sent offsets relative to the pre-TLS baseline."""
        value = self.read()
        if value is None or value[2] != 4:
            return False
        ack, sent = ((value[i] - self.base[i]) % (1 << 32) for i in (0, 1))
        if ack > sent or sent >= 1 << 31:
            return False
        self.sample = (ack, sent, time.monotonic())
        return True

    def _monitor(self):
        """Poll only while TLS is outstanding; healthy short connections usually need just the end sample."""
        while not self.stop.wait(0.1):
            self._measure()

    def finish(self):
        """Return record length and acknowledged bytes, with age if only a pre-timeout sample survived."""
        at_end = False
        if self.thread is not None:
            self.stop.set()
            self.thread.join()
        if self.base and self.base[0] == self.base[1] and self.base[2] == 4:
            at_end = self._measure()
        size = sum(self.record_sizes)
        # Exclude ambiguous TLS flights; no header bytes or decrypted contents enter the trace.
        if self.message_size is None or size != self.message_size + 5 * len(self.record_sizes):
            size = None
        result = {"record_bytes": size, "acknowledged_bytes": None, "at_handshake_end": at_end}
        if size is not None and self.sample is not None:
            ack, sent, measured = self.sample
            result.update(acknowledged_bytes=min(ack, size), tcp_sent_bytes=sent,
                          sample_age_ms=round((time.monotonic() - measured) * 1000, 3))
        return result
