"""Exercise transport diagnostics without contacting a provider or sending credentials."""
import errno
import json
import socket
import unittest
from io import BytesIO
from unittest.mock import Mock, patch

from baseline import request_action


class ConnectionTests(unittest.TestCase):
    def test_each_handshake_failure_has_only_attempted_timings_and_errno(self):
        # Inject at the OS boundary, letting the real request code choose and trace its stage.
        for index, stage in enumerate(("dns", "tcp", "tls")):
            with self.subTest(stage=stage), patch("socket.getaddrinfo") as dns, \
                    patch("socket.socket") as tcp, patch("ssl.SSLContext.wrap_socket") as tls:
                dns.return_value = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]
                boundary = [dns, tcp.return_value.connect, tls][index]
                boundary.side_effect = TimeoutError(errno.ETIMEDOUT, "private-error")
                with self.assertRaises(TimeoutError) as caught:
                    request_action({}, key="private-key")
                info = caught.exception.transport_details
                self.assertEqual(info["stage"], stage)
                self.assertEqual(info["errno"], errno.ETIMEDOUT)
                self.assertEqual(list(info["connection_ms"]), ["dns", "tcp", "tls"][:index + 1])
                self.assertNotIn("private", json.dumps(info))
                tcp.return_value.sendall.assert_not_called()

    @patch("ssl.SSLContext.wrap_socket")
    @patch("socket.socket")
    @patch("socket.getaddrinfo")
    def test_second_address_succeeds_with_timings_and_verified_hostname(self, dns, tcp, tls):
        # The first candidate is unreachable. Only the surviving TLS socket sends HTTP.
        dns.return_value = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (host, 443))
                            for host in ("127.0.0.1", "127.0.0.2")]
        failed, good = Mock(), Mock()
        failed.connect.side_effect = OSError(errno.ENETUNREACH, "unreachable")
        tcp.side_effect = [failed, good]
        tls.return_value.makefile.return_value = BytesIO(
            b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}")
        response = request_action({}, key="dummy")
        self.assertEqual(set(response["connection_ms"]), {"dns", "tcp", "tls"})
        self.assertTrue(all(ms >= 0 for ms in response["connection_ms"].values()))
        failed.close.assert_called_once()
        tls.assert_called_once_with(good, server_hostname="api.openai.com")
        self.assertIn(b"POST /v1/responses", tls.return_value.sendall.call_args_list[0].args[0])

    def test_handshake_retries_once_and_sends_only_after_success(self):
        # Inject the intermittent TLS failure before HTTP. A second failure ends the decision.
        for recover in (True, False):
            with self.subTest(recover=recover), patch("baseline.TimedHTTPSConnection") as factory:
                first, second = Mock(), Mock()
                factory.side_effect = [first, second]
                timeout = TimeoutError(errno.ETIMEDOUT, "private")
                timeout.connection_stage = "tls"
                first.connect.side_effect = timeout
                response = second.getresponse.return_value
                response.status, response.read.return_value = 200, b"{}"
                events = []
                if recover:
                    request_action({"turn": 7}, key="private", record_connection=events.append)
                    second.request.assert_called_once()
                else:
                    second.connect.side_effect = timeout
                    with self.assertRaises(TimeoutError):
                        request_action({"turn": 7}, key="private", record_connection=events.append)
                    second.request.assert_not_called()
                self.assertEqual([(e["attempt"], e["outcome"]) for e in events],
                                 [(1, "failed"), (2, "connected" if recover else "failed")])
                first.request.assert_not_called()
                first.close.assert_called_once()
                second.close.assert_called_once()
                self.assertNotIn("private", json.dumps(events))
