"""DNS, TCP and TLS diagnostics for the pilot's direct HTTPS connection."""

from contextlib import contextmanager
import errno
from http.client import HTTPSConnection
import socket
import struct
import sys
import time

from tls_ack import ClientHelloACK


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


def tcp_counters(sock):
    """Read cumulative byte counters from this connected socket before HTTP.

    Return a JSON-safe status when the OS lacks Darwin's TCP_CONNECTION_INFO
    or the failed connection no longer exposes it. Zero is a measured value.
    """
    if sys.platform != "darwin" or not hasattr(socket, "TCP_CONNECTION_INFO"):
        return {"status": "unsupported"}
    # Darwin netinet/tcp.h: txbytes, txretransmitbytes and rxbytes are
    # native uint64 fields at offsets 64, 72 and 88 in tcp_connection_info.
    try:
        info = sock.getsockopt(socket.IPPROTO_TCP, socket.TCP_CONNECTION_INFO, 112)
    except OSError as exc:
        return {"status": "unavailable", "errno": exc.errno}
    if len(info) < 96:
        return {"status": "unavailable", "returned_bytes": len(info)}
    sent, retransmitted, received = struct.unpack_from("=QQ8xQ", info, 64)
    return {"status": "available", "sent_bytes": sent, "retransmitted_bytes": retransmitted,
            "received_bytes": received}


@contextmanager
def observe_tls(sock, context, trace):
    """Measure ClientHello ACKs and TLS message labels for one verified handshake.

    The caller supplies the pre-TLS socket, its SSL context and an evidence dict.
    Both transports share the same observer so pooled and archived traces are comparable.
    """
    started = time.monotonic()
    milestones = []
    ack = ClientHelloACK(sock)

    def on_message(sock, direction, version, content_type, message_type, data):
        # OpenSSL also provides decrypted bodies (including certificates).
        # Only handshake and alert labels belong in the trace.
        ack.message(direction, content_type, message_type, data)
        if content_type in (21, 22):
            milestones.append({"direction": direction, "message": getattr(message_type, "name", str(message_type)),
                               "elapsed_ms": round((time.monotonic() - started) * 1000, 3)})

    # CPython exposes this hook on its SSLContext. Preserve any caller's hook.
    can_observe = hasattr(context, "_msg_callback") and context._msg_callback is None
    trace["tls_messages"] = milestones if can_observe else None
    if can_observe:
        context._msg_callback = on_message
    try:
        yield
    finally:
        trace["client_hello_ack"] = ack.finish()
        if can_observe:
            context._msg_callback = None


class TimedHTTPSConnection(HTTPSConnection):
    """Direct provider HTTPS, with the standard certificate context and address fallback."""

    def __init__(self, host, *, timeout, timings, port=None, context=None, handshake_trace=None,
                 is_retry=False):
        super().__init__(host, port, timeout=timeout, context=context)
        self.timings = timings
        self.handshake_trace = handshake_trace
        self.is_retry = is_retry

    def _trace_tls(self):
        """Perform the verified handshake and fill the attempt's metadata dictionary.

        Separating socket wrapping from do_handshake keeps the descriptor alive
        for counters after a timeout. Only failed or retry attempts need counters.
        Milestone times are monotonic milliseconds since the start of TLS setup.
        """
        trace = self.handshake_trace
        trace["timeout_s"] = self.sock.gettimeout()
        with observe_tls(self.sock, self._context, trace):
            try:
                self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host, do_handshake_on_connect=False)
                self.sock.do_handshake()
            except OSError:
                trace["tcp_counters"] = tcp_counters(self.sock)
                raise
            if self.is_retry:
                trace["tcp_counters"] = tcp_counters(self.sock)

    def connect(self):
        """Open one verified TLS connection and record attempted stages in order.

        DNS uses the OS resolver. TCP tries addresses in resolver order with
        the configured socket timeout per candidate, as socket.create_connection
        does. No application data is sent until this method returns.
        """
        sys.audit("http.client.connect", self, self.host, self.port)
        with measure_stage("dns", self.timings):
            addresses = socket.getaddrinfo(self.host, self.port, 0, socket.SOCK_STREAM)
            if self.handshake_trace is not None:
                self.handshake_trace["resolved"] = [
                    {"family": socket.AddressFamily(family).name, "address": addr[0]}
                    for family, _, _, _, addr in addresses]
            if not addresses:
                raise OSError("Resolver returned no addresses.")
        with measure_stage("tcp", self.timings):
            last_error = None
            for family, kind, proto, _, address in addresses:
                try:
                    self.sock = socket.socket(family, kind, proto)
                    self.sock.settimeout(self.timeout)
                    self.sock.connect(address)
                    if self.handshake_trace is not None:
                        self.handshake_trace["peer"] = {"family": socket.AddressFamily(family).name,
                                                        "address": address[0]}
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
            if self.handshake_trace is None:
                self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)
            else:
                self._trace_tls()
