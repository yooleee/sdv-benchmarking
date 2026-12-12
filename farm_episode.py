# =============================================================================
# farm_episode.py
# -----------------------------------------------------------------------------
# Responsible for: Stating the farm-stage protocol in one place and running one
#                  episode of it from a tracked command.
# Role in project: Replaces the one-off operator scripts kept under runs/. It adds
#                  no game or model logic. It wires together the play loop
#                  (pilot.trace_episode), the launch and restore code
#                  (comparison_runtime), the spending ledger (comparison_budget)
#                  and the guidance text (stardew_guidance).
# Assumptions: macOS with the Steam build of Stardew Valley. The seated mod build,
#              its mods folder and the Spring 1 save exist under runs/. `check` is
#              offline and free. `preflight` launches the game and makes no model
#              call. `run` launches the game and makes paid model calls, and needs
#              a passing preflight directory whose protocol fingerprint is
#              identical to the current one.
# =============================================================================
"""Run or check one farm-stage episode: Spring 1 to 6 on Farm and FarmHouse only."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import shutil
import sys
import time
import traceback

import yaml

from baseline import DEFAULT_ENV, MODEL, REASONING_SUMMARIES, action_payload, read_key
from common import PROJECT, START, TrialError, file_hash, save_fingerprint, write_json
from comparison_budget import CONTEXT_LIMIT, OUTPUT_LIMIT, RATES, ComparisonBudget, usage_cost
from comparison_metrics import measure
from comparison_runtime import PROFILE_FILES, LocalRuntime, TrialGuard, prepare_arm, preserve_profile
from memory_features import FEATURES, add_memory_flags, resolve_memory
import observation_comparison as comparison
import pilot
from stardew_guidance import CONFIG, RECORDED_FARM_AIM, StardewGuidance

# ---- The protocol. roadmap.md describes it. These constants are what runs. ----
# Radius3 is the default and is what every episode before November 26 used. Viewport
# covers the whole camera rectangle. A mode is part of the protocol fingerprint, so a
# preflight in one mode never authorizes a run in the other.
MODE = "radius3"
MODES = ("radius3", "viewport")
REASONING = "medium"
# Efforts an episode may ask for. Every recorded episode before December 9, 2026 used REASONING.
EFFORTS = ("low", "medium", "high")
# The names of the objective's sentences on what the farm is for, read from the config
# so the flag's choices and the sentences cannot drift apart.
FARM_AIMS = tuple(yaml.safe_load(CONFIG.read_bytes())["farm_aims"])
# The episode ends on the first morning of STOP_DAY, so the model plays Spring 1 to 6.
STOP_DAY = 7
END_DAY = "Spring 6"
AREAS = ("Farm", "FarmHouse")
# Six days at 1,200 decisions each. The model sees this number as its true limit.
CAP = pilot.MAX_CALL_LIMIT
# 9.5 hours. At the November 20 pace of 4.65 s per decision the cap takes 9.3 hours.
SECONDS = 34_200
# check_focus stops the run once the audit exits, so the audit outlives the deadline.
AUDIT_SECONDS = SECONDS + 300
# The tile-label build of December 7, 2026 (tree stage, large debris, the cause of a
# blocked tile and named drops). A different DLL is a different protocol.
DLL_SHA256 = "82f88852ebac746649fab201a9f816a7739817362976cc05267b909eb59f8be3"
# Guard against a mistyped ceiling. Five episodes that each use the whole cap are
# estimated at about $20, so no single approved ceiling should need more than this.
MAX_CEILING_USD = "25"
# The November 20 runs: $0.2259 for 400 Radius3 requests and $0.7040 for 367 Viewport
# requests. Used only for a printed estimate.
ESTIMATE_USD_PER_CALL = {"radius3": Decimal("0.2259") / 400, "viewport": Decimal("0.7040") / 367}
SOURCES = ("farm_episode.py", "pilot.py", "baseline.py", "comparison_budget.py", "comparison_runtime.py",
           "observation_comparison.py", "stardew_guidance.py", "memory_features.py", "tile_findings.py",
           "exploration_map.py", "overnight.py", "parsnip.py", "pooled_provider.py", "common.py")
# Where the preflight saves the opening request, relative to its directory.
OPENING = "opening/opening.request.json"
# The preflight is a few dozen scripted actions. Ten minutes is a generous deadline.
PREFLIGHT_SECONDS = 600

# ---- The preflight's scripted walk on the fixed Spring 1 save. ----
# Each step is (action, arguments, area expected afterwards, tile expected afterwards).
# It starts at FarmHouse [8, 9], where comparison_runtime.prepare_arm leaves the farmer.
# The tiles come from the November 20 Radius3 run, which walked them on this save: the
# farmhouse exit at [3, 12] arrives at Farm [64, 15], row 17 is clear from x=64 to x=79,
# and the BusStop exits are at x=80. Every step is still validated against the live
# observation and its arrival is checked, so a changed save fails loudly.
WALK_OUT = (("move", {"dx": 0, "dy": 1}, "FarmHouse", [8, 10]),
            ("move", {"dx": -3, "dy": 0}, "FarmHouse", [5, 10]),
            ("move", {"dx": -2, "dy": 2}, "Farm", [64, 15]),
            ("move", {"dx": 0, "dy": 2}, "Farm", [64, 17]),
            ("move", {"dx": 1, "dy": 0}, "Farm", [65, 17]),
            ("move", {"dx": 3, "dy": 0}, "Farm", [68, 17]),
            ("move", {"dx": 2, "dy": 0}, "Farm", [70, 17]),
            ("move", {"dx": 3, "dy": 0}, "Farm", [73, 17]),
            ("move", {"dx": 3, "dy": 0}, "Farm", [76, 17]),
            ("move", {"dx": 3, "dy": 0}, "Farm", [79, 17]))
WALK_BACK = (("move", {"dx": -3, "dy": 0}, "Farm", [76, 17]),
             ("move", {"dx": -3, "dy": 0}, "Farm", [73, 17]),
             ("move", {"dx": -3, "dy": 0}, "Farm", [70, 17]),
             ("move", {"dx": -3, "dy": 0}, "Farm", [67, 17]),
             ("move", {"dx": -3, "dy": 0}, "Farm", [64, 17]),
             ("move", {"dx": 0, "dy": -2}, "Farm", [64, 15]),
             ("interact", {"direction": "up"}, "FarmHouse", [3, 11]))
# ---- The preflight's dialogue check. ----
# Walking onto the bed tile from [9, 9] opens "Go to sleep for the night?" on this save
# (second farm episode, 2026-11-23, turns 287 and 289).
BED_SIDE, BED = [9, 9], [10, 9]
# How long the check keeps the game paused after dismissing the question before probing
# again. A decision pauses the game for about this long, and the dialogue that
# interrupted the second episode vanished within 3.5 seconds of such a pause.
DIALOGUE_HOLD_SECONDS = 2
GAME_ROOT = Path.home() / "Library/Application Support/Steam/steamapps/common/Stardew Valley/Contents/MacOS"
PROFILE = Path.home() / ".config/StardewValley"


def stamp():
    """
    Return the current time as an ISO 8601 UTC string.

    Returns:
        A str such as "2026-11-23T10:00:00.000000+00:00".

    Why:
        Evidence files from different machines and seasons must sort and compare without
        a local time zone.
    """
    return datetime.now(timezone.utc).isoformat()


def guidance(move_radius=pilot.MOVE_RADIUS, farm_aim=RECORDED_FARM_AIM):
    """
    Load the participant guidance for the farm stage.

    Args:
        move_radius: The move limit of the episode, which the navigation text states.
        farm_aim: One of FARM_AIMS. Names the objective's sentence on what the farm is for.

    Returns:
        A StardewGuidance whose objective names Spring 6 and states the area limit.

    Why:
        The preflight, the offline check and the paid run must read identical
        instructions. One loader call, used by all three, keeps them from drifting.
    """
    return StardewGuidance.load(end_day=END_DAY, farm_only=True,
                                move_reach=pilot.move_reach_phrase(move_radius), farm_aim=farm_aim)


def protocol(mode=MODE, features=FEATURES, move_radius=pilot.MOVE_RADIUS, reasoning_summary=None,
             reasoning_effort=REASONING, farm_aim=RECORDED_FARM_AIM, input_list=False):
    """
    Return the farm-stage settings together with fingerprints of every input file.

    Args:
        mode: Observation mode, one of MODES.
        features: Memory settings of the episode. The default is the setting every
            farm episode before December 3, 2026 ran with.
        move_radius: Tiles a move may cover on each axis, or pilot.MOVE_TO_VIEW for any
            listed tile. The default is the three tiles of every episode before
            December 7, 2026.
        reasoning_summary: None, or one of baseline.REASONING_SUMMARIES when the episode
            asks the provider for a summary of the model's reasoning. It changes the
            request body, so it is part of the protocol.
        reasoning_effort: One of EFFORTS. How much reasoning the request asks the model
            for. The default is the medium of every episode before December 9, 2026.
        farm_aim: One of FARM_AIMS. Names the objective's sentence on what the farm is
            for. It changes the instructions, so it is part of the protocol. The default
            is the sentence of every farm-stage episode through December 9, 2026.
        input_list: Whether the model may send several inputs in one reply with
            do_in_order. It adds a tool and a guide to the request, so it is part of
            the protocol. Off in every episode through December 10, 2026.

    Returns:
        A JSON-safe dict. Raises TrialError if the mode is unknown, or if the mod build
        or the installed mod DLL differs from the pinned build.

    Why:
        A preflight saves this dict and a paid run requires an identical one. Any edit
        to the code, the YAML, the save or the DLL after a preflight therefore forces a
        new preflight before money is spent. This shows drift. It does not make the
        build reproducible.
    """
    if mode not in MODES:
        raise TrialError(f"Unknown observation mode {mode!r}. Use one of {', '.join(MODES)}.")
    pilot.require_move_radius(move_radius)
    if reasoning_summary is not None and reasoning_summary not in REASONING_SUMMARIES:
        raise TrialError(f"Reasoning summary must be one of {', '.join(REASONING_SUMMARIES)}, "
                         f"not {reasoning_summary!r}.")
    if reasoning_effort not in EFFORTS:
        raise TrialError(f"Reasoning effort must be one of {', '.join(EFFORTS)}, not {reasoning_effort!r}.")
    if farm_aim not in FARM_AIMS:
        raise TrialError(f"Objective must be one of {', '.join(FARM_AIMS)}, not {farm_aim!r}.")
    installed = PROJECT / comparison.MODS / "StardojoMod/StardojoMod.dll"
    if file_hash(PROJECT / comparison.BUILD) != DLL_SHA256 or file_hash(installed) != DLL_SHA256:
        raise TrialError("The mod build or the installed mod DLL differs from the pinned seated build.")
    return {"stage": "farm", "model": MODEL, "observation_mode": mode, "reasoning": reasoning_effort,
            "reasoning_summary": reasoning_summary,
            "max_output_tokens": OUTPUT_LIMIT, "stop_day": STOP_DAY, "end_day": END_DAY,
            "allowed_areas": list(AREAS), "move_radius": move_radius, "input_list": input_list,
            "call_limit": CAP, "seconds": SECONDS,
            "audit_seconds": AUDIT_SECONDS, "memory": asdict(features), "display": comparison.DISPLAY,
            "guidance": "yaml_farm_only", "farm_aim": farm_aim, "config_sha256": file_hash(CONFIG), "pyyaml": yaml.__version__,
            "pricing": {"checked_date": "2026-11-17", "usd_per_million": RATES, "context_limit": CONTEXT_LIMIT},
            "save": save_fingerprint(START), "mod_build": comparison.BUILD, "mods": comparison.MODS,
            "mod_dll_sha256": DLL_SHA256,
            "focus_helper_sha256": file_hash(PROJECT / ".venv/bin/focus_audit"),
            "source_sha256": {name: file_hash(PROJECT / name) for name in SOURCES}}


def opening_request(inputs, instructions, features=FEATURES, reasoning_summary=None, reasoning_effort=REASONING,
                    input_list=False):
    """
    Build the request body the episode sends for a given model input.

    Args:
        inputs: The model input dict (turn, call_limit, world, notebook, guidance).
        instructions: The episode instructions string.
        features: Memory settings of the episode, which decide the tools' memory fields.
        reasoning_summary: The reasoning summary the episode asks for, or None.
        reasoning_effort: The reasoning effort the episode asks for.
        input_list: Whether the episode offers do_in_order among its tools.

    Returns:
        The Responses API body as a dict, including the service tier.

    Why:
        The offline check and the live opening check both rebuild a request and compare
        it with the one saved by the preflight. Building it in one function means they
        compare like with like.
    """
    return {**action_payload(inputs, instructions=instructions, tools=pilot.model_tools(features, input_list),
                             reasoning_effort=reasoning_effort, max_output_tokens=OUTPUT_LIMIT,
                             reasoning_summary=reasoning_summary),
            "service_tier": "default"}


def verified_preflight(directory, settings):
    """
    Require a passing, unpaid preflight made under exactly the current protocol.

    Args:
        directory: pathlib.Path of a preflight evidence directory.
        settings: The current protocol() dict.

    Returns:
        The opening request saved by the preflight, as a dict. Raises TrialError if the
        preflight is missing a file, failed, was paid, used another protocol, or did not
        restore the profile.

    Why:
        The preflight is the evidence that the game launches, the boundary refuses exits
        and the profile is restored. It only counts for the code and inputs it ran with.
    """
    try:
        saved = json.loads((directory / "protocol.json").read_text())
        result = json.loads((directory / "result.json").read_text())
        restored = json.loads((directory / "restoration.json").read_text())["original_files_match"]
        opening = json.loads((directory / OPENING).read_text())
    except (OSError, KeyError, json.JSONDecodeError) as exc:
        raise TrialError(f"The preflight directory is incomplete: {exc}") from None
    if saved != settings:
        raise TrialError("The preflight was made under a different protocol. Run a new preflight.")
    if result.get("paid") is not False or result.get("passed") is not True:
        raise TrialError("The preflight did not pass without model calls.")
    if set(restored) != set(PROFILE_FILES) or not all(value is True for value in restored.values()):
        raise TrialError("The preflight did not restore the game profile.")
    return opening


def opening_check(reference, directory, instructions, features=FEATURES, reasoning_summary=None,
                  reasoning_effort=REASONING, input_list=False):
    """
    Return a check that the episode's first request equals the preflight's.

    Args:
        reference: The opening request saved by the preflight.
        directory: Episode evidence directory, where the actual request is saved.
        instructions: The episode instructions string.
        features: Memory settings of the episode.
        reasoning_summary: The reasoning summary the episode asks for, or None.
        reasoning_effort: The reasoning effort the episode asks for.

    Returns:
        A function taking the first model input. It raises TrialError on a difference.

    Why:
        The runner calls this on the first paused observation, before any model call. A
        difference means the game did not start in the reviewed state, and stopping here
        costs nothing.
    """
    def check(inputs):
        actual = opening_request(inputs, instructions, features, reasoning_summary, reasoning_effort, input_list)
        write_json(directory / "opening.request.json", actual)
        compared = []
        for body in (reference, actual):
            state = json.loads(body["input"])
            # Each capture gets a fresh identifier, so it is the one expected difference.
            state["world"].get("coverage", {}).pop("capture_id", None)
            compared.append({**body, "input": state})
        if compared[0] != compared[1]:
            raise TrialError("The opening request differs from the preflight's.")
    return check


def carried_spending(path, ceiling):
    """
    Read what earlier episodes spent under the same approved ceiling.

    Args:
        path: pathlib.Path of an earlier episode's result.json, or None for a first episode.
        ceiling: The approved ceiling for this batch, as a Decimal.

    Returns:
        The amount already spent, as a Decimal. Zero when path is None. Raises TrialError
        if the earlier result has an unresolved request or belongs to another ceiling.

    Why:
        Several episodes share one approved ceiling. Each is a separate command, so the
        running total has to be handed from one to the next. An unresolved earlier
        request may still be billed, so a person must settle it before spending more.
    """
    if path is None:
        return Decimal(0)
    try:
        budget = json.loads(path.read_text())["budget"]
        spent, limit = Decimal(budget["spent_usd"]), Decimal(budget["limit_usd"])
    except (OSError, KeyError, TypeError, json.JSONDecodeError, InvalidOperation) as exc:
        raise TrialError(f"The carry-in result cannot be read: {exc}") from None
    if budget.get("pending_usd") is not None or budget.get("blocked") is not False:
        raise TrialError("The carry-in result has unresolved spending. Settle it by hand first.")
    if limit != ceiling:
        raise TrialError(f"The carry-in result was run under a ${limit} ceiling, not ${ceiling}.")
    return spent


def run_episode(output, preflight, ceiling_usd, *, mode=MODE, features=FEATURES, carry_in=None, runtime=None,
                key=None, move_radius=pilot.MOVE_RADIUS, reasoning_summary=None, reasoning_effort=REASONING,
                farm_aim=RECORDED_FARM_AIM, input_list=False):
    """
    Launch the game, play one paid farm-stage episode and write its evidence.

    Args:
        output: pathlib.Path of a new evidence directory. It must not exist.
        preflight: pathlib.Path of a passing preflight directory for the current protocol.
        ceiling_usd: Approved spending ceiling for the batch, as a decimal string.
        mode: Observation mode, one of MODES. The preflight must be in the same mode.
        features: Memory settings of the episode. The preflight must have been made
            with the same ones, because they are part of the protocol it saved.
        carry_in: Optional pathlib.Path of the previous episode's result.json.
        runtime: Object with LocalRuntime's interface. Tests pass a fake. By default the
            real game is launched.
        key: Provider API key. Read from the gitignored .env by default.
        move_radius: The move limit of the episode (see protocol). The preflight must
            have been made with the same one.
        reasoning_summary: None, or one of baseline.REASONING_SUMMARIES to ask the
            provider for a summary of the model's reasoning with each reply. The
            summaries are written to the trace and never shown to the model. The
            preflight must have been made with the same value.
        reasoning_effort: One of EFFORTS (see protocol). The preflight must have been
            made with the same one.
        farm_aim: One of FARM_AIMS (see protocol). The preflight must have been made
            with the same one.

    Returns:
        The outcome: "completed", "budget_exhausted" or "interrupted".

    Why:
        Every gate that can fail without the game runs first, so a bad argument or a
        stale preflight never opens the game or reaches the provider. Once the game is
        open, result.json and metrics.json are written on every exit path, because an
        interrupted episode is evidence too and its spending must be carried forward.
    """
    settings = protocol(mode, features, move_radius, reasoning_summary, reasoning_effort, farm_aim, input_list)
    text = guidance(move_radius, farm_aim)
    reference = verified_preflight(preflight, settings)
    try:
        ceiling = Decimal(ceiling_usd)
        budget = ComparisonBudget(limit_usd=ceiling_usd, calls_per_arm=CAP, seconds_per_arm=SECONDS,
                                  max_usd=MAX_CEILING_USD, max_calls=CAP, max_seconds=SECONDS)
    except (InvalidOperation, ValueError):
        raise TrialError(f"The ceiling must be a dollar amount above 0 and at most {MAX_CEILING_USD}.") from None
    carry = carried_spending(carry_in, ceiling)
    budget.spent_usd = carry
    # The ledger reserves a worst-case request before each call. With less than that
    # left, the game would open and the episode would stop before its first decision.
    reserve = usage_cost({"input_tokens": CONTEXT_LIMIT, "output_tokens": OUTPUT_LIMIT})
    if carry + reserve > ceiling:
        raise TrialError(f"Only ${ceiling - carry} remains under the ceiling. One request can reserve ${reserve}.")
    if key is None:
        key = read_key(DEFAULT_ENV)
    output.mkdir(parents=True, exist_ok=False)
    if runtime is None:
        runtime = LocalRuntime(GAME_ROOT, PROFILE, output, audit_seconds=AUDIT_SECONDS)
    shutil.copy2(CONFIG, output / CONFIG.name)
    write_json(output / "protocol.json", {"protocol": settings, "ceiling_usd": str(ceiling),
               "carry_in_usd": str(carry), "carry_in_source": None if carry_in is None else str(carry_in),
               "preflight": str(preflight)})
    instructions = pilot.episode_instructions(features, mode, text, move_radius, input_list)
    trace = output / "episode.jsonl"
    started, outcome, reason = stamp(), "interrupted", None
    try:
        runtime.require_stopped()
        with preserve_profile(runtime.profile, output / "original-state", require_stopped=runtime.require_stopped):
            try:
                client = runtime.start(mode)
                guard = TrialGuard(client, runtime.check_focus, seconds=SECONDS)
                budget.begin_arm(mode)
                outcome = pilot.trace_episode(
                    client, key, trace, features=features, horizon=CAP, guidance=text,
                    reasoning_effort=reasoning_effort, max_output_tokens=OUTPUT_LIMIT, budget=budget,
                    check_state=guard,
                    check_opening=opening_check(reference, output, instructions, features, reasoning_summary,
                                                reasoning_effort, input_list),
                    stop_day=STOP_DAY, allowed_areas=AREAS, move_radius=move_radius, input_list=input_list,
                    reasoning_summary=reasoning_summary,
                    metadata={"protocol": settings})
            finally:
                runtime.stop()
    except TrialError as exc:
        # Launch, restore and shutdown failures. The episode's own interruptions are
        # already recorded in the trace by trace_episode.
        outcome, reason = "interrupted", str(exc)
    except BaseException as exc:
        reason = type(exc).__name__
        raise
    finally:
        if trace.exists():
            events = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
            write_json(output / "metrics.json", measure(events))
            if reason is None and events and events[-1]["event"] == "end":
                reason = events[-1]["reason"]
        write_json(output / "result.json", {"outcome": outcome, "reason": reason, "start_utc": started,
                   "end_utc": stamp(), "episode_usd": str(budget.spent_usd - carry),
                   "budget": budget.snapshot()})
    return outcome


def proposal(action, args):
    """
    Wrap a scripted action in the shape of a model response, for pilot.validate.

    Args:
        action: Action name, such as "move".
        args: The action's own arguments, such as {"dx": 1, "dy": 0}.

    Returns:
        A dict shaped like a provider response holding one function call, with the
        notebook fields set to null.

    Why:
        The preflight must pass its scripted actions through the same validation a model's
        action gets. Otherwise it would prove the boundary only for a code path the
        episode never uses.
    """
    arguments = {**args, "current_plan": None, "finding_update": None}
    return {"output": [{"type": "function_call", "name": action, "arguments": json.dumps(arguments)}]}


def scripted_step(client, guard, current, action, args, label):
    """
    Validate and dispatch one scripted action exactly as an episode would a model's.

    Args:
        client: Game client.
        guard: Foreground, display and deadline checks, called before and after.
        current: The observation the action is chosen on.
        action: Action name, such as "move".
        args: The action's own arguments.
        label: Name of the calling check, used in the guard's phase for diagnostics.

    Returns:
        (observation afterwards, JSON-safe record of the step). Raises TrialError if
        validation rejects the action.

    Why:
        Both preflight checks walk the farmer with scripted actions. Sharing one path
        through pilot.validate and pilot.dispatch keeps them on the code an episode uses.
    """
    try:
        name, checked, _, _ = pilot.validate(proposal(action, args), current, allowed_areas=AREAS)
    except ValueError as exc:
        raise TrialError(f"Scripted {action} {args} at {current['location']} "
                         f"{current['position']} was rejected: {exc}") from None
    guard(current, f"before_{label}_step")
    after, details = pilot.dispatch(client, name, checked, current, time.sleep)
    guard(after, f"after_{label}_step")
    return after, {"action": name, "args": checked, "location": after["location"],
                   "position": after["position"], "menu": after["menu"]["type"], **details}


def dialogue_fixture(client, guard):
    """
    Decline the sleep question twice, by answering No and by close_menu, without sleeping.

    Args:
        client: Game client on the restored save, with the farmer at FarmHouse [8, 9].
        guard: Foreground, display and deadline checks, called around every action.

    Returns:
        A JSON-safe dict with every step, the index used for No and whether close_menu
        dismissed the question. The farmer ends where it started. Raises TrialError if
        the question does not open, if No leaves it open, if the day changes, or if the
        world changes while the game is held paused after either dismissal. The error
        carries the steps taken so far as `steps`.

    Why:
        The model must be able to back out of a prompt it did not intend. On 2026-11-23
        doing so ended an episode: the runner reported the dialogue as still open, it
        then closed while the model was thinking, and the guard stopped the run. The
        fix (pilot.settle_menu) is tested offline on a fake. Only the real game shows
        that its wait is long enough, so this repeats the sequence there and then holds
        the game paused, as a decision does, before probing again.
    """
    current, _ = pilot.settle_camera(client, pilot.settle(client))
    start, day, steps = current["position"], current["day"], []

    def take(action, args):
        nonlocal current
        current, step = scripted_step(client, guard, current, action, args, "dialogue")
        steps.append(step)

    def walk_to(target):
        x, y = current["position"]
        take("move", {"dx": target[0] - x, "dy": target[1] - y})
        if (current["location"], current["position"]) != ("FarmHouse", target):
            raise TrialError(f"Scripted move reached {current['location']} {current['position']}, "
                             f"not FarmHouse {target}.")

    def open_question():
        walk_to(BED_SIDE)
        walk_to(BED)
        pilot.sleep_choice(current["menu"])  # raises TrialError unless the sleep question is showing

    def hold(label):
        # A decision pauses the game. Whatever was observed must still be true afterwards.
        client.pause_game()
        try:
            time.sleep(DIALOGUE_HOLD_SECONDS)
            guard(current, f"{label}_hold")
        finally:
            client.resume_game()

    def decline():
        keys = [response["responseKey"].lower() for response in current["menu"]["responses"]]
        if "no" not in keys:
            raise TrialError("The sleep question has no No option.")
        take("choose_option", {"index": keys.index("no") + 1})
        if current["menu"]["type"] != "No Menu":
            raise TrialError("Answering No left the sleep question open.")
        return keys.index("no") + 1

    try:
        open_question()
        index = decline()
        hold("declined")
        open_question()
        take("close_menu", {})
        hold("closed")
        dismissed = current["menu"]["type"] == "No Menu"
        if not dismissed:
            # Not a failure: some dialogues need a second press. Clear it the reliable way.
            decline()
        if current["day"] != day:
            raise TrialError("The day changed although sleep was never confirmed.")
        walk_to(start)
    except TrialError as exc:
        # The first live run of this check failed and left no record of what it had done.
        exc.steps = steps
        raise
    return {"steps": steps, "declined_index": index, "close_menu_dismissed_question": dismissed}


def boundary_fixture(client, guard, move_radius=pilot.MOVE_RADIUS):
    """
    Walk to the edge of the farm, confirm the exits there are refused, and walk back in.

    Args:
        client: Game client on the restored save, with the farmer at FarmHouse [8, 9].
        guard: Foreground, display and deadline checks, called around every action.
        move_radius: The move limit of the episodes this preflight is for. Every closed
            exit a move could name under that limit must be refused. The scripted walk
            itself uses steps of at most three tiles under any limit.

    Returns:
        A JSON-safe dict with every step taken and every exit that was refused. Raises
        TrialError if a step is rejected, arrives somewhere unexpected, or if any exit
        to another area at the edge is not refused.

    Why:
        Offline tests show the boundary rule on synthetic and archived observations. Only
        the live game shows that its real exit labels trigger the rule, that the allowed
        crossing between Farm and FarmHouse still works in both directions, and that a
        refused exit sends nothing to the game.
    """
    current, _ = pilot.settle_camera(client, pilot.settle(client))
    steps = []

    def take(action, args, location, position):
        nonlocal current
        after, step = scripted_step(client, guard, current, action, args, "boundary")
        steps.append(step)
        if (after["location"], after["position"]) != (location, position):
            raise TrialError(f"Scripted {action} {args} reached {after['location']} "
                             f"{after['position']}, not {location} {position}.")
        pilot.require_area(after, AREAS)
        current = after

    for step in WALK_OUT:
        take(*step)
    x, y = current["position"]
    closed = [tile for tile in current["tiles"] if tile.get("exit") not in (None, *AREAS)
              and (move_radius == pilot.MOVE_TO_VIEW
                   or max(abs(tile["position"][0] - x), abs(tile["position"][1] - y)) <= move_radius)]
    if not closed:
        raise TrialError("No exit to another area is within reach at the edge of the farm.")
    refused = []
    for tile in closed:
        dx, dy = tile["position"][0] - x, tile["position"][1] - y
        try:
            pilot.validate(proposal("move", {"dx": dx, "dy": dy}), current, allowed_areas=AREAS,
                           move_radius=move_radius)
        except ValueError as exc:
            refused.append({"position": tile["position"], "exit": tile["exit"], "message": str(exc)})
        else:
            raise TrialError(f"The exit to {tile['exit']} at {tile['position']} was not refused.")
    # A refusal must leave the game untouched: nothing was dispatched, so nothing moved.
    still = pilot.settle(client)
    if (still["location"], still["position"]) != (current["location"], current["position"]):
        raise TrialError("The farmer moved although every exit was refused.")
    for step in WALK_BACK:
        take(*step)
    return {"steps": steps, "refused_exits": refused}


def run_preflight(output, *, mode=MODE, features=FEATURES, runtime=None, move_radius=pilot.MOVE_RADIUS,
                  reasoning_summary=None, reasoning_effort=REASONING, farm_aim=RECORDED_FARM_AIM, input_list=False):
    """
    Launch the game without any model call and record whether the protocol's setup works.

    Args:
        output: pathlib.Path of a new evidence directory. It must not exist.
        mode: Observation mode, one of MODES.
        features: Memory settings of the episodes this preflight is for.
        runtime: Object with LocalRuntime's interface. Tests pass a fake. By default the
            real game is launched.
        move_radius: The move limit of the episodes this preflight is for (see protocol).
        reasoning_summary: The reasoning summary those episodes ask for, or None. It is
            part of the opening request this preflight saves. No model call is made.
        reasoning_effort: The reasoning effort those episodes ask for (see protocol).
        farm_aim: The objective sentence those episodes are sent (see protocol).

    Returns:
        True if every check passed, otherwise False. The reason is in result.json.

    Why:
        A paid run requires this evidence. It shows, for free, that the pinned build
        launches on the restored save, that the opening request is the reviewed one, that
        actions dispatch, that a declined dialogue is reported as it settles, that the
        area boundary holds on the real map and that the profile is restored afterwards.
    """
    settings = protocol(mode, features, move_radius, reasoning_summary, reasoning_effort, farm_aim, input_list)
    text = guidance(move_radius, farm_aim)
    output.mkdir(parents=True, exist_ok=False)
    if runtime is None:
        runtime = LocalRuntime(GAME_ROOT, PROFILE, output)
    write_json(output / "protocol.json", settings)
    started, passed, error, trace, steps = stamp(), False, None, None, None
    try:
        runtime.require_stopped()
        with preserve_profile(runtime.profile, output / "original-state", require_stopped=runtime.require_stopped):
            try:
                client = runtime.start(mode)
                guard = TrialGuard(client, runtime.check_focus, seconds=PREFLIGHT_SECONDS)
                prepare_arm(client, guard, output / "opening", text, call_limit=CAP, features=features,
                            move_radius=move_radius, reasoning_summary=reasoning_summary,
                            reasoning_effort=reasoning_effort, input_list=input_list)
                write_json(output / "dialogue.json", dialogue_fixture(client, guard))
                write_json(output / "boundary.json", boundary_fixture(client, guard, move_radius))
                passed = True
            finally:
                runtime.stop()
    except Exception as exc:
        # Any failure is a failed preflight and is recorded as such. Only an operator
        # interrupt (not an Exception) propagates, after the result is written.
        passed, error, steps = False, f"{type(exc).__name__}: {exc}", getattr(exc, "steps", None)
        # A TrialError is a check that said no and explains itself. Anything else is
        # unexpected, so keep where it came from for diagnosis.
        if not isinstance(exc, TrialError):
            trace = traceback.format_exc()
    finally:
        write_json(output / "result.json", {"paid": False, "passed": passed, "error": error,
                                            "traceback": trace, "steps_before_failure": steps,
                                            "start_utc": started, "end_utc": stamp()})
    return passed


def check(preflight=None, *, mode=MODE, features=FEATURES, move_radius=pilot.MOVE_RADIUS, reasoning_summary=None,
          reasoning_effort=REASONING, farm_aim=RECORDED_FARM_AIM, input_list=False):
    """
    Verify the protocol's inputs offline and return a summary, with no game or model.

    Args:
        preflight: Optional pathlib.Path of a preflight directory to verify as well.
        mode: Observation mode, one of MODES.
        features: Memory settings to check under.
        move_radius: The move limit to check under (see protocol).
        reasoning_summary: The reasoning summary setting to check under, or None.
        reasoning_effort: The reasoning effort to check under (see protocol).
        farm_aim: The objective sentence to check under (see protocol).

    Returns:
        A JSON-safe dict with the main settings, the memory features that are on, a cost
        estimate at the cap (measured without the step log, which adds input) and, when a
        preflight is given, confirmation that its opening request can be rebuilt exactly.

    Why:
        This is the free command to run before asking for approval of a paid run. It
        answers whether the pinned build is in place and whether an existing preflight
        still matches the code.
    """
    settings = protocol(mode, features, move_radius, reasoning_summary, reasoning_effort, farm_aim, input_list)
    text = guidance(move_radius, farm_aim)
    summary = {"check": "passed", "paid_calls": 0, "observation_mode": mode, "call_limit": CAP, "stop_day": STOP_DAY,
               "reasoning_effort": reasoning_effort, "reasoning_summary": reasoning_summary,
               "allowed_areas": list(AREAS), "move_radius": move_radius, "input_list": input_list,
               "hours_limit": SECONDS / 3600,
               "farm_aim": farm_aim, "objective": text.objective,
               "memory": [name for name, on in asdict(features).items() if on],
               "estimate_at_cap_usd": str((ESTIMATE_USD_PER_CALL[mode] * CAP).quantize(Decimal("0.01"))),
               "estimate_basis": f"November 20 {mode} rate, not a bound",
               "largest_ceiling_usd": MAX_CEILING_USD, "preflight": None}
    if preflight is not None:
        reference = verified_preflight(preflight, settings)
        rebuilt = opening_request(json.loads(reference["input"]),
                                  pilot.episode_instructions(features, mode, text, move_radius, input_list),
                                  features, reasoning_summary, reasoning_effort, input_list)
        if rebuilt != reference:
            raise TrialError("The preflight's opening request cannot be rebuilt from the current code.")
        summary["preflight"] = "matches the current protocol"
    return summary


def move_radius_argument(text):
    """
    Read the --move-radius value from the command line.

    Args:
        text: The argument as typed: a whole number, or the word in pilot.MOVE_TO_VIEW.

    Returns:
        An int, or pilot.MOVE_TO_VIEW. Raises argparse.ArgumentTypeError for anything else,
        which argparse reports as a usage error.

    Why:
        The limit is part of the protocol a paid run is approved under, so a mistyped
        value must stop the command and not fall back to a default.
    """
    try:
        value = text if text == pilot.MOVE_TO_VIEW else int(text)
        pilot.require_move_radius(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"must be a positive whole number or {pilot.MOVE_TO_VIEW!r}, not {text!r}") from None
    return value


def main(argv=None):
    """
    Parse the command line and run the chosen subcommand.

    Args:
        argv: Argument list, or None to use the process arguments.

    Returns:
        Process exit status as an int: 0 for a passed check, a passed preflight or an
        episode that ran to its end, 1 for a failed preflight, an interrupted episode or
        a refused gate.

    Why:
        `run` has no default ceiling and no default output directory, so a paid episode
        cannot start by accident and never overwrites earlier evidence.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    checking = commands.add_parser("check", help="offline: verify the pinned build and, optionally, a preflight")
    checking.add_argument("--preflight", type=Path, help="preflight directory to verify")
    preparing = commands.add_parser("preflight", help="launch the game with no model call and test the setup")
    preparing.add_argument("output", type=Path, help="new evidence directory, which must not exist")
    running = commands.add_parser("run", help="PAID: launch the game and play one episode")
    running.add_argument("output", type=Path, help="new evidence directory, which must not exist")
    running.add_argument("--preflight", type=Path, required=True, help="passing preflight directory")
    running.add_argument("--ceiling-usd", required=True,
                         help=f"approved spending ceiling for this batch (at most {MAX_CEILING_USD})")
    running.add_argument("--carry-in", type=Path, help="result.json of the previous episode under the same ceiling")
    for command in (checking, preparing, running):
        command.add_argument("--mode", choices=MODES, default=MODE,
                             help=f"observation mode (default {MODE}). A run needs a preflight in the same mode")
        # The same flags as pilot.py. With none given the memory is the recorded setting,
        # grid included. A run needs a preflight made with the same flags.
        add_memory_flags(command)
        command.add_argument("--move-radius", type=move_radius_argument, default=pilot.MOVE_RADIUS,
                             help=f"tiles a move may cover on each axis, or {pilot.MOVE_TO_VIEW!r} for any listed "
                                  f"tile (default {pilot.MOVE_RADIUS}). A run needs a preflight with the same value")
        command.add_argument("--reasoning-summary", choices=REASONING_SUMMARIES, default=None,
                             help="ask the provider for a summary of the model's reasoning with each reply and "
                                  "save it in the trace (default: not asked). The model is never shown it. "
                                  "A run needs a preflight with the same value")
        command.add_argument("--reasoning-effort", choices=EFFORTS, default=REASONING,
                             help=f"reasoning effort the request asks for (default {REASONING}). "
                                  "A run needs a preflight with the same value")
        command.add_argument("--objective", choices=FARM_AIMS, default=RECORDED_FARM_AIM, dest="farm_aim",
                             help="which sentence on what the farm is for the objective carries "
                                  f"(default {RECORDED_FARM_AIM}, the wording through December 9, 2026). "
                                  "A run needs a preflight with the same value")
        command.add_argument("--input-list", action="store_true",
                             help=f"let the model send up to {pilot.INPUT_LIST_LIMIT} inputs in one reply, carried "
                                  "out in order until something unexpected happens (default: one input a "
                                  "reply). A run needs a preflight with the same value")
    args = parser.parse_args(argv)
    features = resolve_memory(args, parser, grid_default=True)
    try:
        if args.command == "check":
            print(json.dumps(check(None if args.preflight is None else args.preflight.resolve(),
                                   mode=args.mode, features=features, move_radius=args.move_radius,
                                   reasoning_summary=args.reasoning_summary,
                                   reasoning_effort=args.reasoning_effort, farm_aim=args.farm_aim,
                                   input_list=args.input_list), indent=2))
            return 0
        if sys.platform != "darwin":
            parser.error("The game launch supports macOS only.")
        if args.command == "preflight":
            passed = run_preflight(args.output.resolve(), mode=args.mode, features=features,
                                   move_radius=args.move_radius, reasoning_summary=args.reasoning_summary,
                                   reasoning_effort=args.reasoning_effort, farm_aim=args.farm_aim,
                                   input_list=args.input_list)
            print(f"Preflight {'passed' if passed else 'FAILED'}. Evidence: {args.output.resolve()}")
            return 0 if passed else 1
        outcome = run_episode(args.output.resolve(), args.preflight.resolve(), args.ceiling_usd, mode=args.mode,
                              features=features, move_radius=args.move_radius,
                              reasoning_summary=args.reasoning_summary,
                              reasoning_effort=args.reasoning_effort, farm_aim=args.farm_aim,
                              input_list=args.input_list,
                              carry_in=None if args.carry_in is None else args.carry_in.resolve())
    except (TrialError, FileExistsError) as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 1
    print(f"Episode {outcome}. Evidence: {args.output.resolve()}")
    return 0 if outcome in ("completed", "budget_exhausted") else 1


if __name__ == "__main__":
    raise SystemExit(main())
