# =============================================================================
# mechanics_check.py
# -----------------------------------------------------------------------------
# Responsible for: Scripted, no-model live checks of three mechanics the player
#                  guidance does not yet describe: buying at a shop counter,
#                  shipping a held item, and recognizing water tiles.
# Role in project: Stage 1 of the mechanics-guidance plan. Its evidence decides
#                  whether config/stardew_valley.yaml may state how counters,
#                  shipping and refill water work. It never calls a model.
# Assumptions: macOS, the reviewed isolated mod build used by the observation
#              comparison, and the preserved Run2 Spring 1 save. The profile and
#              save are backed up first and restored byte for byte afterwards.
#              Debug warps and set_time position fixtures only. They bypass
#              walking, doors and NPC schedules, so these checks do not show
#              that a shop is staffed or reachable during ordinary play.
# =============================================================================

import argparse
import json
from pathlib import Path
import sys
import time

from comparison_runtime import REVIEWED_MODS, LocalRuntime, preserve_profile
from parsnip import TrialError
import pilot
from prompt_comparison import write_json

SEED_SHOP_DOOR_TILE = (6, 29)  # Arrival tile after entering from Town (Nov 17 YAML turn 579).
COUNTER_LABEL = "SeedShop Counter"
POND_STAND = (70, 27)  # The water check refilled the can from this tile on November 11.
SHOP_ITEM = "Parsnip Seeds"


def counter_listed(world, label=COUNTER_LABEL):
    """Return the positions of tiles carrying the shop counter label in one projected world.

    Args:
        world: Observation returned by pilot.view.
        label: Furniture label the mod assigns to the counter tile.
    Returns:
        Sorted list of [x, y] positions, empty when the counter is not listed.
    Why:
        The Nov 17 failure was a counter that never entered the observation. This
        answers "could the model have seen it here?" for each observation mode.
    """
    return sorted(tile["position"] for tile in world["tiles"] if tile.get("furniture") == label)


def water_positions(world):
    """Return the positions marked water: true in one projected world.

    Args:
        world: Observation returned by pilot.view.
    Returns:
        Sorted list of [x, y] positions.
    Why:
        Confirms the new projection on real game data, not only on the unit-test fixture.
    """
    return sorted(tile["position"] for tile in world["tiles"] if tile.get("water") is True)


def bin_standing_tile(world):
    """Choose the open tile directly below the leftmost observed Shipping Bin tile.

    Args:
        world: Farm observation that includes the bin.
    Returns:
        (x, y) to stand on, facing up toward the bin.
    Raises:
        TrialError: if no bin tile is listed or the tile below it is not open.
    Why:
        The mod's shipping shortcut measures distance from the bin's starter location,
        which is its leftmost tile. Deriving the tile from the observation avoids
        hard-coding this save's coordinates.
    """
    bins = [tile["position"] for tile in world["tiles"] if tile.get("building") == "Shipping Bin"]
    if not bins:
        raise TrialError("No Shipping Bin tile is listed in this observation.")
    x, y = min(bins)
    below = next((t for t in world["tiles"] if t["position"] == [x, y + 1]), None)
    if below is None or below.get("static_passable") is not True:
        raise TrialError("The tile below the bin is not listed as open.")
    return x, y + 1


def stack(world, name):
    """Return (slot, quantity) for the first inventory slot holding name, or (None, 0).

    Args:
        world: Projected observation.
        name: Item name as reported in inventory.
    Returns:
        Tuple of the zero-based slot index (or None) and its quantity.
    Why:
        Purchases and shipping are verified by inventory changes, not by the reply alone.
    """
    for item in world["inventory"]:
        if item["name"] == name:
            return item["slot"], item["quantity"]
    return None, 0


def purchase_effect(before, after, listing):
    """Compare money and the purchased stack with the shop's listed price.

    Args:
        before: Observation with the ShopMenu open, before choose_option.
        after: Observation after choose_option.
        listing: The shopMenuData entry that was chosen ({"name", "price"}).
    Returns:
        Dict with the money change, item gain, and whether the charge equals the listed price.
    Why:
        The mod reports Object.salePrice() as the price. This tests whether that is the
        amount actually charged, which the guidance would otherwise imply.
    """
    spent = before["money"] - after["money"]
    gained = stack(after, listing["name"])[1] - stack(before, listing["name"])[1]
    return {"money_spent": spent, "items_gained": gained, "listed_price": listing["price"],
            "charged_listed_price": spent == listing["price"] and gained == 1}


class Checks:
    """Run each check on the live game and append its evidence to one JSONL file."""

    def __init__(self, client, viewport_client, runtime, output):
        self.client, self.viewport, self.runtime = client, viewport_client, runtime
        self.log = output / "checks.jsonl"
        self.results = {}
        self.effects, self.details = {}, {}

    def record(self, step, **evidence):
        """Append one evidence record. Every step is kept, including failures."""
        with self.log.open("a", encoding="utf-8") as stream:
            print(json.dumps({"utc": time.time(), "step": step, **evidence}), file=stream, flush=True)

    def command(self, message):
        """Send one fixture message to the mod, then return a settled radius3 observation."""
        self.runtime.check_focus()
        reply = self.client._post_message(message)
        world = pilot.observe_ready(self.client)
        self.record("fixture", message=message, reply=reply, location=world["location"],
                    position=world["position"], time=world["time"])
        return world

    def act(self, name, args, before):
        """Execute one action through the pilot's own dispatch and record what the model would see.

        Effects are built as in pilot.run_agent, including the target report for use and
        interact. The latest effects and details stay available for the step's result.
        """
        self.runtime.check_focus()
        after, details = pilot.dispatch(self.client, name, args, before, time.sleep)
        effects = pilot.changes(before, after)
        if name in ("use", "interact"):
            effects = pilot.describe_target(effects, before, after, args["direction"])
        self.effects, self.details = effects, details
        self.record("action", action=name, args=args, effects=effects, details=details)
        return after

    def water(self):
        """Check that real pond tiles carry Water in raw properties and water: true when projected."""
        world = self.command(f"warp%Farm%{POND_STAND[0]}%{POND_STAND[1]}")
        x, y = world["position"]
        # Read the same raw observation the projection uses. The get_tile_info endpoint
        # builds a separate record without tile_properties, so it cannot show Water.
        surroundings = {tuple(tile["position"]): tile.get("tile_properties")
                        for tile in json.loads(self.client.observe())["SurroundingsData"]}
        raw = {f"{x + dx},{y + dy}": surroundings.get((x + dx, y + dy))
               for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0))}
        projected = water_positions(world)
        self.record("water", raw_neighbour_properties=raw, projected_water=projected)
        self.results["water"] = {"raw_has_water": any("Water" in (v or "") for v in raw.values()),
                                 "projected_water_tiles": len(projected)}

    def shop(self):
        """Check counter visibility per mode, opening the shop by interacting, and one purchase."""
        self.command("set_time%1000")
        entry = self.command(f"warp%SeedShop%{SEED_SHOP_DOOR_TILE[0]}%{SEED_SHOP_DOOR_TILE[1]}")
        seen = {"radius3": counter_listed(entry),
                "viewport": counter_listed(pilot.observe_ready(self.viewport))}
        self.record("counter_on_entry", listed=seen)
        before = self.command("warp_shop%pierre")  # Farmer at (4,19), Pierre behind the counter.
        self.record("counter_at_front", listed=counter_listed(before), facing=before["facing"])
        # Aim away from the counter first: the result must say nothing changed and name the tile.
        before = self.act("interact", {"direction": "down"}, before)
        misaimed = {"target": self.effects.get("target"),
                    "no_observed_change": self.effects.get("no_observed_change", False),
                    "action_result": self.details.get("action_result")}
        opened = self.act("interact", {"direction": "up"}, before)
        menu = opened["menu"]
        result = {"counter_on_entry": seen, "misaimed_interact": misaimed, "menu_after_interact": menu["type"]}
        if menu["type"] == "ShopMenu":
            names = [entry["name"] for entry in menu.get("shopMenuData", [])]
            self.record("shop_listing", items=menu.get("shopMenuData"))
            if SHOP_ITEM in names:
                index = names.index(SHOP_ITEM) + 1  # choose_option is one-based.
                bought = self.act("choose_option", {"index": index}, opened)
                result["purchase"] = purchase_effect(opened, bought, menu["shopMenuData"][index - 1])
                opened = bought
            self.act("close_menu", {}, opened)
        self.results["shop"] = result

    def shipping(self):
        """Check shipping a held stack near the bin, then interacting there with an empty hand."""
        world = self.command("warp%Farm%71%16")
        x, y = bin_standing_tile(world)
        if [x, y] != world["position"]:
            world = self.command(f"warp%Farm%{x}%{y}")
        slot, quantity = stack(world, SHOP_ITEM)
        result = {"stand": [x, y]}
        if slot is None:
            result["held_stack"] = "not tested: no purchased seeds in inventory"
        else:
            held = self.act("choose_item", {"slot_index": slot}, world)
            shipped = self.act("interact", {"direction": "up"}, held)
            result["held_stack"] = {"quantity_before": quantity, "quantity_after": stack(shipped, SHOP_ITEM)[1],
                                    "money_change": shipped["money"] - held["money"],
                                    "menu_after": shipped["menu"]["type"],
                                    "action_result": self.details.get("action_result")}
            world = shipped
            if shipped["menu"]["type"] != "No Menu":
                world = self.act("close_menu", {}, shipped)
        empty = next((item["slot"] for item in world["inventory"] if not item["name"]), None)
        if empty is None:
            result["empty_hand"] = "not tested: every inventory slot holds an item"
        else:
            bare = self.act("choose_item", {"slot_index": empty}, world)
            after = self.act("interact", {"direction": "up"}, bare)
            result["empty_hand"] = {"menu_after": after["menu"]["type"], "effects": self.effects,
                                    "action_result": self.details.get("action_result")}
            if after["menu"]["type"] != "No Menu":
                self.act("close_menu", {}, after)
        self.results["shipping"] = result

    def overnight(self):
        """Sleep through the pilot's own bed path and record the next-morning money change."""
        # Warping into the farmhouse lands at its entrance regardless of the requested tile,
        # where the bed lies outside radius3. The viewport covers the whole house.
        world = self.command("warp%FarmHouse%9%9")
        house = pilot.observe_ready(self.viewport)
        bed = next(t["position"] for t in house["tiles"] if t.get("furniture_target") == "Bed")
        # A fixture walk: the mod's pathfinder accepts this longer offset, although the
        # pilot's validate would limit a model to three tiles per move.
        asked = self.act("move", {"dx": bed[0] - world["position"][0], "dy": bed[1] - world["position"][1]}, world)
        yes = pilot.sleep_choice(asked["menu"])
        morning = self.act("choose_option", {"index": yes}, asked)
        self.results["overnight"] = {"day_before": world["day"], "day_after": morning["day"],
                                     "money_before": world["money"], "money_after": morning["money"]}


def run(output, runtime):
    """Run all checks once on a restored save, then restore the profile and save results.

    Args:
        output: New evidence directory (must not exist).
        runtime: LocalRuntime owning the isolated game launch.
    Returns:
        Dict of per-check results, also written to output/result.json.
    Why:
        One owned launch keeps fixtures, game logs and restoration evidence together,
        and the profile context restores the save even if a check fails.
    """
    runtime.require_stopped()
    output.mkdir(parents=True, exist_ok=False)
    checks = None
    error = None
    with preserve_profile(runtime.profile, output / "original-state", require_stopped=runtime.require_stopped):
        try:
            client = runtime.start("radius3")  # Also installs the Spring 1 save copy.
            checks = Checks(client, pilot.PilotClient(runtime.port, observation_mode="viewport"), runtime, output)
            for step in (checks.water, checks.shop, checks.shipping, checks.overnight):
                try:
                    step()
                except (TrialError, KeyError, ValueError, StopIteration) as exc:
                    # Later checks may depend on earlier state, so stop at the first failure.
                    error = f"{step.__name__}: {type(exc).__name__}: {exc}"
                    checks.record("failure", error=error)
                    break
        finally:
            runtime.stop()
    result = {"results": checks.results if checks else {}, "stopped_on": error, "model_calls": 0}
    write_json(output / "result.json", result)
    return result


def main(argv=None):
    """Run the no-model mechanics checks against a freshly launched isolated game."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new evidence directory under runs/")
    parser.add_argument("--game-root", type=Path, default=Path.home() / "Library/Application Support/Steam/steamapps/common/Stardew Valley/Contents/MacOS")
    parser.add_argument("--mods", type=Path, default=REVIEWED_MODS, help="isolated SMAPI mods folder")
    parser.add_argument("--build", type=Path, help="DLL the mods folder must match (default: reviewed build)")
    args = parser.parse_args(argv)
    if sys.platform != "darwin":
        parser.error("The isolated launch currently supports macOS only.")
    runtime = LocalRuntime(args.game_root, Path.home() / ".config/StardewValley", args.output.resolve(),
                           mods=args.mods.resolve(), build=args.build.resolve() if args.build else None)
    print(json.dumps(run(args.output.resolve(), runtime), indent=2))


if __name__ == "__main__":
    main()
