"""DNS, TCP and TLS diagnostics for the pilot's direct HTTPS connection."""

from contextlib import contextmanager
import errno
from http.client import HTTPSConnection
import socket
import sys
import time


@contextmanager
def measure_stage(name, timings):
    """Record elapsed milliseconds in timings even if this stage raises an OS error.

    Attaching the stage name to the original exception preserves its errno and
    lets the runner distinguish a failed handshake from a lost HTTP response.
    """
    start = time.monotonic()
    try:
        yield
    except OSError as exc:
        exc.connection_stage = name
        raise
    finally:
        timings[name] = round((time.monotonic() - start) * 1000, 3)


class TimedHTTPSConnection(HTTPSConnection):
    """Direct provider HTTPS, with the standard certificate context and address fallback."""

    def __init__(self, host, *, timeout, timings, port=None, context=None):
        super().__init__(host, port, timeout=timeout, context=context)
        self.timings = timings

    def connect(self):
        """Open one verified TLS connection and record attempted stages in order.

        DNS uses the OS resolver. TCP tries addresses in resolver order with
        the configured socket timeout per candidate, as socket.create_connection
        does. No application data is sent until this method returns.
        """
        sys.audit("http.client.connect", self, self.host, self.port)
        with measure_stage("dns", self.timings):
            addresses = socket.getaddrinfo(self.host, self.port, 0, socket.SOCK_STREAM)
            if not addresses:
                raise OSError("Resolver returned no addresses.")
        with measure_stage("tcp", self.timings):
            last_error = None
            for family, kind, proto, _, address in addresses:
                try:
                    self.sock = socket.socket(family, kind, proto)
                    self.sock.settimeout(self.timeout)
                    self.sock.connect(address)
                    break
                except OSError as exc:
                    last_error = exc
                    if self.sock is not None:
                        self.sock.close()
                        self.sock = None
            else:
                raise last_error
            try:
                self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError as exc:
                if exc.errno != errno.ENOPROTOOPT:
                    raise
        with measure_stage("tls", self.timings):
            self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)
