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
from pooled_provider import PilotProvider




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
