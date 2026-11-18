"""Exercise ACK logging on the real provider request path using simulated TCP and SSL boundaries."""
from io import BytesIO
import errno
import json
import socket
import ssl
import unittest
from unittest.mock import Mock, patch

from baseline import request_action
from tls_ack import ClientHelloACK


class ACKTests(unittest.TestCase):
    def test_provider_traces_zero_partial_full_and_unmeasured_for_each_attempt(self):
        # Synthetic established TCP cursors cross the sequence-number wrap. The SSL callback
        # sees a 1535-byte ClientHello in one 1540-byte record. Neither simulated failure sends HTTP.
        base = (1 << 32) - 100
        for acknowledged in (0, 832, 1540, None):
            with self.subTest(acknowledged=acknowledged), patch("socket.getaddrinfo") as dns, \
                    patch("socket.socket") as tcp, patch("tls_ack._socket_reader") as make_reader, \
                    patch.object(ssl.SSLContext, "wrap_socket", autospec=True) as wrap:
                dns.return_value = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]
                tcp.return_value.gettimeout.return_value = 45.0
                def reader_for(sock):
                    # The first query is pre-TLS; subsequent reads see the same final TCP state.
                    initial = [(base, base, 4)]
                    def read():
                        if initial:
                            return initial.pop()
                        if acknowledged is not None:
                            return ((base + acknowledged) % 2**32, (base + 1540) % 2**32, 4)
                    return read
                make_reader.side_effect = reader_for
                def fake_tls(context, raw, **kw):
                    stream = Mock()
                    def handshake():
                        context._msg_callback(stream, "write", 0, 256, 22, bytes.fromhex("16030305ff"))
                        context._msg_callback(stream, "write", 0, 22, 1, b"x" * 1535)
                        if acknowledged != 1540:
                            raise TimeoutError(errno.ETIMEDOUT, "simulated")
                    stream.do_handshake.side_effect = handshake
                    stream.getsockopt.side_effect = OSError(errno.ENOTCONN, "simulated")
                    stream.makefile.return_value = BytesIO(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}")
                    return stream
                wrap.side_effect = fake_tls
                events = []
                settings = dict(key="dummy", record_connection=events.append, trace_handshakes=True)
                if acknowledged == 1540:
                    request_action({}, **settings)
                    self.assertEqual(len(events), 1)
                else:
                    with self.assertRaises(TimeoutError):
                        request_action({}, **settings)
                    self.assertEqual(len(events), 2)
                for attempt in events:
                    result = attempt["client_hello_ack"]
                    self.assertEqual(result["record_bytes"], 1540)
                    self.assertEqual(result["acknowledged_bytes"], acknowledged)
                    self.assertEqual(result["at_handshake_end"], acknowledged is not None)
                    self.assertNotIn("xxxx", json.dumps(attempt))

    def test_disappearing_socket_retains_last_observed_ack(self):
        # A kernel timeout can remove the entry before exception handling gets a final sample.
        readings = iter([(100, 100, 4), (112, 125, 4), None])
        with patch("tls_ack._socket_reader", return_value=lambda: next(readings, None)):
            tracker = ClientHelloACK(None)
            tracker.message("write", 0x100, 22, bytes.fromhex("1603030014"))
            tracker.message("write", 22, 1, bytes(20))
            tracker._measure()
            result = tracker.finish()
        self.assertEqual(result["record_bytes"], 25)
        self.assertEqual(result["acknowledged_bytes"], 12)
        self.assertFalse(result["at_handshake_end"])
        self.assertGreaterEqual(result["sample_age_ms"], 0)

    def test_poller_unavailable_still_reports_end_sample(self):
        # Inability to allocate a diagnostic thread must not interrupt the real TLS request.
        readings = iter([(100, 100, 4), (125, 125, 4)])
        with patch("tls_ack._socket_reader", return_value=lambda: next(readings)), \
                patch("threading.Thread.start", side_effect=RuntimeError("cannot start thread")):
            tracker = ClientHelloACK(None)
            tracker.message("write", 256, 22, bytes.fromhex("1603030014"))
            tracker.message("write", 22, 1, bytes(20))
            result = tracker.finish()
        self.assertEqual(result["acknowledged_bytes"], 25)
        self.assertTrue(result["at_handshake_end"])
