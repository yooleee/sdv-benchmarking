"""Check viewport observations at the mod/client, memory, and decision boundaries offline."""

import json
from itertools import chain, cycle
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import pilot
from baseline import action_payload
from exploration_map import ExplorationMap, replay
from memory_features import MemoryFeatures
from stardew_guidance import StardewGuidance
from test_pilot import Game, response
from tile_findings import link_tiles, observe_findings


def viewport_raw(*, mode="viewport", status="ready"):
    """Return a complete synthetic capture with a clamped camera east of the farmer.

    Args:
        mode: Version-three coverage treatment.
        status: Whether the world is available or covered by a menu.

    Returns:
        Raw mod-shaped data containing six measured ground tiles.

    Why:
        The camera is deliberately not centered on the farmer, so a radius-based
        implementation cannot accidentally satisfy the viewport contract.
    """
    raw = json.loads(Game().observe())
    raw["Observation"] = {
        "version": 3, "mode": mode, "status": status,
        "capture_id": "fixture-1", "capture_phase": "update",
        "location": "FarmHouse", "viewport": [512, 256, 128, 129],
        "map_size": [12, 12], "tile_size": 64,
        "tile_bounds": [8, 4, 10, 7], "zoom": 1.0, "ui_scale": 1.0,
        "framebuffer_size": [128, 129],
    }
    raw["SurroundingsData"] = [
        {"position": [x, y], "static_passable": (x, y) != (9, 5)}
        for y in (4, 5, 6) for x in (8, 9)
    ]
    return raw


class ProjectionTests(unittest.TestCase):
    def test_camera_bounds_include_partial_tiles_and_exclude_offscreen_facts(self):
        # The eastern column is four tiles from the farmer. Its last row is one
        # pixel tall onscreen; the next column merely touches the camera boundary.
        raw = viewport_raw()
        raw["SurroundingsData"] += [
            {"position": [10, 4], "object_at_tile": "offscreen"},
            {"position": [5, 5], "object_at_tile": "near-but-offscreen"},
        ]
        raw["Crops"] = [{"position": "10, 4", "isWatered": True}]
        raw["Buildings"] = [{"name": "offscreen", "doorPosition": "10, 4"}]
        raw["Exits"] = [{"position": "10, 4", "target": "offscreen"}]
        world = pilot.view(raw)
        self.assertEqual([t["position"] for t in world["tiles"]],
                         [[8, 4], [9, 4], [8, 5], [9, 5], [8, 6], [9, 6]])
        self.assertEqual(world["coverage"], raw["Observation"])
        self.assertFalse(world["tiles"][3]["static_passable"])
        self.assertNotIn("offscreen", json.dumps(world))

    def test_viewport_states_untillable_ground_instead_of_omitting_the_mark(self):
        # Scenario: one of six camera tiles is tillable. Why it matters: with about
        # 730 tiles in view the model hoed unmarked ground 14 times in 20 replays,
        # and 4 in 20 once every other tile said diggable: false (2026-11-26 probe).
        raw = viewport_raw()
        raw["SurroundingsData"][0]["tile_properties"] = "Diggable: True"
        tiles = pilot.view(raw)["tiles"]
        self.assertEqual([t["diggable"] for t in tiles], [True, False, False, False, False, False])

    def test_radius_and_legacy_projections_keep_the_mark_only_when_true(self):
        # Scenario: the same tillable tile in the two narrower projections. Why it
        # matters: the explicit negative is a Viewport-only treatment for now, so the
        # fifteen recorded Radius3 episodes stay comparable with new ones.
        raw = viewport_raw(mode="radius3")
        raw["Player"]["Position"] = {"X": 0, "Y": 11}
        raw["Observation"]["tile_bounds"] = [0, 8, 4, 12]
        raw["SurroundingsData"] = [{"position": [x, y], "static_passable": True}
                                   for y in range(8, 12) for x in range(4)]
        raw["SurroundingsData"][0]["tile_properties"] = "Diggable: True"
        legacy = {k: v for k, v in raw.items() if k != "Observation"}
        for world in (pilot.view(raw), pilot.view(legacy)):
            marks = [t["diggable"] for t in world["tiles"] if "diggable" in t]
            self.assertEqual(marks, [True])

    def test_boundary_exit_has_anchor_but_no_fabricated_terrain(self):
        # The right edge of a 12-tile map is visible exactly at the screen edge.
        # Another exit one row below the screen must not be discovered.
        raw = viewport_raw()
        raw["Observation"].update(viewport=[640, 256, 128, 128], tile_bounds=[10, 4, 12, 6])
        raw["SurroundingsData"] = [{"position": [x, y], "static_passable": True}
                                   for y in (4, 5) for x in (10, 11)]
        raw["Exits"] = [{"position": f"12, {y}", "target": name}
                        for y, name in ((5, "Town"), (6, "Offscreen"))]
        world = pilot.view(raw)
        exits = [t for t in world["tiles"] if "exit" in t]
        self.assertEqual(exits, [{"position": [12, 5], "exit": "Town",
                                 "visibility_basis": "boundary_entrance", "anchor": [11, 5]}])

    def test_menu_does_not_reveal_tiles_behind_it(self):
        # The raw response can carry broad game state. A menu observation must
        # never turn those records into newly seen terrain or entrance labels.
        raw = viewport_raw(status="menu")
        raw["Observation"]["tile_bounds"] = [0, 0, 0, 0]
        raw["CurrentMenuData"] = {"type": "Map"}
        raw["Exits"] = [{"position": "8, 4", "target": "Town"}]
        self.assertEqual(pilot.view(raw)["tiles"], [])

    def test_missing_or_inconsistent_geometry_fails_instead_of_falling_back(self):
        # Versioned captures are complete rectangles. Missing cells, mismatched
        # locations, and an unknown version are not equivalent to empty terrain.
        for field, value in (("tile_bounds", [8, 4, 11, 7]), ("location", "Town"), ("version", 4)):
            raw = viewport_raw()
            raw["Observation"][field] = value
            with self.subTest(field=field), self.assertRaises(pilot.TrialError):
                pilot.view(raw)
        raw = viewport_raw()
        raw["SurroundingsData"].pop()
        with self.assertRaisesRegex(pilot.TrialError, "missing ground"):
            pilot.view(raw)

    def test_malformed_ground_coordinates_cannot_hide_a_missing_tile(self):
        # Counting records only proves completeness when each unique coordinate
        # is an integer pair. Fractional and extra-dimensional positions break it.
        for position in ([8.5, 4], [8, 4, 99], [True, 4], "8,4", None):
            raw = viewport_raw()
            raw["SurroundingsData"][0]["position"] = position
            with self.subTest(position=position), self.assertRaisesRegex(pilot.TrialError, "coordinate"):
                pilot.view(raw)

    def test_radius_control_remains_clipped_to_the_map(self):
        # The v3 control keeps the old radius geometry, including map clipping,
        # rather than accidentally using the camera rectangle from the treatment.
        raw = viewport_raw(mode="radius3")
        raw["Player"]["Position"] = {"X": 0, "Y": 11}
        raw["Observation"]["tile_bounds"] = [0, 8, 4, 12]
        raw["SurroundingsData"] = [{"position": [x, y], "static_passable": True}
                                   for y in range(8, 12) for x in range(4)]
        raw["Exits"] = [{"position": "-1, 10", "target": "Farm"},
                        {"position": "-2, 10", "target": "TooFarOutsideMap"}]
        world = pilot.view(raw)
        self.assertEqual(len(world["tiles"]), 17)
        self.assertEqual([t["position"] for t in world["tiles"] if "exit" in t], [[-1, 10]])


class NamingScreenTests(unittest.TestCase):
    def test_the_one_choice_on_a_naming_screen_is_accepted_and_no_other(self):
        # The pet scene ends in a naming screen whose one choice keeps the suggested
        # name. On December 13 the runner refused that choice before it reached the mod,
        # which left close_menu as the only press, and that returns to the question.
        raw = viewport_raw(status="menu")
        # A menu covers the world, so the mod sends empty tile bounds and no tiles.
        raw["Observation"]["tile_bounds"] = [0, 0, 0, 0]
        raw["SurroundingsData"] = []
        raw["CurrentMenuData"] = {"type": "NamingMenu", "message": "Name your pet",
                                  "responses": [{"responseKey": "OK", "responseText": "Keep the name Tabby"}]}
        world = pilot.view(raw)
        self.assertEqual(world["menu"]["responses"][0]["responseText"], "Keep the name Tabby")
        name, args, _, _ = pilot.validate(response("choose_option", index=1, current_plan=None), world)
        self.assertEqual((name, args), ("choose_option", {"index": 1}))
        with self.assertRaisesRegex(ValueError, "listed"):
            pilot.validate(response("choose_option", index=2, current_plan=None), world)
        # Backing out stays possible, as it was before.
        self.assertEqual(pilot.validate(response("close_menu", current_plan=None), world)[0], "close_menu")


class MovementTests(unittest.TestCase):
    def test_wider_visibility_does_not_allow_longer_moves(self):
        # [9,5] is onscreen but four tiles east of the farmer. [8,5] is legal.
        world = pilot.view(viewport_raw())
        with self.assertRaisesRegex(ValueError, "three"):
            pilot.validate(response("move", dx=4, dy=0, current_plan=None), world)
        name, args, _, _ = pilot.validate(response("move", dx=3, dy=0, current_plan=None), world)
        self.assertEqual((name, args), ("move", {"dx": 3, "dy": 0}))

    def test_move_radius_view_reaches_any_listed_tile_and_nothing_else(self):
        # With the limit lifted the listed-tile rule is the only limit, so the reach is
        # what the model can see. [9,5] is listed, four tiles east. [10,5] is off screen.
        world = pilot.view(viewport_raw())
        name, args, _, _ = pilot.validate(response("move", dx=4, dy=0, current_plan=None), world,
                                          move_radius=pilot.MOVE_TO_VIEW)
        self.assertEqual((name, args), ("move", {"dx": 4, "dy": 0}))
        with self.assertRaisesRegex(ValueError, "listed tile"):
            pilot.validate(response("move", dx=5, dy=0, current_plan=None), world,
                           move_radius=pilot.MOVE_TO_VIEW)

    def test_a_refused_move_says_whether_the_tile_was_out_of_view_or_the_farmers_own(self):
        # On December 9 and 10, 2026 an episode aimed 45 moves at the farmhouse from out of
        # its view. One message covered that and a move to the farmer's own tile, and the
        # model stated the rule one day and broke it 13 times the next. The refusal is what
        # the model reads, so each cause now has its own words.
        world = pilot.view(viewport_raw())
        with self.assertRaisesRegex(ValueError, "not in the current observation.*several moves"):
            pilot.validate(response("move", dx=5, dy=0, current_plan=None), world,
                           move_radius=pilot.MOVE_TO_VIEW)
        with self.assertRaisesRegex(ValueError, "^A move must target a different tile\\.$"):
            pilot.validate(response("move", dx=0, dy=0, current_plan=None), world,
                           move_radius=pilot.MOVE_TO_VIEW)

    def test_a_numeric_move_radius_is_enforced_and_named_in_the_refusal(self):
        # A number other than three is a per-axis limit of its own. The refusal the
        # model reads must state the limit actually in force.
        world = pilot.view(viewport_raw())
        self.assertEqual(pilot.validate(response("move", dx=4, dy=0, current_plan=None), world,
                                        move_radius=4)[0], "move")
        with self.assertRaisesRegex(ValueError, "within 2 tiles"):
            pilot.validate(response("move", dx=3, dy=0, current_plan=None), world, move_radius=2)

    def test_a_closed_exit_is_refused_at_any_distance(self):
        # The boundary rule reads the target tile's exit label. Lifting the move limit
        # must not open a labelled exit that is now within reach.
        raw = viewport_raw()
        raw["Player"]["Location"] = raw["Observation"]["location"] = "Farm"
        raw["Exits"] = [{"position": "9, 5", "target": "BusStop"}]
        world = pilot.view(raw)
        with self.assertRaisesRegex(ValueError, "exit to BusStop is closed"):
            pilot.validate(response("move", dx=4, dy=0, current_plan=None), world,
                           move_radius=pilot.MOVE_TO_VIEW, allowed_areas=("Farm", "FarmHouse"))

    def test_an_invalid_move_radius_is_refused_before_any_episode(self):
        # Zero, a negative number, a boolean or an unknown word would each silently
        # change what the model may do, so the setting is checked where it enters.
        for bad in (0, -1, True, "screen", None, 2.5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pilot.episode_instructions(MemoryFeatures(), "viewport", move_radius=bad)

    def test_a_new_move_limit_describes_only_the_coverage_mode_in_use(self):
        # The long-move series of December 7 read "radius3 covers at most three tiles"
        # while in Viewport mode, one more three-tile statement beside a lifted limit.
        # Every recorded condition used three tiles and keeps the sentence naming both
        # modes. Any other limit is a new condition and names only its own mode.
        features = MemoryFeatures()
        both = "viewport follows the camera, radius3 covers at most three tiles in each direction from the farmer."
        for mode in ("viewport", "radius3"):
            self.assertIn(both, pilot.episode_instructions(features, mode))
        for radius in (pilot.MOVE_TO_VIEW, 8):
            view = pilot.episode_instructions(features, "viewport", move_radius=radius)
            self.assertIn("supplied tile coverage: viewport follows the camera. Tile bounds", view)
            self.assertNotIn("radius3", view)
            near = pilot.episode_instructions(features, "radius3", move_radius=radius)
            self.assertIn("supplied tile coverage: radius3 covers at most three tiles in each "
                          "direction from the farmer. Tile bounds", near)
            self.assertNotIn("viewport follows", near)

    def test_instructions_state_the_move_limit_in_force(self):
        # Every recorded condition used three tiles, so that prompt must stay byte
        # for byte. A lifted limit must replace the three-tile sentence, not sit beside it.
        features = MemoryFeatures()
        default = pilot.episode_instructions(features, "viewport")
        self.assertEqual(pilot.episode_instructions(features, "viewport", move_radius=3), default)
        self.assertTrue(default.endswith(pilot.OBSERVATION_GUIDE))
        self.assertTrue(default.endswith(
            "A move's dx and dy must each be within -3 to 3 even when more distant tiles are visible."))
        lifted = pilot.episode_instructions(features, "viewport", move_radius=pilot.MOVE_TO_VIEW)
        self.assertTrue(lifted.endswith("A move can target any listed tile, including one far from the farmer. A place that is not listed is reached in several moves."))
        self.assertNotIn("-3 to 3", lifted)
        # Apart from the move sentence, only the coverage sentence differs (next test).
        both = "viewport follows the camera, radius3 covers at most three tiles in each direction from the farmer."
        self.assertEqual(lifted.rsplit(" A move", 1)[0],
                         default.rsplit(" A move's", 1)[0].replace(both, "viewport follows the camera."))
        self.assertTrue(pilot.episode_instructions(features, "viewport", move_radius=8).endswith(
            "A move's dx and dy must each be within -8 to 8 even when more distant tiles are visible."))

    def test_target_must_have_been_in_the_decision_observation(self):
        # A camera change after inference must not legitimize an invented target.
        world = pilot.view(viewport_raw())
        decision = {**world, "tiles": []}
        with self.assertRaisesRegex(ValueError, "decision"):
            pilot.validate(response("move", dx=3, dy=0, current_plan=None), world, decision_world=decision)


class ClientTests(unittest.TestCase):
    def test_a_move_waits_sixty_seconds_for_its_reply_and_other_commands_thirty(self):
        # The mod replies to a move only when the walk ends. A long move walked for 18.6
        # seconds in the probe of December 6, so a move gets a longer wait than the rest.
        # Fake the socket and freeze the clock: the wait handed to the socket is then
        # exactly the configured limit.
        for send, operation, seconds in ((lambda c: c.move_offset(9, 3), "move_relative", 60),
                                         (lambda c: c.take_stack(0, 1), "take_from_chest", 30)):
            with self.subTest(operation=operation):
                link = MagicMock()
                wire = link.__enter__.return_value
                wire.recv.side_effect = TimeoutError("no reply")
                with (patch("parsnip.socket.create_connection", return_value=link),
                      patch("parsnip.time.monotonic", return_value=100.0),
                      self.assertRaises(TimeoutError) as caught):
                    send(pilot.PilotClient(10783))
                wire.settimeout.assert_called_once_with(seconds)
                self.assertEqual(caught.exception.transport_details["timeout_s"], seconds)
                self.assertEqual(caught.exception.transport_details["operation"], operation)

    def test_versioned_mode_is_explicit_and_never_silently_downgrades(self):
        # Fake only the game transport. An old installed DLL must fail before a
        # paid request, while existing callers still use the legacy command.
        with patch.object(pilot.PilotClient, "_post_message", return_value=json.dumps(viewport_raw())) as post:
            client = pilot.PilotClient(10783, observation_mode="viewport")
            self.assertEqual(pilot.observe(client)["coverage"]["mode"], "viewport")
            post.assert_called_once_with("observe_v3%viewport")
            post.return_value = Game().observe()
            with self.assertRaisesRegex(pilot.TrialError, "version-three"):
                client.observe()
            legacy = pilot.PilotClient(10783)
            legacy.observe()
            self.assertEqual(post.call_args.args, ("observe_v2%3",))


class CameraGame(Game):
    """Emulate the local game boundary and clock while a camera finishes scrolling.

    The first two reads serve the existing action-readiness check. Subsequent
    reads follow the supplied camera samples, holding the last sample afterward.
    """

    def __init__(self, offsets, *, mode="viewport"):
        super().__init__()
        self.offsets = iter(chain((0, 0), offsets))
        self.offset = 0
        self.now = 0.0
        self.mode = mode
        self.reads = 0

    def delay(self, seconds):
        assert not self.paused
        self.now += seconds

    def move_offset(self, dx, dy):
        assert not self.paused
        self.actions.append((dx, dy))
        return "True"

    def exit_menu(self):
        assert not self.paused
        self.actions.append("close_menu")

    def interact(self, direction):
        assert not self.paused
        self.actions.append(("interact", direction))

    def observe(self):
        self.reads += 1
        self.offset = next(self.offsets, self.offset)
        raw = viewport_raw()
        raw["Observation"]["capture_id"] = f"capture-{self.reads}"
        if self.mode == "legacy":
            raw.pop("Observation")
        else:
            raw["Observation"]["mode"] = self.mode
            raw["Observation"]["viewport"][0] += self.offset
            if self.mode == "radius3":
                raw["Observation"]["tile_bounds"] = [2, 2, 9, 9]
            else:
                raw["Observation"]["tile_bounds"] = [8, 4, 11 if self.offset else 10, 7]
            l, t, r, b = raw["Observation"]["tile_bounds"]
            raw["SurroundingsData"] = [{"position": [x, y]} for y in range(t, b) for x in range(l, r)]
        return json.dumps(raw)


class CameraSettlingTests(unittest.TestCase):
    def test_interaction_timeout_is_bounded_without_replaying_action(self):
        # An interaction with continuing geometry motion must stop, not retry.
        game = CameraGame(cycle((1, 2)))
        with patch("pilot.time.monotonic", side_effect=lambda: game.now):
            with self.assertRaisesRegex(pilot.TrialError, "Camera settling deadline"):
                pilot.dispatch(game, "interact", {"direction": "up"}, {}, game.delay)
        self.assertAlmostEqual(game.now, 2)
        self.assertEqual(game.actions, [("interact", 0)])

    def test_legacy_interaction_retains_original_timing(self):
        # The retired legacy observation path is unchanged by versioned settling.
        game = CameraGame([], mode="legacy")
        _, details = pilot.dispatch(game, "interact", {"direction": "up"}, {}, game.delay)
        self.assertNotIn("camera_settle", details)
        self.assertEqual(game.now, 0)
        self.assertEqual(game.actions, [("interact", 0)])

    def test_interaction_returns_final_player_tile_after_native_seating(self):
        # Native sitting changes the tile after the ordinary readiness query.
        # Simulate that external transition while using the real dispatcher.
        class SeatingGame(CameraGame):
            def interact(self, direction):
                self.actions.append(("interact", direction))

            def observe(self):
                raw = json.loads(super().observe())
                y = 4 if self.now >= .15 else 5
                raw["Player"]["Position"] = {"X": 4, "Y": y}
                if self.mode == "radius3":
                    raw["Observation"]["tile_bounds"] = [1, y - 3, 8, y + 4]
                    raw["SurroundingsData"] = [{"position": [x, row]}
                                              for row in range(y - 3, y + 4) for x in range(1, 8)]
                return json.dumps(raw)

        for mode in ("radius3", "viewport"):
            game = SeatingGame([], mode=mode)
            with self.subTest(mode=mode), patch("pilot.time.monotonic", side_effect=lambda: game.now):
                world, details = pilot.dispatch(game, "interact", {"direction": "up"}, {}, game.delay)
            self.assertEqual(world["position"], [4, 4])
            self.assertGreaterEqual(game.now, .45)
            self.assertLess(game.now, 2)
            self.assertEqual(game.actions, [("interact", 0)])
            self.assertEqual(details["camera_settle"]["status"], "stable")

    def test_closing_menu_waits_for_visible_camera_in_both_versioned_modes(self):
        # The live map round-trip can reveal an easing camera as the menu closes.
        # Simulate only game reads and time, exercising the real action dispatcher.
        for mode in ("radius3", "viewport"):
            game = CameraGame([1, 2, 3], mode=mode)
            with self.subTest(mode=mode), patch("pilot.time.monotonic", side_effect=lambda: game.now):
                world, details = pilot.dispatch(game, "close_menu", {}, {}, game.delay)
            self.assertEqual(world["coverage"]["viewport"][0], 515)
            self.assertEqual(details["camera_settle"]["status"], "stable")
            self.assertGreaterEqual(game.now, .45)
            self.assertLess(game.now, 1)
            self.assertEqual(game.actions, ["close_menu"])

    def test_closing_menu_camera_timeout_does_not_repeat_the_action(self):
        # Closing the menu must earn stability within the same two-second bound
        # as movement, and a timeout must never send another close command.
        game = CameraGame(cycle((1, 2)))
        with patch("pilot.time.monotonic", side_effect=lambda: game.now):
            with self.assertRaisesRegex(pilot.TrialError, "Camera settling deadline"):
                pilot.dispatch(game, "close_menu", {}, {}, game.delay)
        self.assertAlmostEqual(game.now, 2)
        self.assertEqual(game.actions, ["close_menu"])
        self.assertFalse(game.paused)

    def test_legacy_menu_close_has_no_added_camera_wait(self):
        # The legacy treatment retains its original action timing.
        game = CameraGame([], mode="legacy")
        _, details = pilot.dispatch(game, "close_menu", {}, {}, game.delay)
        self.assertNotIn("camera_settle", details)
        self.assertEqual(game.now, 0)
        self.assertEqual(game.actions, ["close_menu"])

    def test_both_versioned_move_modes_wait_for_last_camera_change(self):
        # A radius-three control must pay the same settling cost as the viewport
        # treatment. Movement is issued once, while polling only reads state.
        for mode in ("viewport", "radius3"):
            game = CameraGame([1, 2, 3], mode=mode)
            with self.subTest(mode=mode), patch("pilot.time.monotonic", side_effect=lambda: game.now):
                world, details = pilot.dispatch(game, "move", {"dx": 1, "dy": 0}, {}, game.delay)
            self.assertEqual(world["coverage"]["viewport"][0], 515)
            self.assertGreaterEqual(game.now, .45)
            self.assertLess(game.now, 1)
            self.assertEqual(game.actions, [(1, 0)])
            self.assertEqual(details["camera_settle"]["status"], "stable")
            self.assertFalse(game.paused)

    def test_continuing_camera_motion_times_out_without_replaying_movement(self):
        # A permanently changing camera must not produce a decision observation.
        game = CameraGame(cycle((1, 2)))
        with patch("pilot.time.monotonic", side_effect=lambda: game.now):
            with self.assertRaisesRegex(pilot.TrialError, "Camera settling deadline") as caught:
                pilot.dispatch(game, "move", {"dx": 1, "dy": 0}, {}, game.delay)
        self.assertAlmostEqual(game.now, 2)
        self.assertEqual(game.actions, [(1, 0)])
        self.assertFalse(game.paused)
        self.assertEqual(pilot.failure_event(caught.exception, 1)["camera_settle"]["status"], "timeout")

    def test_transition_resets_stability_without_extending_deadline(self):
        # A fade between equal camera positions breaks continuity. The resumed
        # scene must earn its own stable interval, with no nested readiness wait.
        game = CameraGame([])
        original = game.observe
        def fading_observation():
            raw = json.loads(original())
            if .1 <= game.now < .2:
                raw = {"Observation": {**raw["Observation"], "status": "transition"}}
            return json.dumps(raw)
        with patch.object(game, "observe", side_effect=fading_observation), patch(
                "pilot.time.monotonic", side_effect=lambda: game.now):
            _, details = pilot.dispatch(game, "move", {"dx": 1, "dy": 0}, {}, game.delay)
        self.assertGreaterEqual(game.now, .5)
        self.assertEqual(details["camera_settle"]["status"], "stable")

    def test_permanent_transition_uses_the_camera_deadline(self):
        # Readiness initially succeeds, then every settling sample is unavailable.
        # Retrying must not reset the overall deadline or introduce a 30-second wait.
        game = CameraGame([])
        original = game.observe
        def unavailable_observation():
            raw = json.loads(original())
            if game.reads > 2:
                raw = {"Observation": {**raw["Observation"], "status": "transition"}}
            return json.dumps(raw)
        with patch.object(game, "observe", side_effect=unavailable_observation), patch(
                "pilot.time.monotonic", side_effect=lambda: game.now):
            with self.assertRaisesRegex(pilot.TrialError, "Camera settling deadline"):
                pilot.dispatch(game, "move", {"dx": 1, "dy": 0}, {}, game.delay)
        self.assertAlmostEqual(game.now, 2)

    def test_player_location_and_display_changes_restart_stable_interval(self):
        # Stable camera coordinates alone are insufficient after a warp, player
        # motion, or a display change. Capture IDs change on every read and are ignored.
        for change in ("position", "location", "ui_scale", "zoom", "framebuffer_size"):
            game = CameraGame([])
            original = game.observe
            def changed_observation():
                raw = json.loads(original())
                if game.now >= .2:
                    if change == "position":
                        raw["Player"]["Position"]["X"] = 6
                    elif change == "location":
                        raw["Player"]["Location"] = raw["Observation"]["location"] = "Town"
                    else:
                        raw["Observation"][change] = [256, 258] if change == "framebuffer_size" else 1.25
                return json.dumps(raw)
            with self.subTest(change=change), patch.object(game, "observe", side_effect=changed_observation), patch(
                    "pilot.time.monotonic", side_effect=lambda: game.now):
                pilot.dispatch(game, "move", {"dx": 1, "dy": 0}, {}, game.delay)
            self.assertGreaterEqual(game.now, .5)

    def test_menu_does_not_wait_for_hidden_ground_and_legacy_has_no_new_delay(self):
        # A menu can stop camera updates. Its empty ground coverage is safe to
        # return immediately. Legacy callers preserve their previous timing.
        game = CameraGame([])
        original = game.observe
        def menu_observation():
            raw = json.loads(original())
            raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0])
            raw["CurrentMenuData"] = {"type": "Map"}
            return json.dumps(raw)
        with patch.object(game, "observe", side_effect=menu_observation), patch(
                "pilot.time.monotonic", side_effect=lambda: game.now):
            world, details = pilot.dispatch(game, "move", {"dx": 1, "dy": 0}, {}, game.delay)
        self.assertEqual(world["tiles"], [])
        self.assertEqual(details["camera_settle"]["status"], "menu")
        self.assertEqual(game.now, 0)
        legacy = CameraGame([], mode="legacy")
        _, details = pilot.dispatch(legacy, "move", {"dx": 1, "dy": 0}, {}, legacy.delay)
        self.assertNotIn("camera_settle", details)
        self.assertEqual(legacy.now, 0)

    def test_late_transport_response_cannot_be_accepted_as_stable(self):
        # Transport has its own timeout. If it returns after the settling budget,
        # identical geometry is still too late to certify a successful wait.
        game = CameraGame([])
        original = game.observe
        def slow_observation():
            if game.reads >= 2:
                game.now += 3
            return original()
        with patch.object(game, "observe", side_effect=slow_observation), patch(
                "pilot.time.monotonic", side_effect=lambda: game.now):
            with self.assertRaisesRegex(pilot.TrialError, "Camera settling deadline"):
                pilot.dispatch(game, "move", {"dx": 1, "dy": 0}, {}, game.delay)

    def test_wait_diagnostics_are_traced_but_not_added_to_model_history(self):
        # Exercise the runner with a fake model. Only one move is chosen, then a
        # wait lets the following model request expose its recent-action history.
        game, events, inputs = CameraGame([]), [], []
        def decide(request, **images):
            inputs.append(request)
            return response("move", dx=3, dy=0, current_plan=None) if len(inputs) == 1 else response(
                "wait", seconds=1, current_plan=None)
        with patch("pilot.time.monotonic", side_effect=lambda: game.now):
            pilot.run_pilot(game, decide, events.append, limit=2, delay=game.delay)
        moved = next(e for e in events if e["event"] == "observed" and "camera_settle" in e)
        self.assertEqual(moved["camera_settle"]["status"], "stable")
        self.assertNotIn("camera_settle", json.dumps(inputs[1]))

    def test_timeout_does_not_request_another_model_decision(self):
        # A failed settling check stops the runner before another decision or a
        # successful observed-action record can consume the unstable world.
        game, events, calls = CameraGame(cycle((1, 2))), [], []
        def decide(request, **images):
            calls.append(request)
            return response("move", dx=3, dy=0, current_plan=None)
        with patch("pilot.time.monotonic", side_effect=lambda: game.now):
            with self.assertRaisesRegex(pilot.TrialError, "Camera settling deadline"):
                pilot.run_pilot(game, decide, events.append, limit=2, delay=game.delay)
        self.assertEqual(len(calls), 1)
        self.assertFalse(any(e["event"] == "observed" for e in events))


SLEEP_QUESTION = {"type": "DialogueBox", "dialogues": ["Go to sleep for the night?"], "chats": [],
                  "responses": [{"responseKey": "Yes", "responseText": "Yes"},
                                {"responseKey": "No", "responseText": "No"}]}
NO_MAIL = {"type": "DialogueBox", "dialogues": ["You don't have any mail."], "chats": [], "responses": []}


class DialogueGame(CameraGame):
    """Radius3 game with an open dialogue that outlives the action which dismisses it.

    After `exit_menu` or `choose_option` the dialogue is still reported for `linger`
    seconds of the fake clock, then the world is shown. `linger=None` means the action
    does not close it at all, as with the first press on a line of text. `swallow` is
    the number of option presses the dialogue ignores first: the real mod spends the
    first press on a fresh question revealing its text.
    """

    def __init__(self, menu, *, linger, swallow=0):
        super().__init__([], mode="radius3")
        self.menu, self.linger, self.closes_at, self.swallow = menu, linger, None, swallow

    def begin_closing(self):
        if self.linger is not None:
            self.closes_at = self.now + self.linger

    def exit_menu(self):
        super().exit_menu()
        self.begin_closing()

    def choose_option(self, index):
        assert not self.paused
        self.actions.append(("choose_option", index))
        if self.swallow:
            self.swallow -= 1
        else:
            self.begin_closing()

    def observe(self):
        if self.closes_at is not None and self.now >= self.closes_at:
            self.menu = {"type": "No Menu"}
        raw = json.loads(super().observe())
        raw["CurrentMenuData"] = self.menu
        if self.menu["type"] != "No Menu":
            # The mod reports no ground while a menu covers the world.
            raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0])
            raw["SurroundingsData"] = []
        return json.dumps(raw)


class SceneGame(DialogueGame):
    """A dialogue whose dismissal is followed by a stretch with no observation, then `then`.

    After the dialogue closes the game reports a transition for `quiet` seconds of the
    fake clock, as the mod does while a scene plays on or a fade runs, and then shows
    the menu `then`.
    """

    def __init__(self, menu, *, quiet, then, reason="event_in_progress"):
        super().__init__(menu, linger=.1)
        self.quiet, self.then, self.reason = quiet, then, reason

    def observe(self):
        if self.closes_at is not None and self.now >= self.closes_at:
            if self.now < self.closes_at + self.quiet:
                self.reads += 1
                return json.dumps({"Observation": {
                    "version": 3, "mode": self.mode, "status": "transition", "reason": self.reason,
                    "capture_id": f"capture-{self.reads}", "capture_phase": "update"}})
            self.menu, self.closes_at = self.then, None
        return super().observe()


class DialogueSettlingTests(unittest.TestCase):
    """A dismissed dialogue must be observed in its final state before the next decision.

    On 2026-11-23 the second farm episode stopped on Spring 6. The model declined the
    sleep question and closed it, both observations still showed the dialogue, and the
    dialogue then vanished while the model was thinking. The guard saw a world that
    differed from the one the model had been shown and ended the episode.
    """

    def dispatch(self, game, name, args):
        before = pilot.observe(game)
        with patch("pilot.time.monotonic", side_effect=lambda: game.now):
            return pilot.dispatch(game, name, args, before, game.delay)

    def test_closing_a_dialogue_waits_until_it_has_gone(self):
        # The reproduction of the episode 2 fault: the dialogue is still reported right
        # after close_menu and disappears shortly afterwards.
        game = DialogueGame(SLEEP_QUESTION, linger=.1)
        world, details = self.dispatch(game, "close_menu", {})
        self.assertEqual(world["menu"], {"type": "No Menu"})
        self.assertEqual(details["menu_settle"]["status"], "stable")
        # The wait must never press again. A second press could dismiss something new.
        self.assertEqual(game.actions, ["close_menu"])

    def test_declining_the_sleep_question_waits_until_it_has_gone(self):
        # Saying No is a legitimate choice, and the way back from an unintended prompt.
        # When the press works it must leave the model on a settled world, without a
        # repeat press and without the sleep path's wait for the next morning.
        game = DialogueGame(SLEEP_QUESTION, linger=.1)
        world, details = self.dispatch(game, "choose_option", {"index": 2})
        self.assertEqual((world["menu"], world["day"]), ({"type": "No Menu"}, 1))
        self.assertEqual(game.actions, [("choose_option", 2)])
        self.assertNotIn("sleep_selected", details)
        self.assertNotIn("option_confirmed_twice", details)

    def test_an_answer_the_game_swallowed_is_pressed_once_more(self):
        # The live preflight of 2026-11-24 answered No and the question stayed open. The
        # mod spends the first press on a fresh question revealing its text, and all 48
        # archived sleep confirmations needed a second press. One action by the model
        # must be one answer in the game, so the runner repeats an answer that visibly
        # did nothing, once, and says so in the trace.
        game = DialogueGame(SLEEP_QUESTION, linger=.1, swallow=1)
        world, details = self.dispatch(game, "choose_option", {"index": 2})
        self.assertEqual((world["menu"], world["day"]), ({"type": "No Menu"}, 1))
        self.assertEqual(game.actions, [("choose_option", 2), ("choose_option", 2)])
        self.assertTrue(details["option_confirmed_twice"])

    def test_the_repeat_is_bounded_to_one_press(self):
        # If the second press does nothing either, the model is shown the open question
        # and decides. The runner must not keep pressing on its behalf.
        game = DialogueGame(SLEEP_QUESTION, linger=.1, swallow=5)
        world, details = self.dispatch(game, "choose_option", {"index": 2})
        self.assertEqual(world["menu"]["type"], "DialogueBox")
        self.assertEqual(len(game.actions), 2)

    def test_a_dialogue_that_stays_open_is_returned_after_the_stable_interval(self):
        # Archived runs show a mail message surviving its first close_menu. That is real
        # game behaviour. The model must be shown it, after a bounded wait and no error.
        game = DialogueGame(NO_MAIL, linger=None)
        world, details = self.dispatch(game, "close_menu", {})
        self.assertEqual(world["menu"]["dialogues"], ["You don't have any mail."])
        self.assertEqual(details["menu_settle"]["status"], "stable")
        self.assertGreaterEqual(game.now, .3)
        self.assertLess(game.now, 1)

    def test_a_menu_that_never_settles_stops_the_episode(self):
        # If the menu keeps changing there is no state it is honest to show the model.
        # Stopping is better than a decision made on a world that is about to change.
        game = DialogueGame(NO_MAIL, linger=None)
        original = game.observe
        def flickering():
            raw = json.loads(original())
            raw["CurrentMenuData"] = {**NO_MAIL, "dialogues": [f"line {game.reads}"]}
            return json.dumps(raw)
        with patch.object(game, "observe", side_effect=flickering):
            with self.assertRaisesRegex(pilot.TrialError, "Menu settling deadline") as caught:
                self.dispatch(game, "close_menu", {})
        self.assertEqual(pilot.failure_event(caught.exception, 1)["menu_settle"]["status"], "timeout")

    def test_a_scene_that_plays_on_after_a_dismissed_line_is_waited_for(self):
        # The scripted pet scene of 2026-12-13: a line was dismissed, the scene played
        # on with nothing to observe, and the next line appeared. The settling budget
        # of two seconds expired during that stretch and would have ended an episode.
        # A transition is not a menu that will not settle. It has its own, longer limit.
        line = {"type": "DialogueBox", "dialogues": [], "chats": ["You see this cat here?"], "responses": []}
        after = {"type": "DialogueBox", "dialogues": [], "chats": ["I found it outside your farm!"], "responses": []}
        game = SceneGame(line, quiet=3, then=after)
        world, details = self.dispatch(game, "close_menu", {})
        self.assertEqual(world["menu"]["chats"], ["I found it outside your farm!"])
        self.assertEqual((details["menu_settle"]["status"], details["menu_settle"]["transitions"]), ("stable", 1))
        self.assertEqual(game.actions, ["close_menu"])

    def test_a_closing_fade_after_the_last_line_is_waited_for(self):
        # The third failure of that run came under another reason: the fade that ends
        # the scene. The wait must not depend on the reason the mod gives.
        line = {"type": "DialogueBox", "dialogues": [], "chats": ["No? Okay..."], "responses": []}
        game = SceneGame(line, quiet=3, then={"type": "No Menu"}, reason="fade_or_action_in_progress")
        world, details = self.dispatch(game, "close_menu", {})
        self.assertEqual(world["menu"], {"type": "No Menu"})
        self.assertEqual(details["menu_settle"]["status"], "stable")

    def test_a_transition_that_never_ends_stops_the_episode_and_names_its_reason(self):
        # The longer limit is still a limit. Past it the episode stops, and the trace
        # says what the mod reported, as for any other action.
        line = {"type": "DialogueBox", "dialogues": [], "chats": ["Hello."], "responses": []}
        game = SceneGame(line, quiet=40, then={"type": "No Menu"})
        with self.assertRaisesRegex(pilot.TrialError, "Observation readiness deadline") as caught:
            self.dispatch(game, "close_menu", {})
        self.assertEqual(pilot.failure_event(caught.exception, 1)["last_unavailable"]["reason"], "event_in_progress")

    def test_wait_diagnostics_are_traced_but_not_added_to_model_history(self):
        # Like the camera wait, this is runner timing evidence. The model's record of
        # its recent actions must not change because the runner waited.
        # An episode must start with no menu, so the first decision opens the dialogue.
        game, events, inputs = DialogueGame({"type": "No Menu"}, linger=.1), [], []
        game.interact = lambda direction: setattr(game, "menu", NO_MAIL)
        replies = [response("interact", direction="right", current_plan=None),
                   response("close_menu", current_plan=None),
                   response("wait", seconds=1, current_plan=None)]
        def decide(request, **images):
            inputs.append(request)
            return replies[len(inputs) - 1]
        with patch("pilot.time.monotonic", side_effect=lambda: game.now):
            pilot.run_pilot(game, decide, events.append, limit=3, delay=game.delay)
        closed = next(e for e in events if e["event"] == "observed" and "menu_settle" in e)
        self.assertEqual(closed["state"]["menu"], {"type": "No Menu"})
        self.assertNotIn("menu_settle", json.dumps(inputs[2]))


class TransitionGame(Game):
    """Simulate a fade discovered after pausing, followed by a complete loaded world."""

    observation_mode = "viewport"

    def __init__(self):
        super().__init__()
        self.fades = 1
        self.resumes = 0

    def observe(self):
        raw = viewport_raw()
        if self.paused and self.fades:
            self.fades -= 1
            raw["Observation"].update(status="transition", reason="fade_or_action_in_progress")
            return json.dumps({"Observation": raw["Observation"]})
        return json.dumps(raw)

    def resume_game(self):
        self.resumes += 1
        super().resume_game()


class AvailabilityTests(unittest.TestCase):
    def test_paused_transition_resumes_before_retry_and_spends_no_model_call(self):
        # A fading world must not enter memory or a model request. The fake game
        # only becomes ready after the first paused attempt has been resumed.
        game, events, calls = TransitionGame(), [], []
        def decide(inputs, **images):
            self.assertTrue(game.paused)
            self.assertGreaterEqual(game.resumes, 1)
            calls.append(inputs)
            return response("wait", seconds=1, current_plan=None)
        outcome = pilot.run_pilot(game, decide, events.append, limit=1, delay=lambda _: None)
        self.assertEqual(outcome, "budget_exhausted")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["world"]["coverage"]["status"], "ready")
        self.assertFalse(game.paused)
        self.assertTrue(any(e["event"] == "observation_wait" for e in events))
        self.assertFalse(any(e["event"] == "interruption" for e in events))
        self.assertEqual(next(e for e in events if e["event"] == "initial")["observation_version"], 3)

    def test_unavailable_capture_cannot_be_projected_as_an_empty_world(self):
        # An unavailable envelope intentionally lacks Player/GameState. It must
        # yield a typed availability failure, not fabricate a playable world.
        raw = viewport_raw()
        raw["Observation"].update(status="transition", reason="world_not_ready")
        with self.assertRaises(pilot.ObservationUnavailable):
            pilot.view({"Observation": raw["Observation"]})

    def test_readiness_wait_has_a_deadline(self):
        # Permanent fades are bounded and never request model inference.
        raw = viewport_raw()
        raw["Observation"].update(status="transition", reason="world_not_ready")
        game = Game()
        with patch.object(game, "observe", return_value=json.dumps(raw)):
            with self.assertRaisesRegex(pilot.TrialError, "deadline"):
                pilot.observe_ready(game, timeout=0)

    def test_readiness_timeout_records_the_last_unavailable_reason(self):
        # Scenario: the game never becomes observable, as on the night a level-up
        # screen held the second farm baseline episode open. Why it matters: that
        # trace recorded only "TrialError", so finding the blocking screen took a
        # source investigation. The interruption record must carry the mod's reason.
        raw = viewport_raw()
        raw["Observation"].update(status="transition", reason="world_not_ready")
        game = Game()
        with patch.object(game, "observe", return_value=json.dumps(raw)):
            with self.assertRaisesRegex(pilot.TrialError, "deadline") as caught:
                pilot.observe_ready(game, timeout=0)
        self.assertEqual(caught.exception.last_unavailable["reason"], "world_not_ready")
        self.assertEqual(caught.exception.last_unavailable["status"], "transition")
        event = pilot.failure_event(caught.exception, 7)
        self.assertEqual(event["last_unavailable"], caught.exception.last_unavailable)
        # A failure with no unavailable observation behind it gains no such field.
        self.assertNotIn("last_unavailable", pilot.failure_event(pilot.TrialError("other"), 7))

    def test_unavailable_envelope_names_the_open_menu(self):
        # Scenario: the mod reports which screen is open while no observation is
        # available. Why it matters: its two transition reasons are coarse, so the
        # menu name is what identifies an overnight screen that holds a night open.
        raw = viewport_raw()
        raw["Observation"].update(status="transition", reason="fade_or_action_in_progress", menu="LevelUpMenu")
        with self.assertRaises(pilot.ObservationUnavailable) as caught:
            pilot.view({"Observation": raw["Observation"]})
        self.assertEqual(caught.exception.coverage["menu"], "LevelUpMenu")
        # No open menu is reported as null and must not appear as a menu name.
        raw["Observation"]["menu"] = None
        with self.assertRaises(pilot.ObservationUnavailable) as caught:
            pilot.view({"Observation": raw["Observation"]})
        self.assertNotIn("menu", caught.exception.coverage)
        # A malformed name is rejected like a malformed reason.
        raw["Observation"]["menu"] = 5
        with self.assertRaisesRegex(pilot.TrialError, "menu name"):
            pilot.view({"Observation": raw["Observation"]})

    def test_paused_deadline_and_unsupported_state_leave_game_resumed(self):
        # Both retry exhaustion and a non-retryable rendering state must release
        # the decision pause. Neither condition should yield a world to inference.
        game, events = TransitionGame(), []
        with self.assertRaisesRegex(pilot.TrialError, "deadline"):
            with pilot.paused_observation(game, 1, events.append, lambda _: None, timeout=0):
                self.fail("Unavailable world was yielded")
        self.assertFalse(game.paused)
        raw = viewport_raw()
        raw["Observation"].update(status="unsupported", reason="split_screen_event_or_minigame")
        with patch.object(game, "observe", return_value=json.dumps(raw)):
            with self.assertRaisesRegex(pilot.TrialError, "Unsupported"):
                with pilot.paused_observation(game, 1, events.append, lambda _: None):
                    self.fail("Unsupported world was yielded")
        self.assertFalse(game.paused)


class ConsumerTests(unittest.TestCase):
    def test_memory_and_links_update_only_reobserved_facts(self):
        # A distant visible crop can be linked. Closing coverage with a menu
        # preserves its last-seen facts, while an actual later removal updates it.
        raw = viewport_raw()
        raw["SurroundingsData"][3]["object_at_tile"] = "Stone"
        before = pilot.view(raw)
        memory = ExplorationMap()
        memory.observe(before, 1)
        links = link_tiles([{"x": 9, "y": 5}], before)
        notebook = {"current_plan": "", "findings": [{"text": "Stone", "tiles": links}, None, None, None]}
        raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0])
        raw["CurrentMenuData"] = {"type": "Map"}
        menu = pilot.view(raw)
        self.assertEqual(memory.observe(menu, 2), [])
        self.assertEqual(observe_findings(notebook, menu, 2), notebook)
        self.assertEqual(memory.areas["FarmHouse"].tiles[(9, 5)].last_seen, 1)
        after = pilot.view(viewport_raw())
        changes = memory.observe(after, 3)
        self.assertEqual([c["position"] for c in changes], [(9, 5)])
        refreshed = observe_findings(notebook, after, 3)
        self.assertNotIn("object", refreshed["findings"][0]["tiles"][0]["latest"])
        self.assertEqual(notebook["findings"][0]["tiles"][0]["latest"]["object"], "Stone")

    def test_hints_use_current_coverage_not_raw_state_or_memory(self):
        # The YAML is read without modification. Only a currently covered crop
        # can trigger its hint, even if offscreen crop metadata is in the reply.
        guidance = StardewGuidance.load()
        raw = viewport_raw()
        raw["SurroundingsData"].append({"position": [10, 5], "crop_at_tile": {"seed_id": "472"}})
        raw["Crops"] = [{"position": "10, 5", "isWatered": False}]
        self.assertNotIn("dry_crop", guidance.match(pilot.view(raw)))
        raw["SurroundingsData"][3]["crop_at_tile"] = {"seed_id": "472"}
        raw["Crops"].append({"position": "9, 5", "isWatered": False})
        self.assertIn("dry_crop", guidance.match(pilot.view(raw)))
        raw["Observation"].update(status="menu", tile_bounds=[0, 0, 0, 0])
        raw["CurrentMenuData"] = {"type": "Map"}
        self.assertNotIn("dry_crop", guidance.match(pilot.view(raw)))

    def test_replay_accepts_legacy_and_versioned_worlds_without_inventing_cells(self):
        # Coverage is metadata, not another map layer. Old traces without it and
        # v3 traces with the same tile facts must produce identical spatial memory.
        world = pilot.view(viewport_raw())
        old_world = {key: value for key, value in world.items() if key != "coverage"}
        new = replay([{"event": "initial", "state": world, "observation_version": 3}])
        old = replay([{"event": "initial", "state": old_world, "observation_version": 2}])
        self.assertEqual(new, old)
        self.assertEqual(new["grids"][0]["seen"], 6)

    def test_trace_records_the_actual_provider_input_and_observation_treatment(self):
        # Substitute only the provider boundary and game. Build its actual request
        # payload to check that coverage, memory, and prompt metadata survive intact.
        game, payloads = TransitionGame(), []
        def request(inputs, **options):
            payloads.append(action_payload(inputs, **options))
            return response("wait", seconds=1, current_plan=None)
        with TemporaryDirectory() as directory, patch("pilot.PilotProvider") as provider:
            provider.return_value.__enter__.return_value.request_action.side_effect = request
            trace = Path(directory) / "viewport.jsonl"
            pilot.trace_episode(game, "fake-key", trace, features=MemoryFeatures(exploration_grid=True), horizon=1)
            events = [json.loads(line) for line in trace.read_text().splitlines()]
        self.assertEqual(events[0]["observation_mode"], "viewport")
        self.assertEqual(events[0]["move_radius"], 3)
        self.assertIn(pilot.OBSERVATION_GUIDE, events[0]["instructions"])
        recorded = next(e["input"] for e in events if e["event"] == "request")
        self.assertEqual(json.loads(payloads[0]["input"]), recorded)
        self.assertEqual(recorded["world"]["coverage"]["capture_phase"], "update")
        self.assertNotIn("private", payloads[0]["input"])
        self.assertEqual(events[-1]["outcome"], "budget_exhausted")

    def test_trace_records_the_move_radius_in_use_and_its_wording(self):
        # The start event is how a later reader tells a long-move episode from a
        # three-tile one, so it must hold the setting in force and the prompt sent.
        def request(inputs, **options):
            return response("wait", seconds=1, current_plan=None)
        with TemporaryDirectory() as directory, patch("pilot.PilotProvider") as provider:
            provider.return_value.__enter__.return_value.request_action.side_effect = request
            trace = Path(directory) / "viewport.jsonl"
            pilot.trace_episode(TransitionGame(), "fake-key", trace, features=MemoryFeatures(exploration_grid=True),
                                horizon=1, move_radius=pilot.MOVE_TO_VIEW)
            start = json.loads(trace.read_text().splitlines()[0])
        self.assertEqual(start["move_radius"], "view")
        self.assertTrue(start["instructions"].endswith(
            "A move can target any listed tile, including one far from the farmer. A place that is not listed is reached in several moves."))

    def test_the_request_asks_for_a_reasoning_summary_only_when_the_setting_is_given(self):
        # Scenario: the provider returns a summary of the model's reasoning only when the
        # request asks for one. Every recorded condition sent the effort alone, so the
        # default body must not change, and the setting must add one field and no other.
        inputs = {"turn": 1}
        default = action_payload(inputs)
        asked = action_payload(inputs, reasoning_summary="auto")
        self.assertEqual(default["reasoning"], {"effort": "low"})
        self.assertEqual(asked["reasoning"], {"effort": "low", "summary": "auto"})
        self.assertEqual({k: v for k, v in asked.items() if k != "reasoning"},
                         {k: v for k, v in default.items() if k != "reasoning"})

    def test_trace_keeps_reasoning_summaries_and_never_shows_them_to_the_model(self):
        # Scenario: two turns with summaries on. The summary is evidence for the reader
        # of the trace. If it reached a later request it would become memory, and the
        # condition would no longer be the recorded one plus an observation.
        marker, payloads = "PRIVATE-SUMMARY-MARKER", []
        def request(inputs, **options):
            payloads.append(action_payload(inputs, **options))
            reply = response("wait", seconds=1, current_plan=None)
            reply["output"].insert(0, {"type": "reasoning", "summary": [
                {"type": "summary_text", "text": marker + " one"}, {"type": "summary_text", "text": "two"}]})
            return reply
        with TemporaryDirectory() as directory, patch("pilot.PilotProvider") as provider:
            provider.return_value.__enter__.return_value.request_action.side_effect = request
            trace = Path(directory) / "viewport.jsonl"
            pilot.trace_episode(TransitionGame(), "fake-key", trace, features=MemoryFeatures(exploration_grid=True),
                                horizon=2, reasoning_summary="auto")
            events = [json.loads(line) for line in trace.read_text().splitlines()]
        self.assertEqual(events[0]["reasoning_summary"], "auto")
        replies = [e for e in events if e["event"] == "response"]
        self.assertEqual(len(replies), 2)
        self.assertEqual(replies[0]["reasoning_summary"], [marker + " one", "two"])
        self.assertEqual(len(payloads), 2)
        for payload in payloads:
            self.assertEqual(payload["reasoning"]["summary"], "auto")
            self.assertNotIn(marker, json.dumps(payload))
        self.assertNotIn(marker, json.dumps([e for e in events if e["event"] == "request"]))

    def test_trace_without_the_setting_records_that_no_summary_was_asked_for(self):
        # Scenario: a default episode. "Not asked" and "asked, and the provider sent
        # nothing" are different facts, so the start event holds the setting and each
        # response holds what arrived.
        def request(inputs, **options):
            self.assertNotIn("summary", action_payload(inputs, **options)["reasoning"])
            return response("wait", seconds=1, current_plan=None)
        with TemporaryDirectory() as directory, patch("pilot.PilotProvider") as provider:
            provider.return_value.__enter__.return_value.request_action.side_effect = request
            trace = Path(directory) / "viewport.jsonl"
            pilot.trace_episode(TransitionGame(), "fake-key", trace, features=MemoryFeatures(exploration_grid=True),
                                horizon=1)
            events = [json.loads(line) for line in trace.read_text().splitlines()]
        self.assertIsNone(events[0]["reasoning_summary"])
        self.assertEqual(next(e for e in events if e["event"] == "response")["reasoning_summary"], [])


class TileLabelProjectionTests(unittest.TestCase):
    """The mod's labels for trees, large debris and blocked ground reach the model's tiles."""

    def test_tree_stage_large_debris_and_blocked_cause_are_shown_by_name(self):
        # Scenario: the December 7 build sends tree_stage, clump_at_tile and blocked_by.
        # It matters because a sapling, a grown tree and a stump were one label, a large
        # stump had none, and a cliff looked like any other blocked tile.
        raw = viewport_raw()
        tiles = {tuple(t["position"]): t for t in raw["SurroundingsData"]}
        tree = "StardewValley.TerrainFeatures.Tree"
        tiles[(8, 4)].update(terrain_at_tile=tree, tree_stage="sapling", static_passable=False)
        tiles[(9, 4)].update(terrain_at_tile=tree, tree_stage="stump", static_passable=False)
        tiles[(8, 5)].update(clump_at_tile="Large Stump", static_passable=False)
        tiles[(9, 5)].update(blocked_by="map")
        tiles[(8, 6)].update(debris_at_tile="Wood")
        seen = {tuple(t["position"]): t for t in pilot.view(raw)["tiles"]}
        self.assertEqual(seen[(8, 4)]["tree"], "sapling")
        self.assertEqual(seen[(8, 4)]["terrain"], tree)
        self.assertEqual(seen[(9, 4)]["tree"], "stump")
        self.assertEqual(seen[(8, 5)]["clump"], "Large Stump")
        self.assertEqual(seen[(9, 5)]["blocked_by"], "map")
        self.assertEqual(seen[(8, 6)]["debris"], "Wood")

    def test_every_label_the_clearing_guidance_names_is_one_the_runner_shows(self):
        # Scenario: the guidance explains the tree, clump and blocked_by labels. It
        # matters because the owner asked for the labels and their explanation to
        # arrive together. Guidance about a label the model never sees, or a label
        # with no explanation, would each be half of the change.
        common = StardewGuidance.load().common
        raw = viewport_raw()
        raw["SurroundingsData"][0].update(tree_stage="grown", clump_at_tile="Large Log", blocked_by="bush")
        shown = pilot.view(raw)["tiles"][0]
        for label, phrase in (("tree", "tree label"), ("clump", "clump label"), ("blocked_by", "blocked_by: map")):
            self.assertIn(label, shown)
            self.assertIn(phrase, common)

    def test_a_build_without_the_labels_shows_none_of_them(self):
        # Scenario: an older build sends no such fields, or sends them empty. It matters
        # because recorded episodes must project exactly as they did, and an empty value
        # must not appear as a label that says nothing.
        raw = viewport_raw()
        raw["SurroundingsData"][0].update(tree_stage=None, clump_at_tile="", blocked_by=None)
        for tile in pilot.view(raw)["tiles"]:
            self.assertFalse({"tree", "clump", "blocked_by"} & set(tile))


if __name__ == "__main__":
    unittest.main()
