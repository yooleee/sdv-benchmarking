"""Plant and water one parsnip through a running StarDojo mod on a fresh spring farm."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import sys
import time

# Import the standalone client. Importing StarDojo.env also loads its Gym dependencies.
sys.path.insert(0, str(Path(__file__).resolve().parent / "StarDojo" / "env"))
from actions import ActionProxy

from common import TrialError

RIGHT = 1
PARSNIP_SEED_ID = "472"
HOE_DIRT = "StardewValley.TerrainFeatures.HoeDirt"


def annotate_io_error(error, service, operation, stage, started, timeout, **evidence):
    """Attach safe transport facts to an exception without changing its original type.

    started is a monotonic operation start; timeout is the configured limit for the
    failing stage. Callers supply only counters and status labels as evidence.
    The occurrence time allows correlation with SMAPI even if clock cleanup is slow.
    """
    error.transport_details = {
        "utc": datetime.now(timezone.utc).isoformat(), "service": service,
        "operation": operation, "stage": stage, "elapsed_s": round(time.monotonic() - started, 4),
        "timeout_s": timeout, **evidence,
    }


class GameClient(ActionProxy):
    """Keep StarDojo's action methods, but propagate socket errors to the trial."""

    def _post_message(self, message, print_message=True, *, receive_timeout=30):
        """Send one upstream command and return its text reply, including large observations.

        StarDojo's default transport can swallow a disconnect or return a partial reply.
        Require the mod's terminator and never replay an action after a lost reply.
        receive_timeout is how many seconds to wait for the whole reply. Thirty suits a
        command the mod answers at once. A command that the mod answers only when the
        game has finished something, such as a walk, passes its own.
        """
        started = time.monotonic()
        stage, timeout = "connect", 5
        reply = bytearray()
        try:
            with socket.create_connection(("127.0.0.1", self.port), timeout=timeout) as conn:
                stage = "send"
                conn.sendall(message.encode("ascii"))
                stage, timeout = "receive", receive_timeout
                deadline = time.monotonic() + timeout
                while not reply.endswith(b"<EOF>"):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("StarDojo reply deadline expired.")
                    conn.settimeout(remaining)
                    chunk = conn.recv(65536)
                    if not chunk:
                        raise ConnectionError("StarDojo closed the connection before the terminator.")
                    reply.extend(chunk)
        except OSError as exc:
            annotate_io_error(exc, "StarDojo", message.partition("%")[0], stage, started, timeout,
                              reply_bytes=len(reply), command_outcome="not_sent" if stage == "connect" else "unknown")
            raise
        return reply[:-5].decode("ascii")


def observe(client):
    """Return parsed game state for the active farm, or explain why it cannot be used."""
    state = json.loads(client.observe())
    if state["Player"]["Location"] != "Farm" or state["CurrentMenuData"]["type"] != "No Menu":
        raise TrialError("Stand outside on the farm and close any open menu.")
    if state["GameState"]["Season"] != "spring" or state["GameState"]["Weather"] != "Sunny":
        raise TrialError("Use a dry spring day so the script can verify watering.")
    return state


def target_state(state, target, *, allow_other_crop=False):
    """Read the terrain and crop on one absolute tile so neighboring crops cannot score.

    Given a raw observation and (x, y) target, return its tile record and a description
    of its crop. A missing observation is an error, distinct from a visible empty tile.
    """
    x, y = target
    farmer = state["Player"]["Position"]
    if (farmer["X"], farmer["Y"]) != (x - 1, y):
        raise TrialError("The farmer moved. Keep the farmer still during the trial.")
    tile = next((t for t in state["SurroundingsData"] if t["position"] == [x, y]), None)
    if tile is None:
        raise TrialError(f"Target {target} is missing from the local map.")
    for crop in state["Crops"]:
        pos = crop["position"]
        if isinstance(pos, str):
            # The macOS mod serializes a crop's Vector2 as "x, y".
            x_text, y_text = pos.split(",")
            crop_tile = (int(x_text), int(y_text))
        else:
            crop_tile = (pos["X"], pos["Y"])
        if crop_tile == target:
            if crop["id"] != PARSNIP_SEED_ID:
                if allow_other_crop:
                    return tile, "other crop"
                raise TrialError(f"Target {target} contains another crop (seed {crop['id']}).")
            if type(crop["isWatered"]) is not bool:
                raise TrialError(f"Watering status is unknown at {target}.")
            return tile, "watered parsnip" if crop["isWatered"] else "dry parsnip"
    if tile["crop_at_tile"] is not None:
        raise TrialError(f"The mod's tile and crop records disagree at {target}.")
    return tile, "no crop"


def starting_target(state, required_items):
    """Return the bare diggable tile right of the farmer for a parsnip trial.

    Args:
        state: Farm observation already validated by observe.
        required_items: Inventory names needed for the requested trial.
    Returns:
        Absolute (x, y) coordinates, shared by the scripted and model scorers.
    Why:
        Starting from bare soil prevents an existing crop from earning credit.
    """
    player = state["Player"]
    pos = player["Position"]
    target = (pos["X"] + 1, pos["Y"])
    tile, crop = target_state(state, target)
    blockers = ("terrain_at_tile", "object_at_tile", "building_info", "debris_at_tile",
                "furniture_at_tile", "npc_info", "exit_info")
    if crop != "no crop" or any(tile[field] for field in blockers):
        raise TrialError(f"Target {target} is occupied or already tilled. Choose bare soil.")
    properties = [entry.strip() for entry in tile["tile_properties"].split(";")]
    if "Diggable: True" not in properties:
        raise TrialError(f"Target {target} is not marked diggable. Choose another tile.")
    if any(t["building_info"] == "Shipping Bin" for t in state["SurroundingsData"]):
        # StarDojo can ship the selected seed stack when interacting beside the bin.
        raise TrialError("Move farther from the shipping bin before planting.")

    inventory = [item["Name"] for item in player["Inventory"]]
    for name in required_items:
        if name not in inventory:
            raise TrialError(f"Missing {name} in inventory.")
    return target


def run_trial(client, stop_after_planting=False, *, wait_seconds=8.0):
    """Perform one trial and return whether the newly planted target parsnip is watered.

    client supplies StarDojo actions and observations. stop_after_planting runs the
    negative control. wait_seconds bounds polling after each action, allowing the
    game animation to finish. An unverifiable step raises TrialError.
    """
    state = observe(client)
    steps = [("Hoe", client.use, "tilled soil"), ("Parsnip Seeds", client.interact, "dry parsnip")]
    if not stop_after_planting:
        steps.append(("Watering Can", client.use, "watered parsnip"))
    target = starting_target(state, [name for name, _, _ in steps])
    inventory = [item["Name"] for item in state["Player"]["Inventory"]]
    print(f"Target {target}: bare diggable soil.", flush=True)

    for name, action, expected in steps:
        slot = inventory.index(name)
        client.choose_item(slot)
        state = observe(client)
        target_state(state, target)
        selected = state["Player"]["CurrentInventory"]
        if selected["Index"] != slot or selected["CurrentItem"] != name:
            raise TrialError(f"Could not verify selection of {name} in slot {slot}.")
        action(RIGHT)
        deadline = time.monotonic() + wait_seconds
        while True:
            tile, crop = target_state(observe(client), target)
            observed = crop
            if crop == "no crop" and tile["terrain_at_tile"] == HOE_DIRT:
                observed = "tilled soil"
            if observed == expected:
                print(f"Target {target}: {observed}.", flush=True)
                break
            if time.monotonic() >= deadline:
                raise TrialError(f"After using {name}, expected {expected} at {target}; saw {observed}.")
            time.sleep(0.2)
    return crop == "watered parsnip"


def main():
    """Run the CLI, returning zero when the requested trial produced its expected result."""
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Stand left of bare diggable soil, away from the shipping bin, on a dry spring day. "
        "Bring starter tools, parsnip seeds, and water in the can. Close all menus."
    ))
    parser.add_argument("--stop-after-planting", action="store_true",
                        help="verify the planted crop is still dry and stop before watering")
    parser.add_argument("--port", type=int, default=10783, help="local mod port (default: 10783)")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    try:
        complete = run_trial(GameClient(args.port), args.stop_after_planting)
    except OSError as exc:
        print(f"INCONCLUSIVE: StarDojo on port {args.port}: {exc}. "
              "Check that SMAPI loaded the mod and the farm is open.", file=sys.stderr)
        return 2
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"INCONCLUSIVE: unexpected StarDojo observation ({exc}). Check the SMAPI log.",
              file=sys.stderr)
        return 2
    except TrialError as exc:
        print(f"Trial stopped: {exc}", file=sys.stderr)
        return 1
    print(f"Task complete: {str(complete).lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
