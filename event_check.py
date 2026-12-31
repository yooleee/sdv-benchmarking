# =============================================================================
# event_check.py
# -----------------------------------------------------------------------------
# Responsible for: A scripted, no-model live check of what the mod reports while
#                  a game scene (a cutscene) plays, and of how an adopted pet
#                  appears on a tile afterwards.
# Role in project: Evidence for the runner's handling of scenes. On December 12
#                  an episode stopped when the pet adoption scene began, because
#                  the mod refused every observation during a scene. This check
#                  plays that scene on the event build and records each thing the
#                  mod returns. It never calls a model.
# Assumptions: macOS, the event build of the mod (runs/20261212-event-build) in
#              an isolated mods folder, and the preserved Run2 Spring 1 save. The
#              profile and save are backed up first and restored afterwards, as
#              in the December 7 clearing check, whose structure this follows:
#              the game is resumed after launch, TrialGuard bounds the session and
#              checks the state around each action, any failure still writes a
#              result, and a copy of this file is saved with the evidence. The
#              scene starts when the farmer leaves the house on a sunny Friday
#              morning with 1,000g of lifetime earnings (seen on December 13).
# =============================================================================

import argparse
import json
from pathlib import Path
import shutil
import sys
import time
import traceback

from common import TrialError, file_hash, write_json
from comparison_runtime import LocalRuntime, TrialGuard, preserve_profile
import farm_episode
import pilot

PROJECT = Path(__file__).resolve().parent
EVENT_BUILD = PROJECT / "runs/20261212-event-build/event.dll"
EVENT_MODS = PROJECT / "runs/20261212-event-build/mods"
EARNINGS = 1000  # Lifetime earnings the scene is assumed to need.
SCENE_DAY = 5  # Spring 5 is the first Friday. Spring 3, the first Wednesday, always rains.
WATCH_SECONDS = 90  # Longest wait for the next change while a scene plays.
MAX_PRESSES = 60  # Bound on dialogue presses, so a scene that never ends cannot loop forever.
# A dialogue ignores a click for a moment after it opens, and a click on text that is still
# being typed only completes it. A screen therefore counts as stuck only after it has been
# pressed this many times in one scene. Each press follows a paused hold of HOLD_SECONDS.
STUCK_PRESSES = 6
SESSION_SECONDS = 900  # Kill-switch: TrialGuard refuses any step after this long.
HOLD_SECONDS = 2  # How long the game is held paused before a press, as a model's decision holds it.
ANSWERS = {"adopt": ("yes", 1), "decline": ("no", 2)}  # Response key, and the position guessed without one.


def envelope(raw):
    """Reduce one raw observation to the fields that say what the game is showing.

    Args:
        raw: Decoded JSON of one observe_v3 reply.
    Returns:
        Dict with status and, when present, reason, menu, message, dialogues, chats,
        responses and location. Responses keep the mod's own keys and texts.
    Why:
        A scene is a sequence of these states. Comparing the reduced form shows
        when something changed without recording hundreds of identical polls.
    """
    source = raw["Observation"]
    found = {"status": source["status"]}
    if source.get("reason") is not None:
        found["reason"] = source["reason"]
    if source["status"] in ("transition", "unsupported"):
        # An unavailable reply carries only the open menu's type name.
        if source.get("menu") is not None:
            found["menu"] = source["menu"]
        return found
    menu = raw.get("CurrentMenuData") or {}
    found["menu"] = menu.get("type", "No Menu")
    # A character's speech arrives under chats and other text under dialogues or message.
    for key in ("message", "dialogues", "chats", "responses"):
        if menu.get(key):
            found[key] = menu[key]
    found["location"] = source.get("location")
    return found


def watch(read, record, done, *, seconds=WATCH_SECONDS, interval=.5, clock=time.monotonic, delay=time.sleep):
    """Poll the game until a wanted state appears, recording every change on the way.

    Args:
        read: Function returning one decoded raw observation.
        record: Function taking one envelope. It is called once for each change.
        done: Function taking an envelope and returning True when the wait is over.
        seconds: Longest time to wait.
        interval: Pause between polls.
        clock: Time source, injectable for offline tests.
        delay: Waiting function, injectable for offline tests.
    Returns:
        (envelope, raw) of the state that ended the wait, or (None, None) at the deadline.
    Why:
        The runner waits at most 30 seconds for a transition to end and keeps no
        record of what it saw. This check needs the whole sequence and its timing.
    """
    deadline = clock() + seconds
    last = None
    while True:
        raw = read()
        found = envelope(raw)
        if found != last:
            record(found)
            last = found
        if done(found):
            return found, raw
        if clock() >= deadline:
            return None, None
        delay(interval)


def press_for(found, answer):
    """Choose the model action that advances what a scene is showing.

    Args:
        found: Envelope of an open menu.
        answer: "adopt" or "decline", used when the menu asks a question.
    Returns:
        (action name, arguments, note). The note is None unless the choice was a guess.
    Why:
        The check must use only actions the model has. A dialogue is dismissed with
        close_menu and a question answered with choose_option, as elsewhere in play.
        A naming screen that offers its one choice is confirmed with choose_option.
        Any other screen gets close_menu so its reply is on record.
    """
    responses = found.get("responses")
    if found.get("menu") == "DialogueBox" and responses:
        key, position = ANSWERS[answer]
        for index, response in enumerate(responses, 1):
            if str(response.get("responseKey", "")).lower() == key:
                return "choose_option", {"index": index}, None
        # The scene's keys are not known in advance, so fall back to the usual order.
        return "choose_option", {"index": min(position, len(responses))}, "no yes or no key, chosen by position"
    if found.get("menu") == "NamingMenu" and responses:
        # The naming build reports one choice, to keep the suggested name. An earlier
        # build reports no choice, and the screen then gets close_menu like any other.
        return "choose_option", {"index": 1}, None
    return "close_menu", {}, None


def bed_offset(world):
    """Return the move that takes the farmer onto the bed tile, which asks about sleep.

    Args:
        world: Projected Viewport observation of the farmhouse.
    Returns:
        {"dx", "dy"} from the farmer to the bed.
    Why:
        The farmer wakes beside the bed, so each night is one move and one answer.
    """
    # The bed covers six tiles labelled furniture. Only the one also labelled
    # furniture_target asks about sleep: the first run on December 13 walked to another.
    bed = next(tile["position"] for tile in world["tiles"] if tile.get("furniture_target") == "Bed")
    return {"dx": bed[0] - world["position"][0], "dy": bed[1] - world["position"][1]}


def exit_offset(world):
    """Return the move onto the farmhouse door, as the model made it on December 12.

    Args:
        world: Projected Viewport observation of the farmhouse.
    Returns:
        (dx, dy) from the farmer to the listed exit tile.
    """
    door = next(tile["position"] for tile in world["tiles"] if tile.get("exit"))
    return door[0] - world["position"][0], door[1] - world["position"][1]


def play_scene(read, hold, press, record, answer, *, seconds=WATCH_SECONDS, clock=time.monotonic,
               delay=time.sleep):
    """Press through a scene that has just been triggered, until ordinary play returns.

    Args:
        read: Function returning one decoded raw observation.
        hold: Function taking the envelope of an open screen. It holds the game paused
            as a decision would and returns a note on whether the screen kept still.
        press: Function taking (action name, arguments, raw observation). It carries the
            action out as the runner would and returns a note on what happened.
        record: Function taking one envelope, called once for each change seen.
        answer: "adopt" or "decline", used at the scene's question.
        seconds: Longest wait for a scene to begin, or for its next screen.
        clock: Time source, injectable for offline tests.
        delay: Waiting function, injectable for offline tests.
    Returns:
        List of presses, each {menu, text, action, args, hold, outcome}.
    Why:
        The order of steps is the part most likely to be wrong, and three launches on
        December 13 each stopped on such a mistake. With the game behind four functions
        the whole loop runs offline against a scripted scene before any launch.
    """
    shown = []

    def changed(found):
        # Each wait starts afresh, so it reports the screen the last one ended on again.
        if shown[-1:] != [found]:
            shown.append(found)
            record(found)

    def wait_for(done):
        return watch(read, changed, done, seconds=seconds, clock=clock, delay=delay)

    found, _ = wait_for(lambda state: state.get("reason") == "event_in_progress" or state["status"] == "menu")
    if found is None:
        raise TrialError(f"No scene began within {seconds} seconds of leaving the house.")
    presses, pressed = [], {}
    while len(presses) < MAX_PRESSES:
        found, raw = wait_for(lambda state: state["status"] in ("menu", "ready"))
        if found is None:
            raise TrialError(f"The scene showed nothing to press for {seconds} seconds.")
        if found["status"] == "ready":
            return presses
        # Counted for each screen across the scene, not in a row. On December 13 the naming
        # screen and the question before it alternated, which a count of repeats in a row
        # never saw, and the check ran on to its press limit.
        screen = json.dumps(found, sort_keys=True)
        if pressed.get(screen, 0) == STUCK_PRESSES:
            raise TrialError(f"The same screen was pressed {STUCK_PRESSES} times and came back: {found!r}.")
        pressed[screen] = pressed.get(screen, 0) + 1
        name, args, guess = press_for(found, answer)
        entry = {"menu": found["menu"], "action": name, "args": args,
                 "text": {key: found[key] for key in ("message", "dialogues", "chats") if key in found},
                 **({"note": guess} if guess else {})}
        # A model's decision holds the game paused before its action is sent.
        entry["hold"] = hold(found)
        entry["outcome"] = press(name, args, raw)
        presses.append(entry)
    raise TrialError(f"The scene had not ended after {MAX_PRESSES} presses.")


class EventCheck:
    """Play the pet adoption scene once and record what the mod and the runner do with it."""

    def __init__(self, client, guard, focus, output):
        """
        Args:
            client: Viewport PilotClient on the launched game.
            guard: TrialGuard checking the deadline, focus and state around an action.
            focus: Function that raises unless the game is in the foreground.
            output: Evidence directory. Records are appended to output/checks.jsonl.
        """
        self.client, self.guard, self.focus = client, guard, focus
        self.log = output / "checks.jsonl"
        self.results = {}

    def record(self, step, **evidence):
        """Append one evidence record. Every step is kept, including failures."""
        with self.log.open("a", encoding="utf-8") as stream:
            print(json.dumps({"utc": time.time(), "step": step, **evidence}), file=stream, flush=True)

    def read(self):
        """Return one decoded raw Viewport observation, after confirming the game has focus."""
        self.focus()
        return json.loads(self.client.observe())

    def step(self, label, name, args, world):
        """Carry out one action exactly as an episode would, stopping on any refusal.

        Args:
            label: Name of the calling step, kept on the record and in the guard's phase.
            name: Runner action name.
            args: The action's own arguments.
            world: The observation the action is chosen on.
        Returns:
            The observation afterwards.
        Why:
            Outside the scene nothing unusual is expected, so the runner's validation
            and the guard apply in full and a failure of either ends the check.
        """
        try:
            name, checked, _, _ = pilot.validate(farm_episode.proposal(name, args), world,
                                                 allowed_areas=farm_episode.AREAS, move_radius=pilot.MOVE_TO_VIEW)
        except ValueError as exc:
            raise TrialError(f"{label}: {name} {args} was rejected: {exc}") from None
        self.guard(world, f"before_{label}")
        after, details = pilot.dispatch(self.client, name, checked, world, time.sleep)
        self.record("action", label=label, action=name, args=checked, effects=pilot.changes(world, after),
                    details=details)
        self.guard(after, f"after_{label}")
        return after

    def earnings(self):
        """Set lifetime earnings with the event build's check-only command."""
        self.focus()
        reply = self.client._post_message(f"set_total_money_earned%{EARNINGS}")
        self.record("earnings", reply=reply)
        if reply != str(EARNINGS):
            raise TrialError(f"Lifetime earnings were not set: {reply!r}.")
        self.results["earnings_set"] = EARNINGS

    def nights(self):
        """Sleep through the bed until Friday, Spring 5, with the episode's own actions."""
        world, _ = pilot.settle_camera(self.client, pilot.settle(self.client))
        while world["day"] < SCENE_DAY:
            asked = self.step("night", "move", bed_offset(world), world)
            world = self.step("night", "choose_option", {"index": pilot.sleep_choice(asked["menu"])}, asked)
        self.record("morning", day=world["day"], time=world["time"], weather=world["weather"],
                    location=world["location"], position=world["position"])
        if world["day"] != SCENE_DAY:
            raise TrialError(f"Expected Spring {SCENE_DAY}, reached Spring {world['day']}.")
        self.results["morning"] = {"day": world["day"], "weather": world["weather"]}
        return world

    def hold(self, found):
        """Hold the game paused as a decision does, and note whether the screen kept still.

        Args:
            found: Envelope of the screen about to be pressed.
        Returns:
            {"unchanged": bool, "after": the envelope seen at the end of the hold if it differs}.
        Why:
            In play the game is paused while the model thinks. What the model was shown
            must still be true when its action arrives, or the guard stops the episode.
            The first three launches never paused, so they could not show this.
        """
        self.client.pause_game()
        try:
            time.sleep(HOLD_SECONDS)
            after = envelope(self.read())
        finally:
            self.client.resume_game()
        note = {"unchanged": after == found, **({} if after == found else {"after": after})}
        # Written at once: a run that fails later must still show what each hold found.
        self.record("hold", menu=found.get("menu"), **note)
        return note

    def press(self, name, args, raw):
        """Carry out one press inside the scene. See attempt, which this wraps for play_scene."""
        return self.attempt(name, args, pilot.view(raw))

    def attempt(self, name, args, world):
        """Carry out one action around the scene through the runner's path, noting each refusal.

        Args:
            name: Runner action name: move for the door, close_menu or choose_option after it.
            args: The action's own arguments.
            world: The projected observation the action is chosen on.
        Returns:
            Note with the action's effects and details, and any of: rejected (the runner's
            validation refused it, so nothing was sent), guard_before, guard_after and
            pilot_error (each the message of a check that would have stopped an episode).
        Why:
            Inside a scene a refusal by the runner is a finding, not a reason to stop.
            Only a validation refusal prevents the press, as it would for a model.
        """
        note = {}
        try:
            # The move reach is the one the two-aim episodes use, so the door can be named.
            name, checked, _, _ = pilot.validate(farm_episode.proposal(name, args), world,
                                                 allowed_areas=farm_episode.AREAS, move_radius=pilot.MOVE_TO_VIEW)
        except ValueError as exc:
            note["rejected"] = str(exc)
            self.record("press", action=name, args=args, **note)
            return note

        def guarded(phase, state):
            try:
                self.guard(state, phase)
            except TrialError as exc:
                note[phase] = {"error": str(exc), **({"state_mismatch": exc.state_mismatch}
                                                     if hasattr(exc, "state_mismatch") else {})}

        guarded("guard_before", world)
        try:
            after, details = pilot.dispatch(self.client, name, checked, world, time.sleep)
            note.update(effects=pilot.changes(world, after), details=details)
            guarded("guard_after", after)
        except TrialError as exc:
            note["pilot_error"] = str(exc)
        self.record("press", action=name, args=checked, **note)
        return note

    def scene(self, world, answer):
        """Leave the house and press through the scene, recording all that is reported.

        Args:
            world: Settled farmhouse observation on the scene's morning.
            answer: "adopt" or "decline", used at the scene's question.
        Why:
            The move through the door goes through the runner's own path, as every press
            does, so the check meets the scene's first seconds as an episode would. Until
            the run of December 13 showed the mod's waits to be under five seconds, the
            move was sent raw, because the runner's wait gives up after 30.
        """
        dx, dy = exit_offset(world)
        started, seen = time.monotonic(), []
        leave = self.attempt("move", {"dx": dx, "dy": dy}, world)
        self.record("leave", dx=dx, dy=dy, seconds=round(time.monotonic() - started, 1),
                    **{key: leave[key] for key in leave if key != "effects"})
        self.results["leave"] = {key: leave[key] for key in leave if key != "effects"}

        def note(found):
            seen.append(found)
            self.record("seen", after_s=round(time.monotonic() - started, 1), **found)

        presses = play_scene(self.read, self.hold, self.press, note, answer)
        self.results["scene"] = {"seconds": round(time.monotonic() - started, 1), "states_seen": len(seen),
                                 "waits_seen": sum(s["status"] == "transition" for s in seen), "presses": presses}

    def pet(self):
        """Record how a pet appears in the observation and what a move onto its tile does."""
        world, _ = pilot.settle_camera(self.client, pilot.settle(self.client))
        people = [tile for tile in world["tiles"] if tile.get("person")]
        self.record("after_scene", location=world["location"], position=world["position"], people=people)
        self.results["after_scene"] = {"location": world["location"], "position": world["position"],
                                       "people_listed": people}
        if not people:
            return
        target = people[0]["position"]
        offset = {"dx": target[0] - world["position"][0], "dy": target[1] - world["position"][1]}
        after = self.step("pet", "move", offset, world)
        self.results["move_onto_pet"] = {"asked": target, "ended": after["position"],
                                         "people_after": [t for t in after["tiles"] if t.get("person")]}

    def run_steps(self, answer):
        """Run the steps in order. Each depends on the one before, so the first failure ends the check."""
        self.earnings()
        self.scene(self.nights(), answer)
        self.pet()


def run(output, runtime, answer):
    """Run the check once on a restored save, then restore the profile and save the result.

    Args:
        output: New evidence directory (must not exist).
        runtime: LocalRuntime owning the isolated game launch.
        answer: "adopt" or "decline".
    Returns:
        Dict of results, also written to output/result.json.
    Why:
        One owned launch keeps the game log, the recorded states and the restoration
        evidence together. The profile is restored even when a step fails, and any
        failure still writes a result with its traceback, since a failure is evidence.
    """
    runtime.require_stopped()
    output.mkdir(parents=True, exist_ok=False)
    # This file changed between launches on December 13, so each launch keeps its own copy.
    shutil.copy2(Path(__file__).resolve(), output / "event_check.py")
    write_json(output / "setup.json", {"answer": answer, "mods": str(runtime.mods), "build": str(runtime.build),
                                       "mod_dll_sha256": file_hash(runtime.build), "earnings": EARNINGS,
                                       "scene_day": SCENE_DAY, "hold_seconds": HOLD_SECONDS})
    check, error, trace = None, None, None
    with preserve_profile(runtime.profile, output / "original-state", require_stopped=runtime.require_stopped):
        try:
            client = runtime.start("viewport")  # Also installs the Spring 1 save copy.
            # The launch leaves the game paused for a model's first decision. The mod holds
            # every command except observation until the game runs, so a paused game made
            # the first command time out on December 13.
            client.resume_game()
            guard = TrialGuard(client, runtime.check_focus, seconds=SESSION_SECONDS)
            check = EventCheck(client, guard, runtime.check_focus, output)
            check.run_steps(answer)
        except Exception as exc:  # Any failure is evidence here, and the result must still be written.
            error = f"{type(exc).__name__}: {exc}"
            trace = traceback.format_exc()
            if check is not None:
                check.record("failure", error=error)
        finally:
            runtime.stop()
    result = {"answer": answer, "results": check.results if check else {}, "stopped_on": error,
              "traceback": trace, "model_calls": 0}
    write_json(output / "result.json", result)
    return result


def main(argv=None):
    """Run the no-model scene check against a freshly launched isolated game."""
    parser = argparse.ArgumentParser(description="Scripted scene check. No model call.")
    parser.add_argument("output", type=Path, help="new evidence directory under runs/, which must not exist")
    parser.add_argument("--answer", choices=sorted(ANSWERS), required=True, help="reply to the scene's question")
    parser.add_argument("--mods", type=Path, default=EVENT_MODS, help="isolated SMAPI mods folder holding the event build")
    parser.add_argument("--build", type=Path, default=EVENT_BUILD, help="DLL the mods folder must match")
    args = parser.parse_args(argv)
    if sys.platform != "darwin":
        parser.error("The isolated launch currently supports macOS only.")
    runtime = LocalRuntime(farm_episode.GAME_ROOT, farm_episode.PROFILE, args.output.resolve(),
                           mods=args.mods.resolve(), build=args.build.resolve())
    result = run(args.output.resolve(), runtime, args.answer)
    print(json.dumps({k: v for k, v in result.items() if k != "traceback"}, indent=2))
    return 0 if result["stopped_on"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
