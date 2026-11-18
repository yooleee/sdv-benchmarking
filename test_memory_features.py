"""Exercise memory switches at the shared decision loop and both command-line entry points."""
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import asdict
from io import StringIO
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import navigation_trial as nav
import pilot
from memory_features import MemoryFeatures
from test_pilot import Game


def decision(name, args):
    """Simulate the provider's strict function call using arguments from the active schema."""
    return {"status": "completed", "output": [{"type": "function_call", "name": name,
                                               "arguments": json.dumps(args)}]}


class MemorySwitchTests(unittest.TestCase):
    def test_every_valid_configuration_at_the_model_boundary(self):
        for flags in product((False, True), repeat=5):
            plan, findings, history, grid, links = flags
            if links and not findings:
                continue
            features = MemoryFeatures(*flags)
            with self.subTest(features=features):
                game = Game()
                tools = pilot.model_tools(features)
                self.assertEqual([t["name"] for t in tools], [t["name"] for t in pilot.TOOLS])
                instructions = pilot.model_instructions(nav.NAVIGATION_GOAL, features)
                expected = {name for name, on in asdict(features).items() if on and name != "tile_links"}
                for text, on in (("current_plan", plan), ("finding_update", findings), ("recent_actions", history),
                                 ("exploration_grid", grid), ("For a tile finding", links)):
                    self.assertEqual(text in instructions, on)
                for t in tools:
                    schema = t["parameters"]
                    props = schema["properties"]
                    self.assertEqual(schema["required"], list(props))
                    self.assertEqual("current_plan" in props, plan)
                    self.assertEqual("finding_update" in props, findings)
                    if findings:
                        finding = props["finding_update"]["anyOf"][1]
                        self.assertEqual(finding["required"], list(finding["properties"]))
                        self.assertEqual("tiles" in finding["properties"], links)

                def decide(inputs, **images):
                    book = inputs.get("notebook", {})
                    self.assertEqual(set(book), expected)
                    self.assertEqual("notebook" in inputs, bool(expected))
                    if inputs["turn"] == 2:
                        if plan:
                            self.assertEqual(book["current_plan"], "Review this tile.")
                        if findings:
                            self.assertEqual(book["findings"][0]["text"], "Seen here.")
                            self.assertEqual("tiles" in book["findings"][0], links)
                        if history:
                            self.assertEqual(book["recent_actions"][0]["action"], "wait")
                    args = {"seconds": 1}
                    if plan:
                        args["current_plan"] = "Review this tile."
                    if findings:
                        update = {"slot": 0, "text": "Seen here."}
                        if links:
                            update["tiles"] = [{"x": 5, "y": 5}]
                        args["finding_update"] = update
                    return decision("wait", args)

                pilot.run_pilot(game, decide, lambda _: None, limit=2, delay=lambda _: None, features=features)

    def test_disabled_write_arguments_are_rejected(self):
        world = pilot.observe(Game())
        for features, args in [
            (MemoryFeatures(current_plan=False), {"current_plan": "hidden", "finding_update": None}),
            (MemoryFeatures(findings=False, tile_links=False), {"current_plan": None, "finding_update": None}),
            (MemoryFeatures(tile_links=False), {"current_plan": None, "finding_update": {
                "slot": 0, "text": "Seen here.", "tiles": []}}),
        ]:
            schemas = {t["name"]: t["parameters"]["properties"] for t in pilot.model_tools(features)}
            with self.subTest(features=features), self.assertRaises(ValueError):
                pilot.validate(decision("wait", {"seconds": 1, **args}), world, schemas=schemas)

    def test_navigation_cli_single_b_leg_without_grid_or_other_memory(self):
        game = Game()
        game.location = "Farm"
        game.open_map = lambda: setattr(game, "menu", {"type": "Map"})
        game.map_png = lambda: b"regional map"
        game.exit_menu = lambda: setattr(game, "menu", {"type": "No Menu"})
        game.exit_to_title = Mock()
        requests = []

        def respond(inputs, **kwargs):
            requests.append((inputs, kwargs))
            return decision("open_map" if inputs["turn"] == 1 else "close_menu", {})

        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "single"
            argv = ["navigation_trial.py", "grid", "--save", "Run_1", "--output", str(dest),
                    "--no-exploration-grid", "--no-findings", "--no-current-plan", "--no-recent-actions"]
            with (patch("sys.argv", argv), patch.object(nav, "PilotClient", return_value=game),
                  patch.object(nav, "read_key", return_value="unused"), patch.object(nav, "LIMIT", 2),
                  patch.object(nav, "prepare", return_value=pilot.observe(game)), patch.object(nav, "check_start"),
                  patch.object(nav, "capture_snapshot", return_value={"maps": {}, "save": 1}),
                  patch.object(nav, "gameplay_png", return_value=b"full frame"),
                  patch.object(nav, "request_action", side_effect=respond), patch.object(nav.time, "sleep"),
                  redirect_stdout(StringIO())):
                nav.main()
            header = json.loads((dest / "1B.jsonl").read_text().splitlines()[0])
            self.assertFalse(any(header["memory_features"].values()))
            self.assertEqual([p.name for p in dest.glob("*.jsonl")], ["1B.jsonl"])
            for inp, kwargs in requests:
                self.assertNotIn("notebook", inp)
                self.assertEqual(kwargs["tools"], header["tools"])
                self.assertEqual(kwargs["instructions"], header["instructions"])
                self.assertEqual(kwargs["gameplay_png"], b"full frame")
            self.assertEqual(requests[1][1]["map_png"], b"regional map")

    def test_pilot_cli_grid_only_logs_and_sends_matching_configuration(self):
        with TemporaryDirectory() as tmp:
            argv = ["pilot.py", "--max-calls", "1", "--exploration-grid", "--no-findings",
                    "--no-current-plan", "--no-recent-actions"]
            with (patch("sys.argv", argv), patch.object(pilot, "PROJECT", Path(tmp)),
                  patch.object(pilot, "PilotClient", return_value=Game()), patch.object(pilot, "read_key", return_value="offline"),
                  patch.object(pilot.PilotProvider, "request_action", return_value=decision("interact", {"direction": "right"})) as api,
                  redirect_stdout(StringIO())):
                self.assertEqual(pilot.main(), 1)
            header = json.loads(next((Path(tmp)/"runs").glob("*.jsonl")).read_text().splitlines()[0])
            self.assertEqual(set(api.call_args.args[0]["notebook"]), {"exploration_grid"})
            self.assertEqual(header["tools"], api.call_args.kwargs["tools"])
            self.assertEqual(header["instructions"], api.call_args.kwargs["instructions"])
            self.assertEqual(header["memory_features"], asdict(MemoryFeatures(False, False, False, True, False)))

    def test_conflicting_tile_links_fail_before_game_or_model_setup(self):
        for module, base in ((pilot, ["pilot.py"]), (nav, ["navigation_trial.py", "grid", "--save", "x", "--output", "x"])):
            with (self.subTest(module=module), patch("sys.argv", base + ["--no-findings", "--tile-links"]),
                  patch.object(module, "PilotClient") as client, redirect_stderr(StringIO()),
                  self.assertRaises(SystemExit) as caught):
                module.main()
            self.assertEqual(caught.exception.code, 2)
            client.assert_not_called()
