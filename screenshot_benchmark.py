"""Compare StarDojo routine screenshots on/off/off/on on the same Spring 2 save.

Run against the benchmark mod. Reloads the named save for each leg and restores
the initial screenshot mode. No model requests or overnight saves are made.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import time

from baseline import PROJECT
from map_check import check_map, scripted_action
from parsnip import TrialError
from pilot import PilotClient, observe, paused_turn, settle


class MeasuredClient(PilotClient):
    """Time ordinary localhost observations through receipt and ASCII decode."""

    samples = None

    def observe(self):
        start = time.perf_counter()
        raw = super().observe()
        if self.samples is not None:
            # The socket returns ASCII and strips its five-byte <EOF> terminator.
            self.samples.append({"ms": (time.perf_counter() - start) * 1000, "bytes": len(raw) + 5})
        return raw


def move_turn(client, dx):
    """Return the observed state after moving one tile horizontally by dx.

    The live client follows the pilot's pause and dispatch sequence. A fixed
    decision delay gives both screenshot modes the same pause schedule.
    """
    with paused_turn(client, 0, lambda _: None):
        before = observe(client)
        time.sleep(0.5)
    ready = observe(client)
    if ready["position"] != before["position"]:
        raise TrialError("Farmer moved during the fixed decision pause.")
    after, details = scripted_action(client, ready, "move", dx=dx, dy=0)
    x, y = before["position"]
    if (after["location"] != "FarmHouse" or after["position"] != [x + dx, y]
            or after["menu"]["type"] != "No Menu" or details["path_reply"].lower() != "true"):
        raise TrialError(f"Route diverged from {before['position']}: {after['position']}, {details}")
    return after


def load_start(client, save):
    """Load the named save through the live client and return its settled state.

    Checking the morning, room and tile keeps loading frames out of the trial.
    """
    client.load_game_record(save)
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        try:
            world = observe(client)
        except json.JSONDecodeError:
            time.sleep(.2)
            continue
        if (world["year"], world["season"], world["day"], world["location"], world["position"]) == (
                1, "spring", 2, "FarmHouse", [9, 9]) and 600 <= world["time"] <= 610:
            client.exit_menu()
            return settle(client)
        time.sleep(.2)
    raise TrialError("Spring 2 farmhouse starting tile was not confirmed.")


def distribution(values):
    """Return count, median and nearest-rank p95 for a nonempty list of samples."""
    if not values:
        raise TrialError("Missing timing samples.")
    return {"n": len(values), "median": statistics.median(values),
            "p95": sorted(values)[math.ceil(.95 * len(values)) - 1]}


def trial(client, save, enabled, stem):
    """Return timing and map results for the named save and expected screenshot mode.

    The client records four ordinary reads per step. Raw samples and the map
    PNG share the path stem. Map checks follow the timed route so the deliberate
    image request cannot inflate the cost of ordinary movement.
    """
    start = load_start(client, save)
    raw = json.loads(client.observe())
    screenshot_chars = len(raw.get("ScreenShot") or "")
    if ("ScreenShot" in raw) != enabled or (screenshot_chars > 0) != enabled:
        raise TrialError("Routine screenshot payload disagrees with the requested mode.")
    viewport = raw["MetaData"]["ViewportSize"]
    del raw
    # Leave the bed; the measured loop walks between two floor tiles on the rug.
    move_turn(client, -1)
    move_turn(client, -1)
    move_turn(client, 1)
    if client._post_message("start_frame_probe") != "True":
        raise TrialError("Frame probe did not start.")
    samples, route = [], []
    client.samples = samples
    started = time.perf_counter()
    try:
        for dx in [-1, 1] * 10:
            after = move_turn(client, dx)
            route.append(after["position"])
    finally:
        duration = time.perf_counter() - started
        client.samples = None
        frames = json.loads(client._post_message("stop_frame_probe"))
    if len(samples) != 80:
        raise TrialError(f"Expected 80 measured ordinary reads; got {len(samples)}.")
    map_result = check_map(client, (-1, 0), stem.with_suffix(".png"))
    # Keep the raw timings for tail-latency inspection and independent reanalysis.
    result = {"mode": "on" if enabled else "off", "start": start, "route": route,
              "viewport": viewport, "screenshot_base64_chars": screenshot_chars,
              "duration_s": duration, "reads": samples, "frames": frames, "map": map_result}
    stem.with_suffix(".json").write_text(json.dumps(result), encoding="utf-8")
    return {"mode": result["mode"], "duration_s": duration,
            "reply_bytes": distribution([s["bytes"] for s in samples]),
            "read_ms": distribution([s["ms"] for s in samples]),
            "unpaused_ms": distribution(frames["unpausedMs"]), "pathing_ms": distribution(frames["pathingMs"]),
            "unfocused_frames": frames["unfocused"], "viewport": viewport,
            "start_signature": hashlib.sha256(json.dumps({k: v for k, v in start.items() if k != "time"},
                                                         sort_keys=True).encode()).hexdigest(),
            "map": map_result}


def compare(client, save, directory):
    """Run four trials on the named save, writing results to a new directory.

    The live client's initial mode is restored on exit. Repeating the first
    condition at the end helps reveal warm-up or run-order effects.
    """
    directory.mkdir(parents=True, exist_ok=False)
    summaries = []
    original = None
    try:
        for i, mode in enumerate("ABBA", 1):
            enabled = mode == "A"
            reply = client._post_message(f"set_routine_screenshots%{str(enabled).lower()}")
            if reply not in ("True", "False"):
                raise TrialError("Screenshot toggle unsupported by the installed mod.")
            if original is None:
                original = reply
            print(f"Starting {i}{mode}", flush=True)
            result = trial(client, save, enabled, directory / f"{i}{mode}")
            summaries.append(result)
            (directory / "summary.json").write_text(json.dumps(summaries, indent=2), encoding="utf-8")
            print(json.dumps(result), flush=True)
            if (result["unfocused_frames"] or result["viewport"] != summaries[0]["viewport"]
                    or result["start_signature"] != summaries[0]["start_signature"]):
                raise TrialError("Focus, viewport or starting state differed; trial flagged.")
    finally:
        if original is not None:
            client._post_message(f"set_routine_screenshots%{original}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", required=True, help="Spring 2 save folder name")
    parser.add_argument("--port", type=int, default=10783)
    parser.add_argument("--output", type=Path, default=PROJECT / "runs" /
                        f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-screenshots")
    args = parser.parse_args()
    print(f"Evidence: {args.output}", flush=True)
    compare(MeasuredClient(args.port), args.save, args.output)
