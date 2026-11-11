"""Verify Luna's water counter at a pond bank beside a dry crop, using only game controls."""

import argparse
import json
import sys

from parsnip import TrialError
from pilot import DIRECTIONS, PilotClient, observe, settle

OFFSETS = {"up": (0, -1), "right": (1, 0), "down": (0, 1), "left": (-1, 0)}


def check_water(client, pond, crop, report=print):
    """Check empty, refill, and single-use observations from one stationary farmer.

    client is the pilot's game client. pond and crop are directions to adjacent
    tiles. report receives JSON evidence from the same projection used in model
    requests. Return the three measured levels. A missing field or an unexpected
    crop state fails the check, even if the tool animation appeared successful.
    """
    state = observe(client)
    if pond == crop or state["location"] != "Farm" or state["menu"]["type"] != "No Menu":
        raise TrialError("Start outside with menus closed, between a water source and a dry crop.")
    position = state["position"]
    dx, dy = OFFSETS[crop]
    target = [position[0] + dx, position[1] + dy]
    cans = [i for i in state["inventory"] if i["name"] == "Watering Can"]
    if len(cans) != 1:
        raise TrialError("Expected one watering can in inventory.")
    slot = cans[0]["slot"]

    def measure(stage, world, expected_wet):
        """Read the original slot and crop from a settled pilot observation."""
        item = world["inventory"][slot]
        tile = next((t for t in world["tiles"] if t["position"] == target), {})
        if (world["location"] != "Farm" or world["position"] != position
                or world["day"] != state["day"] or world["menu"]["type"] != "No Menu"):
            raise TrialError("The test position, date, or menu changed.")
        if item["name"] != "Watering Can" or type(item.get("water_left")) is not int:
            raise TrialError("WaterLeft unavailable in the original slot. Check the installed mod.")
        report(json.dumps({"stage": stage, "day": world["day"], "position": position,
                           "inventory_slot": item, "crop_tile": tile}))
        if not tile.get("crop") or tile.get("watered") is not expected_wet:
            raise TrialError(f"{stage}: expected crop watered={expected_wet} at {target}.")
        return item["water_left"]

    empty = measure("empty", state, False)
    if empty != 0:
        raise TrialError(f"Expected an empty can before refilling, observed {empty}.")
    client.choose_item(slot)
    if observe(client)["selected_slot"] != slot:
        raise TrialError("Watering can selection failed.")
    client.use(DIRECTIONS.index(pond))
    full = measure("refilled", settle(client), False)
    if full <= 0:
        raise TrialError("Refill did not increase the observed water level.")
    client.use(DIRECTIONS.index(crop))
    used = measure("watered_once", settle(client), True)
    if used != full - 1:
        raise TrialError(f"After one use expected {full - 1}, observed {used}.")
    return empty, full, used


def main():
    """Run the live check at a prepared bank and exit nonzero on unverified evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pond", choices=DIRECTIONS, required=True, help="direction to refill")
    parser.add_argument("--crop", choices=DIRECTIONS, required=True, help="direction to the dry crop")
    parser.add_argument("--port", type=int, default=10783)
    args = parser.parse_args()
    try:
        check_water(PilotClient(args.port), args.pond, args.crop)
    except (OSError, ValueError, TrialError) as exc:
        print(f"Water check failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
