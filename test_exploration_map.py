"""Behavior checks for spatial memory built only from a single episode's observations."""

import unittest

from exploration_map import LEGEND, ExplorationMap, replay


def world(area, position, tiles):
    """Build a projected world with only the fields used by the mapper."""
    return {"location": area, "position": position, "tiles": tiles}


class ExplorationMapTests(unittest.TestCase):
    def test_passability_is_last_seen_independent_of_landmarks(self):
        memory = ExplorationMap()
        memory.observe(world("Farm", [64, 15], [
            {"position": [64, 14], "door": "Farmhouse", "static_passable": False},
            {"position": [64, 15], "building": "Farmhouse", "static_passable": True},
            {"position": [65, 15], "exit": "FarmHouse"}]), 1)
        grid = memory.grid("Farm")
        self.assertEqual(grid["rows"], ["I?", "HE"])
        self.assertEqual(grid["passability_rows"], ["#?", ".?"])
        memory.observe(world("Farm", [64, 15], [{"position": [64, 14], "static_passable": True}]), 2)
        self.assertEqual(memory.grid("Farm")["passability_rows"], [".?", ".?"])
        memory.observe(world("FarmHouse", [9, 9], [{"position": [9, 9]}]), 3)
        self.assertNotIn("passability_rows", memory.grid("FarmHouse"))

    def test_water_is_remembered_as_a_refill_landmark(self):
        # Refilling the can needs a remembered water tile after it leaves the view.
        # Bare water would otherwise collapse into "." and be indistinguishable from seen ground.
        memory = ExplorationMap()
        memory.observe(world("Farm", [70, 20], [
            {"position": [70, 21], "water": True, "static_passable": False},
            {"position": [71, 21], "static_passable": True}]), 5)
        self.assertEqual(memory.grid("Farm")["rows"], ["??", "w."])
        self.assertEqual(LEGEND["w"], "water")

    def test_crop_row_and_empty_soil_reflect_observed_moisture(self):
        # A missing moisture field in an older trace is different from an explicitly dry crop.
        memory = ExplorationMap()
        soil = {"terrain": "StardewValley.TerrainFeatures.HoeDirt", "diggable": True}
        planted = {**soil, "crop": {"seed_id": "472"}}
        memory.observe(world("Farm", [67, 17], [
            {"position": [x, 18], **planted, "watered": x != 67} for x in range(64, 68)
        ] + [{"position": [64, 17], **soil}, {"position": [65, 17], **planted},
             {"position": [66, 17], "diggable": True}, {"position": [67, 17]}]), 172)
        self.assertEqual(memory.grid("Farm")["rows"], ["~*..", "CCCc"])
        memory.observe(world("Farm", [67, 17], [
            {"position": [67, 18], **planted, "watered": True}]), 173)
        self.assertEqual(memory.grid("Farm")["rows"][1], "CCCC")

    def test_door_discovery_marks_only_the_interactive_tile(self):
        # The door overlaps the building footprint. The porch is the approach, never the door.
        memory = ExplorationMap()
        memory.observe(world("Farm", [64, 15], [
            {"position": [63, 14], "building": "Farmhouse"},
            {"position": [64, 14], "building": "Farmhouse", "door": "Farmhouse"},
            {"position": [64, 15]}]), 1)
        grid = memory.grid("Farm")
        self.assertEqual(grid["rows"], ["HI", "?."])
        self.assertEqual(grid["doors"], [[64, 14, "Farmhouse"]])
        self.assertEqual(grid["successful_approaches"], [])

    def test_removing_stone_replaces_only_reobserved_tile(self):
        # Omission of 'object' in an observed tile clears it. An unseen tile stays last known.
        memory = ExplorationMap()
        memory.observe(world("Farm", [0, 0], [
            {"position": [0, 0]}, {"position": [1, 0], "object": "Stone"},
            {"position": [2, 0], "object": "Weeds"}]), 1)
        memory.observe(world("Farm", [0, 0], [{"position": [1, 0], "diggable": True}]), 2)
        self.assertEqual(memory.areas["Farm"].tiles[(1, 0)].facts, {"diggable": True})
        self.assertEqual(memory.areas["Farm"].tiles[(2, 0)].last_seen, 1)
        self.assertEqual(memory.areas["Farm"].visited, {(0, 0)})
        self.assertNotIn((3, 0), memory.areas["Farm"].tiles)

    def test_grid_keeps_visited_terrain_and_unknown_gaps(self):
        # A move of three tiles gives two confirmed endpoints. Intervening tiles can be unknown.
        memory = ExplorationMap()
        memory.observe(world("Farm", [0, 0], [{"position": [0, 0], "object": "Stone"}]), 1)
        memory.observe(world("Farm", [3, 0], [{"position": [3, 0]}]), 2)
        grid = memory.grid("Farm")
        self.assertEqual(grid["rows"], ["S??."])
        self.assertEqual(grid["visited"], [(0, 0), (3, 0)])
        self.assertFalse(ExplorationMap().areas)

    def test_warp_preserves_each_area_and_accepts_negative_exit_coordinate(self):
        # Save geometry includes a warp just outside the terrain grid, with no terrain facts.
        memory = ExplorationMap()
        farm = world("Farm", [0, 0], [{"position": [0, -1], "exit": "Backwoods"}])
        woods = world("Backwoods", [0, 0], [{"position": [0, 0], "object": "Weeds"}])
        memory.observe(farm, 5)
        event = memory.record_outcome("move", {"dx": 0, "dy": -1}, woods, 5)
        memory.observe(woods, 5)
        self.assertEqual(event["crossing"]["to"], ("Backwoods", (0, 0)))
        self.assertEqual(memory.grid("Farm")["exits"], [[0, -1, "Backwoods"]])
        self.assertEqual(memory.grid("Backwoods")["rows"], ["W"])
        self.assertFalse(memory.areas["Farm"].stalled_moves)

    def test_only_a_matching_crossing_records_the_targeted_exit(self):
        # Several edge tiles name the same destination. A path reply alone cannot locate a crossing.
        farm = world("Farm", [77, 17], [
            {"position": [80, y], "exit": "BusStop"} for y in (16, 17, 18)])
        bus = world("BusStop", [11, 23], [])
        memory = ExplorationMap()
        memory.observe(farm, 1)
        args = {"dx": 3, "dy": 0}
        for action, params, result in [
            ("move", args, farm), ("move", args, world("Town", [1, 1], [])),
            ("move", {"dx": 1, "dy": 0}, bus), ("wait", {"seconds": 1}, bus),
        ]:
            memory.record_outcome(action, params, result, 1)
        self.assertEqual(memory.grid("Farm")["successful_approaches"], [])
        memory.record_outcome("move", args, bus, 1)
        self.assertEqual(memory.grid("Farm")["successful_approaches"], [
            {"target": [80, 17], "from": [77, 17], "action": "move", "args": args,
             "to": "BusStop", "turn": 1}])

    def test_failed_move_records_attempt_without_inventing_a_wall(self):
        memory = ExplorationMap()
        state = world("Farm", [2, 3], [{"position": [4, 3]}])
        memory.observe(state, 1)
        event = memory.record_outcome("move", {"dx": 2, "dy": 0}, state, 1)
        self.assertEqual(event["stall"], {"turn": 1, "origin": (2, 3), "target": (4, 3)})
        self.assertEqual(memory.grid("Farm")["rows"], ["??."])

    def test_wrong_direction_overnight_and_replaced_door_have_no_success(self):
        # Passing out can land at home. An earlier visit can also outlive the door itself.
        door = {"position": [5, 4], "door": "Farmhouse"}
        farm = {**world("Farm", [5, 5], [door]), "day": 1}
        home = {**world("FarmHouse", [3, 11], []), "day": 1}
        memory = ExplorationMap()
        memory.observe(farm, 1)
        memory.record_outcome("interact", {"direction": "down"}, home, 1)
        memory.record_outcome("interact", {"direction": "up"}, {**home, "day": 2}, 1)
        self.assertEqual(memory.grid("Farm")["successful_approaches"], [])
        memory.record_outcome("interact", {"direction": "up"}, home, 1)
        self.assertEqual(len(memory.grid("Farm")["successful_approaches"]), 1)
        memory.observe({**farm, "tiles": [{**door, "door": "Barn"}]}, 2)
        self.assertEqual(memory.grid("Farm")["successful_approaches"], [])

    def test_replay_updates_source_door_at_crossing_and_on_return(self):
        # The success belongs to the Farm door even while the current frame is inside.
        farm = world("Farm", [64, 15], [{"position": [64, 14], "door": "Farmhouse"}])
        house = world("FarmHouse", [3, 11], [{"position": [3, 12], "exit": "Farm"}])
        events = [
            {"event": "request", "turn": 1, "input": {"world": farm}},
            {"event": "dispatch", "turn": 1, "action": "interact", "args": {"direction": "up"}},
            {"event": "observed", "turn": 1, "state": house},
            {"event": "request", "turn": 2, "input": {"world": house}},
            {"event": "dispatch", "turn": 2, "action": "move", "args": {"dx": 0, "dy": 1}},
            {"event": "observed", "turn": 2, "state": farm},
        ]
        data = replay(events)
        approaches = [data["grids"][frame["areas"]["Farm"]]["successful_approaches"]
                      for frame in data["frames"]]
        expected = [{"target": [64, 14], "from": [64, 15], "action": "interact",
                     "args": {"direction": "up"}, "to": "FarmHouse", "turn": 1}]
        self.assertEqual(approaches, [[], expected, expected, expected])

    def test_replay_separates_before_after_rejection_and_unresolved_request(self):
        # An interrupted request has no action outcome. A rejected action has a fresh observation.
        stone = world("Farm", [0, 0], [{"position": [1, 0], "object": "Stone"}])
        clear = world("Farm", [0, 0], [{"position": [1, 0]}])
        events = [
            {"event": "request", "turn": 1, "input": {"world": stone}},
            {"event": "dispatch", "turn": 1, "action": "use", "args": {"direction": "right"}},
            {"event": "observed", "turn": 1, "state": clear},
            {"event": "request", "turn": 2, "input": {"world": clear}},
            {"event": "rejected", "turn": 2, "state": clear},
            {"event": "request", "turn": 3, "input": {"world": clear}},
        ]
        data = replay(events)
        frames = data["frames"]
        self.assertEqual([f["phase"] for f in frames], ["Before", "After", "Before", "Rejected", "Before"])
        self.assertEqual([data["grids"][f["areas"]["Farm"]]["rows"] for f in frames[:2]], [["?S"], ["?."]])
        self.assertEqual(frames[1]["changes"][0]["before"], {"object": "Stone"})
        with self.assertRaisesRegex(ValueError, "single episode"):
            replay(events + [{"event": "start"}])
