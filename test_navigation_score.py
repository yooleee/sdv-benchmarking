"""Check shortest walking distances against a small hand-counted corridor."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from navigation_score import TownRoute, score


class RouteTests(unittest.TestCase):
    def test_obstacle_detour_and_directed_doorway_loop(self):
        # The wall at (1, 0) forces a step south before walking east to Town.
        maps = {
            "Farm": {"rows": [".#.", "..."], "warps": [
                {"at": [3, 0], "to": ["Town", 5, 6]},
                {"at": [-1, 0], "to": ["FarmCave", 0, 0]}]},
            "FarmCave": {"rows": ["."], "warps": [
                {"at": [0, 1], "to": ["Farm", 0, 0]}]},
        }
        route = TownRoute(maps)
        start = ("Farm", 0, 0)
        self.assertEqual(route.distance(start), 5)
        self.assertEqual(route.distance(("Farm", 0, 1)), 4)
        self.assertEqual(route.distance(("Town", 5, 6)), 0)
        self.assertEqual(route.progress(start, ("FarmCave", 0, 0)), -1)
        self.assertEqual(route.progress(("FarmCave", 0, 0), start), 1)
        self.assertIsNone(route.progress(start, ("Forest", 1, 2)))
        self.assertIsNone(route.distance(("Farm", 1, 0)))

    def test_offline_move_scoring_excludes_rejections_and_calendar_resets(self):
        # A rejected command never moves the farmer, and an overnight warp isn't navigation.
        maps = {"Farm": {"rows": [".."], "warps": [{"at": [2, 0], "to": ["Town", 0, 54]}]}}
        state = {"year": 1, "season": "spring", "day": 1, "position": [0, 0], "location": "Farm"}
        events = []
        for turn, after in enumerate([None, dict(state, position=[1, 0]), dict(state, day=2)], 1):
            events.append({"event": "request", "turn": turn, "input": {"world": state}})
            if after is None:
                events.append({"event": "rejected", "turn": turn})
                continue
            events.extend([{"event": "dispatch", "turn": turn, "action": "move"},
                           {"event": "observed", "turn": turn, "state": after}])
        with TemporaryDirectory() as tmp:
            snapshot, trace = Path(tmp) / "snapshot.json", Path(tmp) / "trace.jsonl"
            snapshot.write_text(json.dumps({"maps": maps}))
            trace.write_text("\n".join(map(json.dumps, events)))
            self.assertEqual([(row["turn"], row["progress"]) for row in score(snapshot, trace)],
                             [(2, 1), (3, None)])
