"""Compare low and medium reasoning on one archived decision or two fresh free-play pilots.

Previews are offline. Each live pilot starts from the named save on the title screen.
Run the low leg first and point the medium leg at the same output directory. Matching
the frozen save and the first paused request keeps subsequent trajectory differences
available for analysis. The historical trace is used only by the one-decision replay.
"""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import shutil
from pathlib import Path
import sys
import time
from xml.etree import ElementTree

from baseline import DEFAULT_ENV, MODEL, PROJECT, action_payload, read_key, request_action
from navigation_score import capture_snapshot
from execution_signals import load_events, segment_summary, turn_signals
from memory_features import MemoryFeatures
from parsnip import TrialError
import pilot

ARCHIVE = PROJECT / "runs" / "20261113T070530Z-pilot-1618446c.jsonl"
TURN = 172
TOKEN_CAP = 4096
PILOT_CALLS = 300
FEATURES = MemoryFeatures(exploration_grid=True)
EFFORTS = ("low", "medium")


def digest(value):
    """Hash a JSON value for comparing settings and inputs across independent processes."""
    return sha256(json.dumps(value, ensure_ascii=True).encode()).hexdigest()


def replay_input(path):
    """Read the recorded prompt, tools and text-only decision from the designated trace.

    Return header and model input. Refuse incompatible records rather than accidentally
    sending today's prompt, dropping an attachment, or scoring a different decision.
    """
    with path.open(encoding="utf-8") as stream:
        header = json.loads(stream.readline())
        for event in map(json.loads, stream):
            if event["event"] == "request" and event["turn"] == TURN:
                break
        else:
            raise ValueError("Archive lacks the turn-172 request.")
    if (header["event"] != "start" or header["model"] != MODEL or header["reasoning_effort"] != "low"
            or "map_image" in event or "gameplay_image" in event):
        raise ValueError("Expected a low-effort Luna trace and a text-only turn.")
    inputs = event["input"]
    world = inputs["world"]
    target = next((t for t in world["tiles"] if t["position"] == [67, 18]), {})
    held = world["inventory"][world["selected_slot"]]
    if (world["location"] != "Farm" or world["position"] != [67, 17] or not target.get("crop")
            or target.get("watered") is not False or held["name"] != "Watering Can"
            or held.get("water_left", 0) <= 0):
        raise ValueError("The source does not match the watering decision.")
    return header, inputs


def run_replay(path, output, key):
    """Submit ten alternating pairs and flush scored first actions to a fresh directory.

    Path selects the archived input. Output holds provenance and partial decisions on
    interruption. Return normally only after all twenty proposals have been recorded.
    """
    header, inputs = replay_input(path)
    settings = dict(instructions=header["instructions"], tools=header["tools"], max_output_tokens=TOKEN_CAP)
    schemas = {tool["name"]: tool["parameters"]["properties"] for tool in header["tools"]}
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, output / "reasoning_replay.py")
    manifest = {"source": str(path.resolve()), "source_sha256": sha256(path.read_bytes()).hexdigest(),
                "turn": TURN, "order": list(EFFORTS) * 10, "metric": "valid use(down)",
                "producer_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                "low_request": action_payload(inputs, reasoning_effort="low", **settings)}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    medium_tokens = []
    successes = dict.fromkeys(EFFORTS, 0)
    with (output / "decisions.jsonl").open("x", encoding="utf-8") as stream:
        for index, effort in enumerate(manifest["order"], start=1):
            meta = {"trial": index, "effort": effort}
            try:
                reply = request_action(inputs, key=key, reasoning_effort=effort, **settings)
            except pilot.INTERRUPTIONS as exc:
                print(json.dumps({**meta, **pilot.failure_event(exc, TURN),
                                  "reason": str(exc) if isinstance(exc, TrialError) else type(exc).__name__}),
                      file=stream, flush=True)
                raise
            usage = reply.get("usage") or {}
            tokens = (usage.get("output_tokens_details") or {}).get("reasoning_tokens")
            calls = [item for item in reply.get("output", []) if item.get("type") == "function_call"]
            row = {**meta, "status": reply["status"], "model": reply.get("model"), "usage": usage,
                   "choices": calls, "incomplete_details": reply.get("incomplete_details"), "correct": None}
            if reply["status"] == "completed":
                try:
                    name, args, _ = pilot.validate(reply, inputs["world"], schemas=schemas)
                    row["correct"] = name == "use" and args == {"direction": "down"}
                except ValueError as exc:
                    row.update(correct=False, rejected=str(exc))
                successes[effort] += row["correct"]
            print(json.dumps(row), file=stream, flush=True)
            if reply["status"] != "completed":
                raise TrialError(f"Replay stopped at trial {index}: {reply['status']}.")
            if effort == "medium":
                if tokens is None:
                    raise TrialError("Medium response omitted the reasoning-token count.")
                medium_tokens.append(tokens)
                if medium_tokens == [0, 0, 0]:
                    raise TrialError("First three medium responses reported zero reasoning tokens.")
    print(json.dumps({"completed_per_arm": 10, "correct": successes, "medium_reasoning_tokens": medium_tokens}))


def save_identity(path):
    """Return identity and content hash of an on-disk Year 1 Spring 1 Stardew save.

    The actual save file supplies both its named load slot and repeatable bytes. A
    run which sleeps may advance this file, so verify it again for the second leg.
    """
    data = path.read_bytes()
    root = ElementTree.fromstring(data)
    save_id = root.findtext("uniqueIDForThisGame")
    if (root.findtext("year"), root.findtext("currentSeason"), root.findtext("dayOfMonth")) != ("1", "spring", "1"):
        raise ValueError("Select a Year 1 Spring 1 save file.")
    if not save_id or path.name != path.parent.name or not path.name.endswith("_" + save_id):
        raise ValueError("Select the main file inside its matching Stardew save folder.")
    return {"slot": path.name, "save_id": save_id, "sha256": sha256(data).hexdigest()}


def load_morning(client, slot):
    """Load the named slot from the title screen and wait for the same 6:10 start on each leg."""
    client.load_game_record(slot)
    deadline = time.monotonic() + 65
    while time.monotonic() < deadline:
        try:
            world = pilot.observe(client)
        except (KeyError, json.JSONDecodeError):
            time.sleep(.2)
            continue
        if world["time"] == 610 and world["location"] == "FarmHouse" and world["menu"]["type"] == "No Menu":
            pilot.require_start(world)
            return
        time.sleep(.2)
    raise TrialError("The named Spring 1 farmhouse morning did not become ready at 6:10.")


def measures(events):
    """Summarize one actual trace, keeping unresolved turns out of action-rate denominators.

    Reuse the evaluator's signals. Divide resolved decisions by elapsed in-game hours,
    including skipped overnight time if the episode crosses midnight or sleeps.
    """
    records = turn_signals(events)
    metrics = segment_summary(records, records[0].turn, records[-1].turn)
    start = next(e["state"] for e in events if e["event"] == "initial")
    summary = pilot.summarize(events)
    end = summary["last_observed"]
    def minutes(state):
        return (state["day"] * 24 + state["time"] // 100) * 60 + state["time"] % 100
    elapsed = minutes(end) - minutes(start)
    usage = [e["usage"].get("output_tokens_details", {}).get("reasoning_tokens")
             for e in events if e["event"] == "response" and e.get("usage")]
    return {**metrics, "elapsed_game_minutes": elapsed,
            "decisions_per_elapsed_game_hour": 60 * metrics["decisions"] / elapsed if elapsed > 0 else None,
            "responses_with_reasoning": sum(n > 0 for n in usage if n is not None),
            "responses_reporting_reasoning": sum(n is not None for n in usage),
            "daily_observed_outcomes": summary["days"], "last_observed": end}


def pilot_leg(effort, save_file, output, port, key):
    """Play one fresh leg, comparing medium's first paused request with the saved low leg.

    Use a new trace per leg and stop before medium inference on a save, geometry or
    request mismatch. Record matching evidence independently of the model inputs.
    """
    identity = save_identity(save_file)
    # Both legs may be launched from different processes in an actively edited checkout.
    source_files = ("reasoning_replay.py", "pilot.py", "baseline.py", "exploration_map.py",
                    "memory_features.py", "tile_findings.py", "parsnip.py", "overnight.py",
                    "provider_connection.py", "pooled_provider.py", "tls_ack.py", "tcp_ack.c", "navigation_score.py", "execution_signals.py",
                    "StarDojo/env/actions.py")
    source_hashes = {name: sha256((PROJECT / name).read_bytes()).hexdigest() for name in source_files}
    reference = None
    if effort == "low":
        output.mkdir(parents=True, exist_ok=False)
        shutil.copyfile(__file__, output / "reasoning_replay.py")
        # A model-selected sleep may write a later morning to the live save slot.
        backup = output / "starting-save" / identity["slot"]
        backup.mkdir(parents=True)
        for source in (save_file, save_file.with_name("SaveGameInfo")):
            shutil.copyfile(source, backup / source.name)
        if save_identity(backup / save_file.name) != identity:
            raise TrialError("Save changed while preserving the starting copy.")
    else:
        low = load_events(output / "low.jsonl")
        if low[-1]["event"] != "end" or low[-1]["outcome"] not in ("budget_exhausted", "completed"):
            raise TrialError("The low leg did not finish its protocol.")
        if low[0]["save"] != identity:
            raise TrialError("Save differs from the low leg. Reload its original Spring 1 copy.")
        if low[0]["source_sha256"] != source_hashes:
            raise TrialError("Comparison source files changed since the low leg.")
        reference = json.loads((output / "low-opening.json").read_text(encoding="utf-8"))
    trace = output / f"{effort}.jsonl"
    if trace.exists() or (output / f"{effort}-opening.json").exists():
        raise TrialError("This leg already has an artifact in the comparison directory.")
    client = pilot.PilotClient(port)
    load_morning(client, identity["slot"])

    # StarDojo waits for an unpaused game before serving town_navigation.
    snap = capture_snapshot(client, output / f"{effort}-geometry.json")
    if str(snap["save"]) != identity["save_id"] or snap["day"] != 1:
        raise TrialError("Loaded save identity or date differs from the selected start.")

    def check_opening(inputs):
        """Fingerprint the actual paused model input and evaluator-only map before the first POST."""
        world = inputs["world"]
        if world["time"] != 610:
            raise TrialError("The loaded save or first paused clock does not match the selected start.")
        payload = action_payload(inputs, instructions=pilot.model_instructions(pilot.PILOT_GOAL, FEATURES),
                                 tools=pilot.model_tools(FEATURES), reasoning_effort=effort, max_output_tokens=TOKEN_CAP)
        payload.pop("reasoning")
        opening = {"request_except_effort_sha256": digest(payload), "geometry_sha256": digest(snap["maps"]),
                   "spend_limit": PILOT_CALLS}
        with (output / f"{effort}-opening.json").open("x", encoding="utf-8") as stream:
            json.dump(opening, stream)
        if reference is not None and reference != opening:
            raise TrialError("Opening request or collision geometry differs from low; stopped before inference.")

    outcome = pilot.trace_episode(client, key, trace, features=FEATURES, horizon=pilot.CALL_LIMIT,
                                  spend_limit=PILOT_CALLS, check_opening=check_opening,
                                  reasoning_effort=effort, max_output_tokens=TOKEN_CAP,
                                  metadata={"save": identity, "spend_limit": PILOT_CALLS, "port": port,
                                            "source_sha256": source_hashes})
    if outcome == "interrupted":
        raise TrialError(f"{effort} pilot interrupted; see {trace}.")
    client.exit_to_title()
    events = load_events(trace)
    with (output / f"{effort}-summary.json").open("x", encoding="utf-8") as stream:
        json.dump(measures(events), stream, indent=2)
    if effort == "medium":
        # A pilot may reach Spring 4 before spending its full budget.
        common = min(low[-1]["summary"]["calls_attempted"], events[-1]["summary"]["calls_attempted"])
        comparison = {"matched_decisions": common}
        for arm, leg in zip(EFFORTS, (low, events)):
            prefix = []
            for event in leg:
                if event["event"] == "request" and event["turn"] > common:
                    break
                prefix.append(event)
            comparison[arm] = measures(prefix)
        with (output / "comparison.json").open("x", encoding="utf-8") as stream:
            json.dump(comparison, stream, indent=2)


def main(argv=None):
    """Preview the protocol by default; execution explicitly selects an output and a leg."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", choices=("replay", "pilot"))
    parser.add_argument("--run", action="store_true", help="Execute model calls; default is offline preview")
    parser.add_argument("--output", type=Path, help="New experiment directory (medium reuses low's directory)")
    parser.add_argument("--effort", choices=EFFORTS, help="For pilot execution: low first, then medium")
    parser.add_argument("--save-file", type=Path, help="Main file of the named save loaded by this game instance")
    parser.add_argument("--archive", type=Path, default=ARCHIVE, help="Source for the one-decision replay")
    parser.add_argument("--port", type=int, default=10783)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    args = parser.parse_args(argv)
    if args.run and (args.output is None or (args.experiment == "pilot" and not (args.effort and args.save_file))):
        parser.error("Execution requires --output, and pilots also require --effort and --save-file.")
    if args.experiment == "replay":
        if args.run:
            run_replay(args.archive, args.output, read_key(args.env_file))
            return
        header, inputs = replay_input(args.archive)
        arms = [action_payload(inputs, instructions=header["instructions"], tools=header["tools"],
                               reasoning_effort=effort, max_output_tokens=TOKEN_CAP) for effort in EFFORTS]
        print(json.dumps({"turn": TURN, "total_calls": 20, "input_sha256": digest(inputs),
                          "archived_output_cap": header["max_output_tokens"], "both_output_caps": TOKEN_CAP,
                          "arm_differences": [k for k in arms[0] if arms[0][k] != arms[1][k]]}))
    elif args.run:
        pilot_leg(args.effort, args.save_file, args.output, args.port, read_key(args.env_file))
    else:
        print(json.dumps({"order": EFFORTS, "model": MODEL, "calls_per_leg": PILOT_CALLS,
                          "model_visible_horizon": pilot.CALL_LIMIT, "max_output_tokens": TOKEN_CAP,
                          "memory_features": asdict(FEATURES),
                          "instructions_sha256": digest(pilot.model_instructions(pilot.PILOT_GOAL, FEATURES)),
                          "tools_sha256": digest(pilot.model_tools(FEATURES)),
                          "save": save_identity(args.save_file) if args.save_file else None,
                          "live_opening_match": "unchecked"}))


if __name__ == "__main__":
    try:
        main()
    except (TrialError, OSError, ValueError, ElementTree.ParseError) as exc:
        sys.exit(str(exc))
