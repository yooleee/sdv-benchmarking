"""Script a Spring 1 farmhouse round trip and verify the next playable morning via StarDojo."""

import argparse
import json
import sys
import time

from parsnip import GameClient, TrialError


class OvernightClient(GameClient):
    """Use the mod's absolute pathfinding command without the proxy's adjacent-tile retries."""

    def move_exact(self, tile):
        """Request a path to absolute (x, y). Arrival is checked against a later observation."""
        x, y = tile
        reply = self._post_message(f"move%{x}%{y}")
        if reply.lower() != "true":
            raise TrialError(f"No confirmed path to {tile}: {reply!r}.")


def point(value):
    """Decode a mod tile position from a player Point or a serialized furniture/warp Vector2."""
    if isinstance(value, str):
        x, y = value.split(",")
        return int(x), int(y)
    return value["X"], value["Y"]


def status(state):
    """Return a short description of a raw observation for progress and timeout evidence."""
    game, player = state["GameState"], state["Player"]
    return (f"Y{game['Year']} {game['Season']} {game['DayOfMonth']} {game['Time']:04} "
            f"{player['Location']} {point(player['Position'])} [{state['CurrentMenuData']['type']}]")


def on_day(state, day):
    """Match the full experimental date, including spring and year, across scene changes."""
    game = state["GameState"]
    return (game["Year"], game["Season"], game["DayOfMonth"]) == (1, "spring", day)


def ready_in(state, location, day):
    """Check date, place and menu together so an intermediate frame cannot certify arrival."""
    return (on_day(state, day) and state["Player"]["Location"] == location
            and state["CurrentMenuData"]["type"] == "No Menu")


def wait_for(client, label, matches, timeout, report):
    """Observe until matches(state) is true, or fail with the last state after timeout seconds.

    report receives compact evidence. Polling is read-only so a slow transition never
    causes a door, dialogue choice, or other world-changing command to be replayed.
    """
    deadline = time.monotonic() + timeout
    last_menu = None
    while True:
        state = json.loads(client.observe())
        menu = state["CurrentMenuData"]["type"]
        if matches(state):
            report(f"{label}: {status(state)}")
            return state
        if menu != last_menu:
            report(f"Waiting for {label}: {status(state)}")
            last_menu = menu
        if time.monotonic() >= deadline:
            raise TrialError(f"Timed out waiting for {label}. Last observation: {status(state)}")
        time.sleep(0.25)


def sleep_choice(menu):
    """Return the one-based Yes index for an English sleep prompt; reject unrelated dialogues."""
    question = " ".join(menu.get("dialogues") or []).lower()
    if menu["type"] == "DialogueBox" and "sleep" in question:
        for index, response in enumerate(menu.get("responses") or [], 1):
            if response["responseKey"].lower() == "yes":
                return index
    raise TrialError(f"Expected a sleep dialogue with a Yes option, observed {menu!r}.")


def run_overnight(client, *, timeout=20, report=print):
    """Run the round trip on the currently loaded Year 1 Spring 1 farmhouse morning.

    client provides raw observations, absolute movement and ordinary interaction. timeout
    bounds each transition and report receives evidence. Return the verified Spring 2
    observation only after an actual one-tile movement in the farmhouse.
    """
    def wait(label, condition):
        return wait_for(client, label, condition, timeout, report)

    start = json.loads(client.observe())
    if not ready_in(start, "FarmHouse", 1) or not 600 <= start["GameState"]["Time"] < 1200:
        raise TrialError(f"Start on Spring 1 morning in the farmhouse. Observed {status(start)}.")
    report(f"Start: {status(start)}")
    exits = [point(e["position"]) for e in start["Exits"] if e["target"] == "Farm"]
    if not exits:
        raise TrialError("No exit to the farm in the farmhouse observation.")
    client.move_exact(exits[0])
    outside = wait("Outside", lambda s: ready_in(s, "Farm", 1))

    doors = [point(b["doorPosition"]) for b in outside["Buildings"]
             if b["name"].casefold() == "farmhouse" and b.get("doorPosition")]
    if len(doors) != 1:
        raise TrialError(f"Expected one observed farmhouse front door, found {doors}.")
    x, y = doors[0]
    porch = (x, y + 1)
    if point(outside["Player"]["Position"]) != porch:
        client.move_exact(porch)
        wait("At front door", lambda s: ready_in(s, "Farm", 1) and point(s["Player"]["Position"]) == porch)
    client.interact(0)  # Up from the porch, toward the observed farmhouse door.
    inside = wait("Back indoors", lambda s: ready_in(s, "FarmHouse", 1))

    beds = [point(f["position"]) for f in inside["Furnitures"] if "bed" in f["name"].lower().split()]
    if len(beds) != 1:
        raise TrialError(f"Expected one starter bed, found {beds}.")
    client.move_exact(beds[0])
    prompt = wait("At bed", lambda s: on_day(s, 1) and s["Player"]["Location"] == "FarmHouse"
                  and s["CurrentMenuData"]["type"] == "DialogueBox")
    option = sleep_choice(prompt["CurrentMenuData"])
    # The first selection can finish rendering the question without answering it.
    # Only select a second time if the very same question is still visible at the bed.
    report(f"Confirm sleep (option {option})")
    client.choose_option(option)
    if timeout > 0:
        time.sleep(1.2)
    check = json.loads(client.observe())
    if (on_day(check, 1) and check["Player"]["Location"] == "FarmHouse"
            and point(check["Player"]["Position"]) == point(prompt["Player"]["Position"])
            and check["CurrentMenuData"] == prompt["CurrentMenuData"]):
        report("Sleep question still visible after the first selection; confirming Yes")
        client.choose_option(option)
    woke = wait("Next morning", lambda s: ready_in(s, "FarmHouse", 2)
                and 600 <= s["GameState"]["Time"] < 1200)
    x, y = point(woke["Player"]["Position"])
    step = (x - 1, y)  # The open side of the starter bed.
    client.move_exact(step)
    return wait("Movement verified", lambda s: ready_in(s, "FarmHouse", 2)
                and point(s["Player"]["Position"]) == step)


def main():
    """Run the trial against a local mod and report a nonzero exit on an unverified transition."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=10783)
    parser.add_argument("--load-save", metavar="SAVE_FOLDER",
                        help="reload this existing save from disk before testing; discards unsaved play")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    client = OvernightClient(args.port)
    def report(message):
        print(message, flush=True)
    try:
        if args.load_save:
            client.load_game_record(args.load_save)
            wait_for(client, "Loaded farmhouse", lambda s: on_day(s, 1)
                     and s["Player"]["Location"] == "FarmHouse"
                     and 600 <= s["GameState"]["Time"] < 1200, 30, report)
            # Reloading over a live session can retain its previous menu. The JSON
            # exporter reports a generic GameMenu as "No Menu", blocking pathfinding.
            client.exit_menu()
        run_overnight(client, report=report)
    except (OSError, TrialError, KeyError, TypeError, ValueError) as exc:
        print(f"Overnight trial stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
