"""Open the map on Spring 2, save the image from Luna's request format, close it and walk."""

import argparse
import base64
import json
import time
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from baseline import PROJECT, model_input
from parsnip import TrialError
from pilot import empty_notebook, PilotClient, dispatch, observe, validate


def scripted_action(client, state, name, **args):
    """Dispatch a prescribed decision through the pilot's validator and game controls."""
    proposal = {"output": [{"type": "function_call", "name": name,
                            "arguments": json.dumps({**args, "current_plan": None, "finding_update": None})}]}
    action, arguments, _ = validate(proposal, state)
    return dispatch(client, action, arguments, state, time.sleep)


def check_map(client, step, output):
    """Verify a Spring 2 map round trip and return the observed move and image details.

    step is an offset to a clear adjacent tile. output receives the PNG decoded
    from the same image field used for the provider. All verification is local.
    """
    start = observe(client)
    if (start["year"], start["season"], start["day"], start["menu"]["type"]) != (1, "spring", 2, "No Menu"):
        raise TrialError("Load Spring 2 and close menus before running this check.")
    mapped, _ = scripted_action(client, start, "open_map")
    try:
        try:
            client.pause_game()
            world = observe(client)
            if world["menu"]["type"] != "Map":
                raise TrialError("The map was no longer open on the observation turn.")
            inputs = {"turn": 2, "call_limit": 3, "world": world, "notebook": empty_notebook(),
                      "recent_actions": [{"turn": 1, "action": "open_map", "args": {},
                                          "effects": {"menu": mapped["menu"]}}]}
            message = model_input(inputs, client.map_png())
            part = next(p for p in message[0]["content"] if p["type"] == "input_image")
            prefix, encoded = part["image_url"].split(",", 1)
            if prefix != "data:image/png;base64":
                raise TrialError("Expected an embedded PNG in the model input.")
            image = base64.b64decode(encoded, validate=True)
        finally:
            client.resume_game()
    finally:
        closed, _ = scripted_action(client, mapped, "close_menu")
    if closed["menu"]["type"] != "No Menu" or closed["position"] != start["position"]:
        raise TrialError("Closing the map did not return to the starting tile.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(image)
    dx, dy = step
    after, details = scripted_action(client, closed, "move", dx=dx, dy=dy)
    x, y = closed["position"]
    if (after["location"] != start["location"] or after["position"] != [x + dx, y + dy]
            or after["menu"]["type"] != "No Menu"):
        raise TrialError(f"Post-map movement unverified: {details}, observed {after['position']}.")
    return {"day": after["day"], "location": after["location"], "before": [x, y],
            "after": after["position"], "menu": after["menu"]["type"], **details,
            "image": str(output), "bytes": len(image), "sha256": sha256(image).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=10783)
    parser.add_argument("--step", choices=["left", "right", "up", "down"], default="left")
    parser.add_argument("--output", type=Path, default=PROJECT / "runs" /
                        f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-spring2-map.png")
    opts = parser.parse_args()
    offsets = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
    print(json.dumps(check_map(PilotClient(opts.port), offsets[opts.step], opts.output)))
