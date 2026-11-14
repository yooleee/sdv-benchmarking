"""Verify condition assignment, the image request and the observed Town stop offline."""
import base64
import json
import unittest

from baseline import model_input
from navigation_trial import GRID_PROMPT, LIMIT, PROMPT, finish_town
from pilot import INSTRUCTIONS, MECHANICS_GUIDE, NOTE_LIMIT, run_agent
from test_pilot import Game, response


class TrialTests(unittest.TestCase):
    def test_shared_guide_preserves_distinct_goals_and_existing_note(self):
        for prompt in (INSTRUCTIONS, PROMPT):
            self.assertTrue(prompt.endswith(MECHANICS_GUIDE))
        self.assertIn("spend your time as you choose", INSTRUCTIONS)
        self.assertNotIn("Pelican Town", INSTRUCTIONS)
        self.assertIn("Your goal is to reach Pelican Town", PROMPT)
        self.assertEqual(NOTE_LIMIT, 300)
        self.assertEqual(LIMIT, 300)

    def test_luna_controls_movement_and_arrival_stops_calls_in_both_conditions(self):
        for condition in "AB":
            with self.subTest(condition=condition):
                game = Game()
                game.location = "Farm"
                raw_observe = game.observe
                def observe():
                    raw = json.loads(raw_observe())
                    raw["Exits"] = [{"position": {"X": 5, "Y": 6}, "target": "Town"}]
                    return json.dumps(raw)
                game.observe = observe
                events = []
                def capture():
                    self.assertTrue(game.paused)
                    return b"current frame"
                def decide(inputs, **images):
                    self.assertEqual(inputs["notebook"]["current_plan"], "")
                    self.assertNotIn("recent_actions", inputs)
                    self.assertNotIn("exploration_grid", inputs["notebook"])
                    self.assertEqual(inputs["notebook"]["recent_actions"], [])
                    msg = model_input(inputs, **images)
                    if condition == "A":
                        self.assertIsInstance(msg, str)
                    else:
                        url = msg[0]["content"][1]["image_url"]
                        self.assertEqual(base64.b64decode(url.split(",")[1]), b"current frame")
                    return response("move", dx=0, dy=1, current_plan=None)
                # One acknowledged model-chosen move crosses the synthetic warp.
                def move(dx, dy):
                    self.assertFalse(game.paused)
                    game.location = "Town"
                    return "True"
                game.move_offset = move
                outcome = run_agent(game, decide, events.append, limit=2, delay=lambda _: None,
                                    start_check=lambda s: None, reached_goal=lambda s, _: s["location"]=="Town",
                                    confirm_goal=finish_town, gameplay_capture=capture if condition=="B" else None)
                self.assertEqual(outcome, "completed")
                self.assertEqual(sum(e["event"]=="request" for e in events), 1)

    def test_grid_adds_local_memory_and_preserves_b_images_across_map_actions(self):
        from exploration_map import ExplorationMap

        self.assertTrue(GRID_PROMPT.startswith(PROMPT + "\n"))
        game = Game()
        game.location = "Farm"
        original = game.observe

        def observe():
            # The mod can report remote exits. Only projected local observations belong in memory.
            raw = json.loads(original())
            raw["Exits"] = [{"position": {"X": 30, "Y": 30}, "target": "unseen-exit"}]
            return json.dumps(raw)

        game.observe = observe
        game.open_map = lambda: setattr(game, "menu", {"type": "Map"})
        game.exit_menu = lambda: setattr(game, "menu", {"type": "No Menu"})
        game.map_png = lambda: b"regional map"
        grids = []

        def decide(inputs, **images):
            turn = inputs["turn"]
            self.assertTrue(game.paused)
            self.assertNotIn("unseen-exit", json.dumps(inputs))
            self.assertNotIn("exploration_grid", inputs)
            grids.append(inputs["notebook"]["exploration_grid"])
            expected = {"gameplay_png": b"full frame"}
            if turn == 2:
                expected["map_png"] = b"regional map"
            self.assertEqual(images, expected)
            if turn == 1:
                return response("open_map", current_plan=None)
            if turn == 2:
                return response("wait", seconds=1, current_plan=None)
            if turn == 3:
                return response("close_menu", current_plan=None)
            return response("wait", seconds=1, current_plan=None)

        run_agent(game, decide, lambda _: None, limit=4, delay=lambda _: None,
                  start_check=lambda _: None, reached_goal=lambda *_: False, confirm_goal=finish_town,
                  exploration=ExplorationMap(), gameplay_capture=lambda: b"full frame")
        self.assertEqual(grids[0]["seen"], 1)
        self.assertEqual(grids, [grids[0]] * 4)
