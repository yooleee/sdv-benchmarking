"""One synchronous OpenAI SDK client per free-play episode, with measured TLS setup."""
from contextlib import ExitStack
import socket
import ssl
import time

import httpx2
from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError, OpenAI

from baseline import action_payload, transient_setup_error
from parsnip import TrialError, annotate_io_error
from provider_connection import observe_tls, tcp_counters


class RequestTrace:
    """Translate HTTP transport events for one SDK attempt into the pilot trace."""

    def __init__(self, turn, attempt, record):
        self.turn = turn
        self.attempt = attempt
        self.record = record
        self.timings = {}
        self.details = {}
        self.stage = "connect"
        self.observers = ExitStack()
        self.sock = None
        self.os_error = None

    def emit(self, event, **fields):
        """Flush a turn-indexed transport event without request bodies or headers."""
        self.record({"event": event, "turn": self.turn, "attempt": self.attempt, **fields})

    def __call__(self, name, info):
        """Observe the transport's actual setup and HTTP phases for this sequential request."""
        if name == "connection.connect_tcp.started":
            self.stage = "dns_tcp"
            self.started = time.monotonic()
        elif name == "connection.connect_tcp.complete":
            self.timings["dns_tcp"] = self.elapsed()
            self.sock = info["return_value"].get_extra_info("socket")
            self.details["peer"] = {"family": socket.AddressFamily(self.sock.family).name,
                                    "address": self.sock.getpeername()[0]}
        elif name == "connection.start_tls.started":
            self.stage = "tls"
            self.started = time.monotonic()
            self.details["timeout_s"] = info["timeout"]
            # The SDK can close its descriptor on handshake failure. Retain a
            # duplicate only through setup so the final TCP counters remain readable.
            try:
                self.counter_socket = self.observers.enter_context(self.sock.dup())
            except OSError:
                self.counter_socket = self.sock
            self.observers.enter_context(observe_tls(self.counter_socket, info["ssl_context"], self.details))
        elif name in ("connection.start_tls.failed", "connection.connect_tcp.failed", "connection.start_tls.complete"):
            self.timings[self.stage] = self.elapsed()
            failed = name.endswith(".failed")
            fields = {}
            if failed:
                error = info["exception"]
                while error is not None and not isinstance(error, OSError):
                    error = error.__cause__ or error.__context__
                self.os_error = error
                fields = {"stage": self.stage, "errno": getattr(error, "errno", None)}
            if self.stage == "tls" and (failed or self.attempt > 1):
                self.details["tcp_counters"] = tcp_counters(self.counter_socket)
            self.observers.close()
            if not failed and self.attempt == 1:
                self.details.pop("tls_messages", None)
            self.emit("connection_attempt", outcome="failed" if failed else "connected",
                      connection_ms=self.timings.copy(), **self.details, **fields)
        elif name == "http11.send_request_headers.started":
            self.stage = "send"
            if "tls" not in self.timings:
                self.emit("connection_reused")
        elif name == "http11.receive_response_headers.started":
            self.stage = "response_headers"
        elif name == "http11.receive_response_body.started":
            self.stage = "response_body"

    def elapsed(self):
        return round((time.monotonic() - self.started) * 1000, 3)


class PilotProvider:
    """Own the SDK's keep-alive pool for the lifetime of one sequential pilot."""

    def __init__(self, key, record, *, base_url="https://api.openai.com/v1", context=None, budget=None):
        self.record = record
        self.budget = budget
        self.trace = None
        http = httpx2.Client(verify=context or ssl.create_default_context(), trust_env=False,
                             timeout=45, event_hooks={"request": [self._attach_trace]})
        # SDK-level retries can replay a POST after a lost reply. Only verified
        # pre-send errors are eligible for the pilot's single explicit retry.
        self.client = OpenAI(api_key=key, base_url=base_url, http_client=http, timeout=45, max_retries=0)

    def _attach_trace(self, request):
        request.extensions["trace"] = self.trace

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.client.close()

    def request_action(self, state, **options):
        """Send one action request through an optional pre-send comparison budget.

        Args:
            state: The model-visible decision state.
            options: Arguments accepted by the shared action payload builder.
        Returns:
            The Responses object as a JSON-compatible dict, with connection timing.
        Why:
            Reserving before transport prevents a call from crossing the spending
            ceiling. Existing callers without a budget retain their behavior.
        """
        payload = action_payload(state, **options)
        if self.budget is None:
            return self._send(state, payload)
        # Pin Standard processing rather than inheriting an account's automatic tier.
        payload["service_tier"] = "default"
        self.budget.reserve(payload)
        try:
            self.record({"event": "budget_reserved", "turn": state.get("turn"), **self.budget.snapshot()})
            reply = self._send(state, payload)
            if reply.get("status") != "completed":
                raise TrialError("Provider response was not completed. Comparison stopped.")
            self.budget.reconcile(reply.get("usage"))
            return reply
        except BaseException:
            if self.budget.pending_usd is not None:
                try:
                    self.budget.reconcile(None)
                except TrialError:
                    pass  # Keep the original transport error or user interruption.
            raise
        finally:
            self.record({"event": "budget_accounted", "turn": state.get("turn"), **self.budget.snapshot()})

    def _send(self, state, payload):
        """Return a response for payload, reusing this episode's HTTP connection pool.

        Args:
            state: Decision state used to label connection events with a turn.
            payload: Already constructed and, if enabled, budgeted API body.
        Returns:
            A JSON-compatible response with connection timing details.
        Why:
            The existing pre-send retry remains inside one budget reservation.
            Errors after a POST may be billable and are never retried here.
        """
        started = time.monotonic()
        for attempt in (1, 2):
            trace = self.trace = RequestTrace(state.get("turn"), attempt, self.record)
            try:
                result = self.client.responses.create(**payload)
                return {**result.model_dump(mode="json", exclude_unset=True), "connection_ms": trace.timings}
            except APIConnectionError as exc:
                error = trace.os_error
                if error is None:
                    error = TimeoutError() if isinstance(exc, APITimeoutError) else ConnectionError()
                if attempt == 1 and trace.stage in ("dns_tcp", "tls") and transient_setup_error(error):
                    continue
                annotate_io_error(error, "OpenAI", "responses.create", trace.stage, started, 45,
                                  connection_ms=trace.timings, errno=error.errno)
                raise error from None
            except APIStatusError as exc:
                raise TrialError(f"OpenAI returned HTTP {exc.status_code}.") from None
            except APIError:
                raise TrialError("OpenAI response could not be processed.") from None
            finally:
                trace.observers.close()
                self.trace = None
