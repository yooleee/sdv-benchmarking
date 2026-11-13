"""Behavior checks for spatial memory built only from a single episode's observations."""

import unittest

from exploration_map import ExplorationMap


def world(area, position, tiles):
    """Build a projected world with only the fields used by the mapper."""
    return {"location": area, "position": position, "tiles": tiles}


class ExplorationMapTests(unittest.TestCase):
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

    def test_failed_move_records_attempt_without_inventing_a_wall(self):
        memory = ExplorationMap()
        state = world("Farm", [2, 3], [{"position": [4, 3]}])
        memory.observe(state, 1)
        event = memory.record_outcome("move", {"dx": 2, "dy": 0}, state, 1)
        self.assertEqual(event["stall"], {"turn": 1, "origin": (2, 3), "target": (4, 3)})
        self.assertEqual(memory.grid("Farm")["rows"], ["??."])

    def test_replay_separates_before_after_rejection_and_unresolved_request(self):
        # An interrupted request has no action outcome. A rejected action has a fresh observation.
        from exploration_map import replay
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
