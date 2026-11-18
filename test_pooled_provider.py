"""Exercise the SDK's real HTTP/1.1 pool against a loopback-only TLS server."""
import json
import ssl
import shutil
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx2
from comparison_budget import ComparisonBudget
from parsnip import TrialError
from pooled_provider import PilotProvider


class BudgetTransportTests(unittest.TestCase):
    def test_budget_prevents_a_second_http_post(self):
        # Mock only HTTP transport. The real SDK and provider build and parse requests.
        sent, events = [], []
        def respond(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(200, json={"object": "response", "id": "resp_offline", "output": [],
                "status": "completed", "usage": {"input_tokens": 1000, "output_tokens": 200,
                "total_tokens": 1200, "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0}}})

        budget = ComparisonBudget(calls_per_arm=1)
        budget.begin_arm("legacy")
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=respond):
            with PilotProvider("offline-not-a-key", events.append, budget=budget) as provider:
                provider.request_action({"turn": 1}, instructions="play", tools=[], max_output_tokens=4096)
                with self.assertRaises(TrialError):
                    provider.request_action({"turn": 2}, instructions="play", tools=[], max_output_tokens=4096)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["service_tier"], "default")
        self.assertEqual(str(budget.spent_usd), "0.0002")
        self.assertEqual([e["event"] for e in events], ["budget_reserved", "budget_accounted"])

    def test_missing_usage_blocks_followup_without_repeating_post(self):
        # Even a successful HTTP response can have unusable accounting information.
        sent = []
        def respond(request):
            sent.append(request)
            return httpx2.Response(200, json={"object": "response", "id": "resp_offline",
                                            "output": [], "status": "completed"})

        budget = ComparisonBudget()
        budget.begin_arm("viewport")
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=respond):
            with PilotProvider("offline-not-a-key", lambda e: None, budget=budget) as provider:
                for turn in (1, 2):
                    with self.assertRaises(TrialError):
                        provider.request_action({"turn": turn}, instructions="play", tools=[], max_output_tokens=4096)
        self.assertEqual(len(sent), 1)
        self.assertTrue(budget.blocked)
        self.assertEqual(str(budget.spent_usd), "0.528072")

    def test_lost_response_retains_reservation_without_retry(self):
        # A read failure happens after the POST and can conceal a billable completion.
        sent = []
        def fail(request):
            sent.append(request)
            raise httpx2.ReadError("offline lost response", request=request)

        budget = ComparisonBudget()
        budget.begin_arm("radius3")
        with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=fail):
            with PilotProvider("offline-not-a-key", lambda e: None, budget=budget) as provider:
                with self.assertRaises(OSError):
                    provider.request_action({"turn": 1}, instructions="play", tools=[], max_output_tokens=4096)
        self.assertEqual(len(sent), 1)
        self.assertTrue(budget.blocked)

    def test_failed_or_incomplete_reply_blocks_the_entire_comparison(self):
        # HTTP success alone is insufficient. Do not advance to another arm after
        # a failed completion, even if it includes apparently valid usage counts.
        for status in ("failed", "incomplete"):
            with self.subTest(status=status):
                budget = ComparisonBudget()
                budget.begin_arm("legacy")
                def respond(request):
                    return httpx2.Response(200, json={"object": "response", "id": "resp_offline",
                        "output": [], "status": status, "usage": {"input_tokens": 1000,
                        "output_tokens": 200, "total_tokens": 1200}})
                with patch.object(httpx2.HTTPTransport, "handle_request", side_effect=respond):
                    with PilotProvider("offline-not-a-key", lambda e: None, budget=budget) as provider:
                        with self.assertRaises(TrialError):
                            provider.request_action({"turn": 1}, instructions="play", tools=[], max_output_tokens=4096)
                with self.assertRaises(TrialError):
                    budget.begin_arm("radius3")
                self.assertEqual(str(budget.spent_usd), "0.528072")


@unittest.skipUnless(shutil.which("openssl"), "requires openssl to generate a loopback certificate")
class PoolTests(unittest.TestCase):
    def test_keep_alive_and_server_requested_reconnect(self):
        with tempfile.TemporaryDirectory() as tmp:
            cert, key = (Path(tmp) / name for name in ("cert.pem", "key.pem"))
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-days", "1", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost",
                            "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
            requests, ports, events = [], [], []

            class Handler(BaseHTTPRequestHandler):
                protocol_version = "HTTP/1.1"
                def log_message(self, *args):
                    pass

                def do_POST(self):
                    requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                    ports.append(self.client_address[1])
                    body = b'{"object":"response","id":"resp_test","output":[],"status":"completed"}'
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    if len(requests) == 2:
                        self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)

            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert, key)
            server.socket = context.wrap_socket(server.socket, server_side=True)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            with PilotProvider("offline", events.append, base_url=f"https://localhost:{server.server_port}/v1",
                               context=ssl.create_default_context(cafile=str(cert))) as provider:
                for turn in (1, 2, 3):
                    reply = provider.request_action({"turn": turn}, instructions="play", tools=[])
                    self.assertEqual(reply["status"], "completed")
            self.assertEqual(ports[0], ports[1])
            self.assertNotEqual(ports[1], ports[2])
            self.assertEqual([r["model"] for r in requests], ["gpt-6-luna"] * 3)
            self.assertEqual([e["turn"] for e in events if e["event"] == "connection_attempt"], [1, 3])
            self.assertEqual([e["turn"] for e in events if e["event"] == "connection_reused"], [2])
