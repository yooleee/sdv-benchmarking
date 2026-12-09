"""Model settings and the request builder shared by every runner.

The single-parsnip evaluation that this file began as is retired (tag
pre-cleanup-2026-11-21). Its prompt and tools remain only as the default arguments
of action_payload and request_action. Every current caller passes its own.
"""

import base64
from http.client import HTTPException
import json
import errno
import socket
import ssl
import time

from dotenv import dotenv_values

from common import PROJECT, TrialError
from provider_connection import TimedHTTPSConnection
from parsnip import annotate_io_error

DEFAULT_ENV = PROJECT.parent / "minimal_agent" / ".env"
MODEL = "gpt-6-luna"
REASONING_EFFORT = "low"
MAX_OUTPUT_TOKENS = 512
# Values the provider accepts for a reasoning summary. None means the request does not
# ask for one, which is the request every recorded condition sent.
REASONING_SUMMARIES = ("auto", "concise", "detailed")
DIRECTIONS = ("up", "right", "down", "left")
GOAL = "Plant one parsnip on the bare tile immediately to your right and water it."
INSTRUCTIONS = (
    "You control a stationary farmer in Stardew Valley. " + GOAL +
    " Choose one game action per turn. Tile x increases right and y increases down. "
    "Inventory slots are zero-based. You receive the updated farm state after each turn."
)


def game_tool(name, description, parameter, schema):
    """Build a strict Responses function declaration from one named game argument.

    Returns the wire schema. All three controls have one required argument, so the
    provider can constrain generation to the same interface the runner validates.
    """
    return {"type": "function", "name": name, "description": description, "strict": True,
            "parameters": {"type": "object", "properties": {parameter: schema},
                           "required": [parameter], "additionalProperties": False}}


DIRECTION = {"type": "string", "enum": list(DIRECTIONS)}
TOOLS = [
    game_tool("choose_item", "Select an inventory slot.", "slot_index", {"type": "integer"}),
    game_tool("use", "Use the selected tool in this direction.", "direction", DIRECTION),
    game_tool("interact", "Perform the game's interaction with the selected item in this direction.",
              "direction", DIRECTION),
]


def read_key(path):
    """Read the OpenAI key from path without expanding or importing other environment values."""
    if not path.is_file():
        raise TrialError("The configured .env file is missing.")
    key = dotenv_values(path, interpolate=False).get("OPENAI_API_KEY")
    if not key or not key.strip():
        raise TrialError("OPENAI_API_KEY is empty or missing in the configured .env file.")
    return key.strip()


def model_input(input_state, map_png=None, gameplay_png=None):
    """Build the provider input from structured state and optional current-view PNGs.

    The dedicated map remains available to both arms. Separate image parts keep
    the open map and the local render distinguishable if both are requested.
    """
    text = json.dumps(input_state)
    if map_png is None and gameplay_png is None:
        return text
    content = [{"type": "input_text", "text": text}]
    for png in (map_png, gameplay_png):
        if png is not None:
            url = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
            content.append({"type": "input_image", "detail": "high", "image_url": url})
    return [{"role": "user", "content": content}]


def transient_setup_error(exc):
    """Identify transient OS failures during connection setup, before any POST."""
    return (isinstance(exc, (TimeoutError, ConnectionError, ssl.SSLEOFError))
            or exc.errno in (socket.EAI_AGAIN, errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENETDOWN))


def action_payload(input_state, *, instructions=INSTRUCTIONS, tools=TOOLS, map_png=None,
                   gameplay_png=None, reasoning_effort=REASONING_EFFORT, max_output_tokens=MAX_OUTPUT_TOKENS,
                   reasoning_summary=None):
    """Build the Responses body for a decision, shared by previews and actual requests.

    The state and optional images form the observation. Effort and token cap are explicit
    so paired experiments can verify their exact treatment before contacting a provider.
    reasoning_summary is None or one of REASONING_SUMMARIES. When given, the request asks
    the provider to return a summary of the model's reasoning with the reply. When None
    the field is left out, so the body is the one the recorded conditions sent.
    """
    reasoning = {"effort": reasoning_effort}
    if reasoning_summary is not None:
        reasoning["summary"] = reasoning_summary
    return {"model": MODEL, "instructions": instructions, "input": model_input(input_state, map_png, gameplay_png),
            "tools": tools, "tool_choice": "required", "parallel_tool_calls": False,
            "reasoning": reasoning, "max_output_tokens": max_output_tokens,
            "store": False}


def request_action(input_state, *, key, instructions=INSTRUCTIONS, tools=TOOLS, map_png=None,
                   gameplay_png=None, record_connection=None, trace_handshakes=False,
                   reasoning_effort=REASONING_EFFORT, max_output_tokens=MAX_OUTPUT_TOKENS):
    """Send one POST for this observation, allowing one fresh pre-send retry.

    The optional trace sink records both setup attempts when a transient failure
    occurs. With trace_handshakes, it also receives ordinary setup successes
    and handshake evidence for failures and retries. The serialized body is held
    throughout. HTTP and game actions are never replayed after a possible send.
    """
    payload = action_payload(input_state, instructions=instructions, tools=tools, map_png=map_png,
                             gameplay_png=gameplay_png, reasoning_effort=reasoning_effort,
                             max_output_tokens=max_output_tokens)
    timeout = 45
    body = json.dumps(payload).encode()
    started = time.monotonic()
    stage = "connect"
    conn = None
    try:
        for attempt in (1, 2):
            timings = {}
            handshake = {} if trace_handshakes else None
            conn = TimedHTTPSConnection("api.openai.com", timeout=timeout, timings=timings,
                                        handshake_trace=handshake, is_retry=attempt == 2)
            event = {"event": "connection_attempt", "turn": input_state.get("turn"),
                     "attempt": attempt, "connection_ms": timings}
            try:
                conn.connect()
            except OSError as exc:
                failed_stage = getattr(exc, "connection_stage", None)
                retry = (attempt == 1 and failed_stage in ("dns", "tcp", "tls")
                         and transient_setup_error(exc))
                if record_connection is not None and (trace_handshakes or retry or attempt == 2):
                    record_connection({**event, "outcome": "failed", "stage": failed_stage or "connect",
                                       "errno": exc.errno, **(handshake or {})})
                if not retry:
                    raise
                conn.close()
                conn = None
            else:
                if record_connection is not None and (trace_handshakes or attempt == 2):
                    details = handshake or {}
                    if attempt == 1:
                        details = {k: details[k] for k in ("peer", "client_hello_ack") if k in details}
                    record_connection({**event, "outcome": "connected", **details})
                break
        stage = "send"
        conn.request("POST", "/v1/responses", body,
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        stage = "response_headers"
        response = conn.getresponse()
        if response.status != 200:
            # Provider error bodies may echo request data. Keep only the HTTP status.
            raise TrialError(f"OpenAI returned HTTP {response.status}.")
        stage = "response_body"
        reply = json.loads(response.read())
        if timings:
            reply["connection_ms"] = timings
        return reply
    except (OSError, HTTPException) as exc:
        stage = getattr(exc, "connection_stage", stage)
        annotate_io_error(exc, "OpenAI", "responses.create", stage, started,
                          None if stage == "dns" else timeout, connection_ms=timings,
                          errno=getattr(exc, "errno", None))
        raise
    finally:
        if conn is not None:
            conn.close()
