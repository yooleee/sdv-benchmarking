# =============================================================================
# test_execution_signals.py
# -----------------------------------------------------------------------------
# Responsible for: Pinning down the per-turn execution signals computed by
#                  execution_signals.py, on synthetic traces and on real runs.
# Role in project: Guards the offline execution-quality signals that will later
#                  be compared with human labels. Each signal has a small
#                  synthetic trace whose expected value is worked out by hand.
# Assumptions: Real-trace regressions read runs/, which is gitignored, so they
#              are skipped when the trace is absent. No test reads the blind
#              scoring material under scoring/ or runs/scoring/.
# =============================================================================

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from execution_signals import load_events, main, segment_summary, turn_signals
from navigation_score import score

RUNS = Path(__file__).with_name("runs")
PILOT_TRACE = RUNS / "20261113T070530Z-pilot-1618446c.jsonl"
NAV_TRACE = RUNS / "20261112-run2-no-grid-five" / "trial-4" / "1B.jsonl"
NAV_SNAPSHOT = NAV_TRACE.with_name("1B-snapshot.json")

CAN = {"slot": 0, "name": "Watering Can", "quantity": 1, "water_left": 5}
SEEDS = {"slot": 1, "name": "Parsnip Seeds", "quantity": 3}


def world(location="Farm", position=(5, 5), tiles=None, inventory=None, money=500, day=1):
    """
    Build a minimal projected world with only the fields the signals read.

    Args:
        location: Area name.
        position: Farmer tile (x, y).
        tiles: List of tile dicts with "position"; defaults to the farmer's tile only.
        inventory: Inventory slot list; defaults to a watering can and seeds.
        money: Gold held.
        day: Calendar day, used by the navigation same-date guard.

    Returns:
        A world dict shaped like a pilot observation.

    Why:
        Keeping fixtures to the read fields makes each test's relevant change visible.
    """
    return {"year": 1, "season": "spring", "day": day, "location": location,
            "position": list(position), "money": money,
            "tiles": tiles if tiles is not None else [{"position": list(position)}],
            "inventory": inventory if inventory is not None else [dict(CAN), dict(SEEDS)]}


class Trace:
    """Accumulate a synthetic trace one decision at a time, in pilot event order."""

    def __init__(self, schema="notebook", initial=None):
        """
        Start a trace with a start event and an optional initial observation.

        Args:
            schema: "notebook" for current traces, "note" for older ones.
            initial: Optional initial world.

        Returns:
            None.

        Why:
            Both memory schemas appear in runs/, and the signals must not depend on which.
        """
        self.schema = schema
        self.turn = 0
        self.events = [{"event": "start"}]
        if initial is not None:
            self.events.append({"event": "initial", "state": initial})

    def _memory(self):
        """
        Return the schema-specific memory field for request inputs and dispatches.

        Args:
            None.

        Returns:
            A one-key dict, either {"notebook": ...} or {"note": ...}.

        Why:
            The two schemas differ only in this field, so one place controls it.
        """
        if self.schema == "notebook":
            return {"notebook": {"current_plan": "plan", "findings": ["", "", "", ""]}}
        return {"note": "plan"}

    def act(self, before, action, args, after, effects=None):
        """
        Append a dispatched decision and its observation.

        Args:
            before: World shown to the model.
            action: Tool name.
            args: Tool arguments.
            after: Observed world after dispatch.
            effects: Sparse effect diff. Defaults to {} (no changed tiles).

        Returns:
            The turn number used.

        Why:
            Mirrors the request, response, dispatch, observed sequence that pilot.py writes.
        """
        self.turn += 1
        memory = self._memory()
        self.events += [
            {"event": "request", "turn": self.turn, "input": {"turn": self.turn, "world": before, **memory}},
            {"event": "response", "turn": self.turn, "status": "completed"},
            {"event": "dispatch", "turn": self.turn, "action": action, "args": args, **memory},
            {"event": "observed", "turn": self.turn, "state": after, "effects": effects or {}}]
        return self.turn

    def reject(self, before):
        """
        Append a rejected decision, which in real traces has no dispatch event.

        Args:
            before: World shown to the model, also the rejected state.

        Returns:
            The turn number used.

        Why:
            Rejections never record the attempted action, which shapes repeat detection.
        """
        self.turn += 1
        memory = self._memory()
        self.events += [
            {"event": "request", "turn": self.turn, "input": {"turn": self.turn, "world": before, **memory}},
            {"event": "rejected", "turn": self.turn, "rejected": "invalid", "state": before}]
        return self.turn


def by_turn(records):
    """
    Index signal records by turn.

    Args:
        records: Output of turn_signals.

    Returns:
        Dict from turn number to record.

    Why:
        Tests address turns by number, matching how the trace facts are stated.
    """
    return {r.turn: r for r in records}


class MoveAndRejectionTests(unittest.TestCase):
    def test_stalled_move_is_unchanged_and_successful_move_is_not(self):
        # A move that leaves the farmer in place is the core navigation failure signal.
        t = Trace()
        stall = t.act(world(), "move", {"dx": 0, "dy": 1}, world())
        ok = t.act(world(), "move", {"dx": 1, "dy": 0}, world(position=(6, 5)))
        r = by_turn(turn_signals(t.events))
        self.assertIs(r[stall].move_unchanged, True)
        self.assertIs(r[ok].move_unchanged, False)
        self.assertIsNone(r[ok].tool_no_effect)

    def test_rejected_turn_has_no_action_and_no_move_signal(self):
        # Rejected turns record no dispatch, so the attempted action is unknown, not "none".
        t = Trace()
        turn = t.reject(world())
        record = turn_signals(t.events)[0]
        self.assertEqual(record.turn, turn)
        self.assertIs(record.rejected, True)
        self.assertIsNone(record.action)
        self.assertIsNone(record.move_unchanged)


class ToolTests(unittest.TestCase):
    def test_watering_without_tile_change_is_no_effect_and_target_is_reported(self):
        # Water drains from the can even when nothing is watered; that alone is no effect.
        t = Trace()
        after = world(inventory=[dict(CAN, water_left=4), dict(SEEDS)])
        turn = t.act(world(), "use", {"direction": "up"}, after, {"energy": 1})
        record = turn_signals(t.events)[0]
        self.assertIs(record.tool_no_effect, True)
        self.assertEqual(record.target, (5, 4))
        self.assertEqual(record.turn, turn)

    def test_changed_tile_counts_as_effect(self):
        # Tilling shows up only in effects.changed_tiles.
        t = Trace()
        tilled = [{"position": [5, 6], "terrain": "HoeDirt"}]
        t.act(world(), "use", {"direction": "down"}, world(), {"changed_tiles": tilled})
        self.assertIs(turn_signals(t.events)[0].tool_no_effect, False)

    def test_planting_consumes_a_seed_and_counts_as_effect(self):
        # A seed quantity drop is a real outcome even if the tile list missed the crop.
        t = Trace()
        after = world(inventory=[dict(CAN), dict(SEEDS, quantity=2)])
        t.act(world(), "use", {"direction": "down"}, after)
        self.assertIs(turn_signals(t.events)[0].tool_no_effect, False)

    def test_money_change_counts_as_effect(self):
        # Any gold change after a use is an observable consequence.
        t = Trace()
        t.act(world(), "use", {"direction": "left"}, world(money=510))
        self.assertIs(turn_signals(t.events)[0].tool_no_effect, False)

    def test_refilling_the_watering_can_counts_as_effect(self):
        # Only water consumption is excluded. A refill at water is the intended outcome.
        t = Trace()
        after = world(inventory=[dict(CAN, water_left=40), dict(SEEDS)])
        t.act(world(), "use", {"direction": "right"}, after)
        self.assertIs(turn_signals(t.events)[0].tool_no_effect, False)

    def test_missing_effects_falls_back_to_comparing_tiles(self):
        # An observation without an effects diff must still detect a changed tile.
        t = Trace()
        before = world(tiles=[{"position": [5, 4]}])
        after = world(tiles=[{"position": [5, 4], "terrain": "HoeDirt"}])
        t.act(before, "use", {"direction": "up"}, after)
        del t.events[-1]["effects"]
        self.assertIs(turn_signals(t.events)[0].tool_no_effect, False)


class RepeatTests(unittest.TestCase):
    def test_identical_retry_after_stall_is_a_repeat(self):
        # Retrying the exact command that just failed is the behaviour we want to count.
        t = Trace()
        t.act(world(), "move", {"dx": 0, "dy": 1}, world())
        again = t.act(world(), "move", {"dx": 0, "dy": 1}, world())
        varied = t.act(world(), "move", {"dx": 1, "dy": 0}, world())
        r = by_turn(turn_signals(t.events))
        self.assertIs(r[1].repeat_after_failure, False)
        self.assertIs(r[again].repeat_after_failure, True)
        self.assertIs(r[varied].repeat_after_failure, False)

    def test_repeat_of_a_successful_action_is_not_counted(self):
        # Walking east twice in a row is progress, not a stuck loop.
        t = Trace()
        t.act(world(), "move", {"dx": 1, "dy": 0}, world(position=(6, 5)))
        t.act(world(position=(6, 5)), "move", {"dx": 1, "dy": 0}, world(position=(7, 5)))
        self.assertIs(turn_signals(t.events)[1].repeat_after_failure, False)

    def test_repeat_after_rejection_is_unknown(self):
        # The rejected command is not recorded, so "same as before" cannot be checked.
        t = Trace()
        t.reject(world())
        t.act(world(), "move", {"dx": 1, "dy": 0}, world(position=(6, 5)))
        self.assertIsNone(turn_signals(t.events)[1].repeat_after_failure)


class AreaReturnTests(unittest.TestCase):
    def test_quick_back_and_forth_fires_on_each_return(self):
        # A->B->A within k decisions is dithering; each re-entry counts once.
        t = Trace()
        farm, cave = world(), world(location="FarmCave", position=(0, 0))
        t.act(farm, "move", {"dx": 0, "dy": -1}, cave)
        t.act(cave, "move", {"dx": 0, "dy": 1}, farm)
        t.act(farm, "move", {"dx": 0, "dy": -1}, cave)
        self.assertEqual([r.area_return for r in turn_signals(t.events)], [False, True, True])

    def test_return_outside_window_is_not_counted(self):
        # With k=3, leaving and returning four decisions later is ordinary travel.
        t = Trace()
        farm, cave = world(), world(location="FarmCave", position=(0, 0))
        t.act(farm, "move", {"dx": 0, "dy": -1}, cave)
        for _ in range(3):
            t.act(cave, "wait", {"seconds": 1}, cave)
        t.act(cave, "move", {"dx": 0, "dy": 1}, farm)
        self.assertIs(turn_signals(t.events)[-1].area_return, False)
        self.assertIs(turn_signals(t.events, k=4)[-1].area_return, True)


class NewTilesTests(unittest.TestCase):
    def test_only_first_sightings_count_and_history_matters(self):
        # Revisiting known tiles adds nothing, so a segment's count depends on earlier turns.
        t = Trace(initial=world(tiles=[{"position": [5, 5]}]))
        row = [{"position": [x, 5]} for x in range(5, 8)]
        t.act(world(tiles=[{"position": [5, 5]}]), "move", {"dx": 1, "dy": 0},
              world(position=(6, 5), tiles=row))
        t.act(world(position=(6, 5), tiles=row), "move", {"dx": -1, "dy": 0},
              world(tiles=[{"position": [5, 5]}, {"position": [6, 5]}]))
        same_place_elsewhere = world(location="Town", position=(5, 5), tiles=[{"position": [5, 5]}])
        t.act(world(tiles=[{"position": [5, 5]}]), "move", {"dx": 0, "dy": 1}, same_place_elsewhere)
        self.assertEqual([r.new_tiles_seen for r in turn_signals(t.events)], [2, 0, 1])


class NavigationTests(unittest.TestCase):
    def test_progress_uses_snapshot_distance_and_is_none_without_one(self):
        # One step toward the Town warp is +1 progress; without a snapshot it is unscored.
        maps = {"Farm": {"rows": [".."], "warps": [{"at": [2, 0], "to": ["Town", 0, 54]}]}}
        t = Trace()
        t.act(world(position=(0, 0)), "move", {"dx": 1, "dy": 0}, world(position=(1, 0)))
        t.act(world(position=(1, 0)), "use", {"direction": "up"}, world(position=(1, 0)))
        with TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "snapshot.json"
            snapshot.write_text(json.dumps({"maps": maps}))
            scored = turn_signals(t.events, snapshot=snapshot)
        self.assertEqual([r.nav_progress for r in scored], [1, None])
        self.assertIsNone(turn_signals(t.events)[0].nav_progress)


class SchemaTests(unittest.TestCase):
    def test_note_and_notebook_schemas_give_identical_signals(self):
        # Older traces carry "note", newer ones "notebook"; neither feeds the signals.
        results = []
        for schema in ("note", "notebook"):
            t = Trace(schema)
            t.act(world(), "move", {"dx": 0, "dy": 1}, world())
            t.reject(world())
            t.act(world(), "use", {"direction": "up"}, world())
            results.append([r.__dict__ for r in turn_signals(t.events)])
        self.assertEqual(results[0], results[1])

    def test_request_without_world_fails_clearly(self):
        # The oldest trace format has no projected world, so signals cannot be computed.
        events = [{"event": "start"}, {"event": "request", "turn": 1, "input": {"turn": 1}}]
        with self.assertRaisesRegex(ValueError, "world"):
            turn_signals(events)

    def test_trace_without_decisions_fails_clearly(self):
        # A scripted walk log has no requests; silently returning nothing would hide a wrong file.
        with self.assertRaisesRegex(ValueError, "request"):
            turn_signals([{"event": "start", "node": ["Farm", 0, 0], "distance": 3}])


class SummaryTests(unittest.TestCase):
    def test_segment_counts_and_rates(self):
        # Rates use the relevant denominators: stalls per move, no-effect uses per use.
        t = Trace()
        t.act(world(), "move", {"dx": 0, "dy": 1}, world())
        t.act(world(), "move", {"dx": 0, "dy": 1}, world())
        t.act(world(), "move", {"dx": 1, "dy": 0}, world(position=(6, 5)))
        t.reject(world(position=(6, 5)))
        t.act(world(position=(6, 5)), "use", {"direction": "up"}, world(position=(6, 5)))
        summary = segment_summary(turn_signals(t.events), 2, 5)
        self.assertEqual(summary["decisions"], 4)
        self.assertEqual(summary["rejected"], 1)
        self.assertEqual(summary["moves"], 2)
        self.assertEqual(summary["move_unchanged"], 1)
        self.assertEqual(summary["move_unchanged_rate"], 0.5)
        self.assertEqual(summary["uses"], 1)
        self.assertEqual(summary["tool_no_effect_rate"], 1.0)
        self.assertEqual(summary["repeat_after_failure"], 1)
        self.assertEqual(summary["repeat_after_failure_unknown"], 1)
        self.assertIsNone(summary["nav_progress"])

    def test_empty_segment_has_no_rates(self):
        # A rate over zero moves is undefined, not zero.
        t = Trace()
        t.act(world(), "wait", {"seconds": 1}, world())
        summary = segment_summary(turn_signals(t.events), 1, 1)
        self.assertIsNone(summary["move_unchanged_rate"])
        self.assertIsNone(summary["tool_no_effect_rate"])


@unittest.skipUnless(PILOT_TRACE.exists(), "runs/ is gitignored; the pilot trace is local only")
class PilotTraceRegressionTests(unittest.TestCase):
    """Facts verified by hand on the farming pilot trace."""

    @classmethod
    def setUpClass(cls):
        cls.records = by_turn(turn_signals(load_events(PILOT_TRACE)))

    def test_watering_dry_tile_from_67_17_has_no_effect(self):
        # Turns 172-180 water (67,16) repeatedly, draining the can with no tile change.
        for turn in range(172, 181):
            record = self.records[turn]
            self.assertEqual((record.action, record.args), ("use", {"direction": "up"}))
            self.assertIs(record.tool_no_effect, True, turn)
            self.assertEqual(record.target, (67, 16))

    def test_tilling_and_planting_have_effects(self):
        # Turn 141 tilled and 143 planted (67,18); both are productive uses.
        self.assertIs(self.records[141].tool_no_effect, False)
        self.assertIs(self.records[143].tool_no_effect, False)

    def test_farm_cave_dithering_fires_area_returns(self):
        # Turns 393-405 alternate Farm and FarmCave every turn.
        returns = [t for t in range(393, 406) if self.records[t].area_return]
        self.assertGreaterEqual(len(returns), 10)
        self.assertTrue(self.records[394].area_return)

    def test_blocked_move_and_following_rejections(self):
        # Turn 161 moved (0,1) into a blocked tile; the next two decisions were rejected.
        self.assertIs(self.records[161].move_unchanged, True)
        self.assertIs(self.records[162].rejected, True)
        self.assertIs(self.records[163].rejected, True)


@unittest.skipUnless(NAV_TRACE.exists() and NAV_SNAPSHOT.exists(), "runs/ is gitignored")
class NavigationTraceRegressionTests(unittest.TestCase):
    def test_nav_progress_matches_navigation_score(self):
        # Reusing TownRoute must reproduce navigation_score.score row for row.
        expected = {row["turn"]: row["progress"] for row in score(NAV_SNAPSHOT, NAV_TRACE)}
        records = turn_signals(load_events(NAV_TRACE), snapshot=NAV_SNAPSHOT)
        actual = {r.turn: r.nav_progress for r in records if r.action == "move" and not r.rejected}
        self.assertEqual(actual, expected)

    def test_cli_prints_json_summary(self):
        # The CLI is how arbitrary runs get scored, so its JSON must parse and cover the trace.
        out = io.StringIO()
        with redirect_stdout(out):
            main([str(NAV_TRACE), "--snapshot", str(NAV_SNAPSHOT), "--json"])
        summary = json.loads(out.getvalue())
        self.assertGreater(summary["decisions"], 0)
        self.assertIsNotNone(summary["nav_progress"])


if __name__ == "__main__":
    unittest.main()
