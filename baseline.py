"""Evaluate GPT-6 Luna on a single parsnip using StarDojo's structured observations."""

import argparse
import base64
from datetime import datetime, timezone
from functools import partial
from http.client import HTTPSConnection, HTTPException
import json
from pathlib import Path
import sys
import time
from uuid import uuid4

from dotenv import dotenv_values

from parsnip import GameClient, PARSNIP_SEED_ID, TrialError, annotate_io_error, observe, starting_target, target_state

PROJECT = Path(__file__).resolve().parent
DEFAULT_ENV = PROJECT.parent / "minimal_agent" / ".env"
MODEL = "gpt-6-luna"
CALL_LIMIT = 12
REASONING_EFFORT = "low"
MAX_OUTPUT_TOKENS = 512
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


def model_input(input_state, map_png=None):
    """Format one observation for Responses, attaching full-detail pixels on a map turn.

    input_state is the usual structured observation; map_png contains the rendered
    game frame if requested. Return text or a multimodal user message so pixels
    are interpreted as an image rather than serialized into the prompt text.
    """
    text = json.dumps(input_state)
    if map_png is None:
        return text
    url = "data:image/png;base64," + base64.b64encode(map_png).decode("ascii")
    return [{"role": "user", "content": [{"type": "input_text", "text": text},
            {"type": "input_image", "detail": "high", "image_url": url}]}]


def request_action(input_state, *, key, instructions=INSTRUCTIONS, tools=TOOLS, map_png=None):
    """Request one decision and return the decoded Responses API reply.

    input_state contains the projected farm, call budget and action history. key is
    used only in the HTTPS Authorization header. A single POST without retries keeps
    a lost response from silently consuming an extra call.
    """
    payload = {"model": MODEL, "instructions": instructions, "input": model_input(input_state, map_png),
               "tools": tools, "tool_choice": "required", "parallel_tool_calls": False,
               "reasoning": {"effort": REASONING_EFFORT}, "max_output_tokens": MAX_OUTPUT_TOKENS,
               "store": False}
    timeout = 45
    body = json.dumps(payload).encode()
    conn = HTTPSConnection("api.openai.com", timeout=timeout)
    started = time.monotonic()
    stage = "connect"
    try:
        conn.connect()
        stage = "send"
        conn.request("POST", "/v1/responses", body,
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        stage = "response_headers"
        response = conn.getresponse()
        if response.status != 200:
            # Provider error bodies may echo request data. Keep only the HTTP status.
            raise TrialError(f"OpenAI returned HTTP {response.status}.")
        stage = "response_body"
        return json.loads(response.read())
    except (OSError, HTTPException) as exc:
        annotate_io_error(exc, "OpenAI", "responses.create", stage, started, timeout)
        raise
    finally:
        conn.close()


def farm_view(state, target):
    """Project a validated StarDojo observation onto the model's local field of view.

    state is the raw mod observation and target is fixed at preflight. Return only
    relevant player, inventory, nearby tile and target crop fields. Full save state,
    screenshots, and personal fields such as the farmer's name stay out of the request.
    """
    player = state["Player"]
    pos = player["Position"]
    tile, crop = target_state(state, target, allow_other_crop=True)
    if crop in ("dry parsnip", "watered parsnip"):
        if (tile["crop_at_tile"] or {}).get("seed_id") != PARSNIP_SEED_ID:
            raise TrialError("The target tile and crop records disagree on the parsnip.")
    x, y = pos["X"], pos["Y"]
    tiles = []
    for item in state["SurroundingsData"]:
        tx, ty = item["position"]
        if max(abs(tx - x), abs(ty - y)) <= 1:
            tiles.append({k: item[k] for k in ("position", "terrain_at_tile", "object_at_tile",
                          "building_info", "debris_at_tile", "furniture_at_tile", "npc_info",
                          "exit_info", "crop_at_tile", "tile_properties")})
    return {"position": [x, y], "facing": player.get("FacingDirection"),
            "day": state["GameState"].get("DayOfMonth"),
            "season": state["GameState"]["Season"], "weather": state["GameState"]["Weather"],
            "selected_slot": player["CurrentInventory"]["Index"],
            "inventory": [{"slot": i, "name": item["Name"], "quantity": item.get("Quantity")}
                          for i, item in enumerate(player["Inventory"])],
            "nearby_tiles": tiles, "target": {"position": list(target),
            "terrain": tile["terrain_at_tile"], "crop": crop}}


def parse_action(response, slots):
    """Return one validated (name, argument) pair or raise ValueError for a bad decision.

    response is a completed Responses reply and slots is the current inventory size.
    Verify the local allowlist independently of the provider's structured output.
    """
    calls = [item for item in response["output"] if item["type"] == "function_call"]
    if len(calls) != 1:
        raise ValueError("Expected exactly one game action.")
    call = calls[0]
    name = call.get("name")
    try:
        args = json.loads(call["arguments"])
    except (KeyError, ValueError, TypeError):
        raise ValueError("Invalid action arguments.") from None
    if isinstance(args, dict):
        if name == "choose_item" and set(args) == {"slot_index"}:
            slot = args["slot_index"]
            if type(slot) is int and 0 <= slot < slots:
                return name, slot
        if name in ("use", "interact") and set(args) == {"direction"}:
            if args["direction"] in DIRECTIONS:
                return name, args["direction"]
    raise ValueError("Unknown action, direction, or inventory slot.")


def run_episode(client, decide, record):
    """Return success or exhausted for one farm episode, raising on unverifiable state.

    client is the StarDojo connection, decide makes one model request, and record
    persists an event. Keep these boundaries injectable so budget and scoring can
    be exercised offline. Record each attempt before dispatch and never replay it.
    """
    state = observe(client)
    target = starting_target(state, ("Hoe", "Parsnip Seeds", "Watering Can"))
    view = farm_view(state, target)
    history = []
    for turn in range(1, CALL_LIMIT + 1):
        inputs = {"turn": turn, "call_limit": CALL_LIMIT, "farm": view, "history": list(history)}
        record({"event": "request", "turn": turn, "input": inputs})
        response = decide(inputs)
        record({"event": "response", "turn": turn, "model": response.get("model"),
                "usage": response.get("usage"), "status": response.get("status")})
        if response.get("status") != "completed":
            raise TrialError("The provider did not return a completed response.")
        try:
            name, arg = parse_action(response, len(view["inventory"]))
        except ValueError as exc:
            feedback = {"turn": turn, "rejected": str(exc)}
            record({"event": "rejected", **feedback})
            history.append(feedback)
            view = farm_view(observe(client), target)
            continue

        # The game clock continues during inference. Recheck the farm and origin before acting.
        current = farm_view(observe(client), target)
        if any(current[k] != view[k] for k in ("day", "inventory", "selected_slot", "target")):
            raise TrialError("The local farm state changed while the model was deciding.")
        feedback = {"turn": turn, "action": name, "argument": arg}
        record({"event": "dispatch", **feedback})
        if name == "choose_item":
            client.choose_item(arg)
        elif name == "use":
            client.use(DIRECTIONS.index(arg))
        else:
            client.interact(DIRECTIONS.index(arg))
        # Ordinary observe skips the mod's readiness check. A tile read waits for tool animations.
        if json.loads(client.get_tile_info(*target))["position"] != list(target):
            raise TrialError("The mod could not confirm the target tile after the action.")
        view = farm_view(observe(client), target)
        feedback.update(target=view["target"], selected_slot=view["selected_slot"])
        record({"event": "observed", "turn": turn, "farm": view})
        history.append(feedback)
        if view["target"]["crop"] == "watered parsnip":
            return "success"
    return "exhausted"


def main():
    """Run a bounded live episode, writing each event to a new JSONL trace for audit."""
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Stand left of bare diggable soil away from the shipping bin on a sunny spring day. "
        "Bring a hoe, parsnip seeds and a filled watering can. Keep the game focused."
    ))
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV, help="file with OPENAI_API_KEY")
    parser.add_argument("--port", type=int, default=10783, help="local StarDojo port")
    parser.add_argument("--check-key", action="store_true", help="verify key presence locally and exit")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    try:
        key = read_key(args.env_file)
        if args.check_key:
            print("OPENAI_API_KEY is present in the configured file.")
            return 0
        now = datetime.now(timezone.utc)
        trace = PROJECT / "runs" / f"{now:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}.jsonl"
        trace.parent.mkdir(exist_ok=True)
        with trace.open("x", encoding="utf-8") as stream:
            def record(event):
                print(json.dumps(event), file=stream, flush=True)

            print(f"Trace: {trace}", flush=True)
            record({"event": "start", "utc": now.isoformat(), "model": MODEL, "limit": CALL_LIMIT,
                    "instructions": INSTRUCTIONS, "tools": TOOLS, "reasoning_effort": REASONING_EFFORT,
                    "max_output_tokens": MAX_OUTPUT_TOKENS})
            try:
                outcome = run_episode(GameClient(args.port), partial(request_action, key=key), record)
            except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError,
                    TrialError, KeyboardInterrupt) as exc:
                reason = str(exc) if isinstance(exc, TrialError) else type(exc).__name__
                record({"event": "end", "outcome": "inconclusive", "reason": reason})
                print(f"Inconclusive: {reason}", file=sys.stderr)
                return 2
            record({"event": "end", "outcome": outcome})
            print(outcome)
            return 0 if outcome == "success" else 1
    except (OSError, TrialError) as exc:
        print(f"Setup failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
