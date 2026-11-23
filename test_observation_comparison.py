"""Offline contract checks for the three observation treatments and spending guard."""

from decimal import Decimal
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pilot
import observation_comparison as comparison
from comparison_budget import ComparisonBudget, usage_cost
from parsnip import TrialError
from stardew_guidance import StardewGuidance
from test_viewport import viewport_raw

# SHA-256 of the Legacy free-play instructions used as the control arm of the November 18
# guidance pair. Pinned here so an accidental edit to the historical Legacy prompt fails a test.
# The pair's runner (prompt_comparison.py) is retired at tag pre-cleanup-2026-11-21.
CONTROL_SHA256 = "184b67c6c45039b65686c1f1a354553fb3f1e4ded0192a12f2a7050f3aa850cb"


def complete_scene():
    """Return synthetic complete terrain at the fixed display for projection checks."""
    raw = viewport_raw()
    raw["Observation"].update(viewport=[0, 0, 2056, 1329], tile_bounds=[0, 0, 12, 12],
                              **comparison.DISPLAY)
    raw["SurroundingsData"] = [{"position": [x, y], "static_passable": True}
                               for x in range(12) for y in range(12)]
    return raw


class PreviewTests(unittest.TestCase):
    def test_reviewed_preview_rejects_configuration_and_protocol_drift(self):
        # An operator-reviewed directory must bind the exact frozen YAML and DLL
        # hash. A plausible but changed configuration cannot be silently loaded.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            frozen = root / "stardew_valley.yaml"
            frozen.write_bytes(comparison.CONFIG.read_bytes())
            settings = {"config_sha256": sha256(frozen.read_bytes()).hexdigest(),
                        "mod_dll_sha256": "reviewed-build"}
            (root / "preview.json").write_text(json.dumps({"protocol": settings}))
            self.assertEqual(comparison.reviewed_guidance(root, settings), StardewGuidance.load())
            with self.assertRaisesRegex(TrialError, "protocol"):
                comparison.reviewed_guidance(root, {**settings, "mod_dll_sha256": "other-build"})
            frozen.write_bytes(frozen.read_bytes() + b"\n# changed after review\n")
            with self.assertRaisesRegex(TrialError, "YAML"):
                comparison.reviewed_guidance(root, settings)

    def test_yaml_hints_follow_each_modes_visible_tiles(self):
        # Water four tiles east is visible only to viewport. Neither its hint nor
        # its remembered grid marker may leak into the radius-three request.
        raw = complete_scene()
        next(t for t in raw["SurroundingsData"] if t["position"] == [9, 5])["tile_properties"] = "Water: True; "
        guidance = StardewGuidance.load()
        worlds = comparison.scene_worlds(raw, modes=("radius3", "viewport"))
        requests = {m: comparison.request_preview(w, m, guidance) for m, w in worlds.items()}
        comparison.check_requests(requests, guidance=guidance, modes=("radius3", "viewport"))
        radius, viewport = (json.loads(requests[m]["input"]) for m in ("radius3", "viewport"))
        self.assertNotIn("local_guidance", radius)
        self.assertEqual(viewport["local_guidance"], [guidance.rules["water"]["text"]])
        self.assertNotIn("water", requests["radius3"]["input"])
        self.assertNotIn("w", "".join(radius["notebook"]["exploration_grid"]["rows"]))
        self.assertEqual(viewport["notebook"]["exploration_grid"]["rows"][5], ".........w..")
        self.assertEqual(requests["radius3"]["instructions"], requests["viewport"]["instructions"])
        self.assertIn(guidance.common, requests["radius3"]["instructions"])
        radius["local_guidance"] = viewport["local_guidance"]
        requests["radius3"]["input"] = json.dumps(radius)
        with self.assertRaisesRegex(TrialError, "hint"):
            comparison.check_requests(requests, guidance=guidance, modes=("radius3", "viewport"))

    def test_shared_visible_tile_cannot_change_between_arms(self):
        # Different coverage permits additional facts, not contradictory facts
        # about a tile present in both observations of the same scene.
        guidance = StardewGuidance.load()
        worlds = comparison.scene_worlds(complete_scene(), modes=("radius3", "viewport"))
        next(t for t in worlds["viewport"]["tiles"] if t["position"] == [5, 5])["static_passable"] = False
        requests = {m: comparison.request_preview(w, m, guidance) for m, w in worlds.items()}
        with self.assertRaisesRegex(TrialError, "Shared tile"):
            comparison.check_requests(requests, guidance=guidance, modes=("radius3", "viewport"))

    def test_same_state_fresh_memory_and_frozen_legacy_prompt(self):
        # Full-map synthetic terrain provides an independently countable 12x12 view.
        raw = complete_scene()
        original = deepcopy(raw)
        worlds = comparison.scene_worlds(raw)
        requests = {mode: comparison.request_preview(world, mode) for mode, world in worlds.items()}
        comparison.check_requests(requests)
        self.assertEqual(raw, original)
        self.assertEqual(len(worlds["legacy"]["tiles"]), 49)
        self.assertEqual(len(worlds["radius3"]["tiles"]), 49)
        self.assertEqual(len(worlds["viewport"]["tiles"]), 144)
        self.assertNotIn("coverage", worlds["legacy"])
        # Legacy instructions must stay identical to the pinned control prompt.
        self.assertEqual(sha256(requests["legacy"]["instructions"].encode()).hexdigest(), CONTROL_SHA256)
        for mode in ("radius3", "viewport"):
            self.assertIn("effects.target names the intended adjacent tile", requests[mode]["instructions"])
            self.assertNotIn("effects.target names the tile acted on", requests[mode]["instructions"])
        inputs = {mode: json.loads(request["input"]) for mode, request in requests.items()}
        self.assertEqual(inputs["legacy"]["notebook"]["exploration_grid"]["origin"], [2, 2])
        self.assertEqual(inputs["viewport"]["notebook"]["exploration_grid"]["origin"], [0, 0])
        self.assertEqual(inputs["radius3"]["notebook"]["findings"], [None] * 4)
        self.assertEqual(inputs["viewport"]["notebook"]["recent_actions"], [])

    def test_menu_keeps_legacy_behavior_and_hides_new_ground(self):
        # New modes must not populate memory with unseen terrain behind a menu.
        worlds = comparison.scene_worlds(complete_scene(), menu=True)
        self.assertEqual(len(worlds["legacy"]["tiles"]), 49)
        for mode in ("radius3", "viewport"):
            self.assertEqual(worlds[mode]["tiles"], [])
            request = comparison.request_preview(worlds[mode], mode)
            self.assertNotIn("static_passable", request["input"])

    def test_drift_and_unrelated_request_changes_are_rejected(self):
        # A plausible request with different money is no longer a paired comparison.
        raw = complete_scene()
        raw["Observation"]["zoom"] = .75
        with self.assertRaises(TrialError):
            comparison.scene_worlds(raw)
        worlds = comparison.scene_worlds(complete_scene())
        requests = {m: comparison.request_preview(w, m) for m, w in worlds.items()}
        body = json.loads(requests["viewport"]["input"])
        body["world"]["money"] += 1
        requests["viewport"]["input"] = json.dumps(body)
        with self.assertRaises(TrialError):
            comparison.check_requests(requests)

    def test_cannot_invent_missing_radius_terrain(self):
        # This complete viewport excludes the western part of the farmer's radius.
        raw = complete_scene()
        raw["Observation"].update(viewport=[512, 0, 2056, 1329], tile_bounds=[8, 0, 12, 12])
        raw["SurroundingsData"] = [t for t in raw["SurroundingsData"] if t["position"][0] >= 8]
        with self.assertRaisesRegex(TrialError, "complete radius"):
            comparison.scene_worlds(raw)


class BudgetTests(unittest.TestCase):
    def test_explicit_400_request_limit_stops_before_request_401(self):
        budget = ComparisonBudget(limit_usd="10", calls_per_arm=400, clock=lambda: 0)
        budget.begin_arm("radius3")
        payload = {"model": "gpt-6-luna", "max_output_tokens": 4096}
        for _ in range(400):
            budget.reserve(payload)
            budget.reconcile({"input_tokens": 1000, "output_tokens": 200})
        with self.assertRaisesRegex(TrialError, "call, time, or uncertainty"):
            budget.reserve(payload)
        self.assertEqual(budget.calls, {"radius3": 400})
        self.assertIsNone(budget.pending_usd)
        with self.assertRaises(ValueError):
            ComparisonBudget(calls_per_arm=401)
        self.assertEqual(ComparisonBudget().calls_per_arm, 300)

    def test_raised_maxima_admit_a_six_day_episode_and_still_bound_it(self):
        # The farm stage needs 7,200 decisions over about nine hours, beyond the maxima set
        # for one-hour comparison arms. The caller raises them explicitly, and the raised
        # values are still enforced one request and one second past the edge.
        now = [0]
        budget = ComparisonBudget(limit_usd="25", calls_per_arm=7200, seconds_per_arm=34200,
                                  max_usd="25", max_calls=7200, max_seconds=34200, clock=lambda: now[0])
        budget.begin_arm("radius3")
        payload = {"model": "gpt-6-luna", "max_output_tokens": 4096}
        for _ in range(7200):
            budget.reserve(payload)
            budget.reconcile({"input_tokens": 1000, "output_tokens": 200})
        with self.assertRaisesRegex(TrialError, "call, time, or uncertainty"):
            budget.reserve(payload)
        timed = ComparisonBudget(seconds_per_arm=34200, max_seconds=34200, clock=lambda: now[0])
        timed.begin_arm("radius3")
        now[0] = 34199
        timed.reserve(payload)
        timed.reconcile({"input_tokens": 1000, "output_tokens": 200})
        now[0] = 34200
        with self.assertRaisesRegex(TrialError, "call, time, or uncertainty"):
            timed.reserve(payload)

    def test_limits_beyond_the_stated_maxima_are_refused(self):
        # A mistyped limit must not pass because a maximum was raised for something else,
        # and the defaults must still refuse what they refused for the comparison runs.
        for kwargs in ({"calls_per_arm": 7201, "max_calls": 7200},
                       {"seconds_per_arm": 34201, "max_seconds": 34200},
                       {"limit_usd": "25.01", "max_usd": "25"},
                       {"calls_per_arm": 7200}, {"seconds_per_arm": 3601}, {"limit_usd": "10.01"},
                       {"max_calls": 0}, {"max_seconds": 0}, {"max_usd": "nan"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ComparisonBudget(**kwargs)

    def test_explicit_ten_dollar_budget_is_shared_and_cannot_exceed_ceiling(self):
        # Carry actual reconciled costs across arms instead of granting each $10.
        budget = ComparisonBudget(limit_usd="10")
        payload = {"model": "gpt-6-luna", "max_output_tokens": 4096}
        budget.begin_arm("radius3")
        for _ in range(10):
            budget.reserve(payload)
            budget.reconcile({"input_tokens": 1050000, "output_tokens": 4096})
        budget.begin_arm("viewport")
        for _ in range(8):
            budget.reserve(payload)
            budget.reconcile({"input_tokens": 1050000, "output_tokens": 4096})
        self.assertEqual(budget.spent_usd, Decimal("9.505296"))
        with self.assertRaisesRegex(TrialError, "Insufficient"):
            budget.reserve(payload)
        self.assertEqual(budget.calls, {"radius3": 10, "viewport": 8})
        with self.assertRaises(ValueError):
            ComparisonBudget(limit_usd="10.01")
        self.assertEqual(ComparisonBudget().limit_usd, Decimal("5"))

    def test_reservation_blocks_send_and_reconciles_reported_usage(self):
        # A full-context reservation must fit before a call, even for a tiny prompt.
        budget = ComparisonBudget(limit_usd="0.60")
        budget.begin_arm("legacy")
        budget.reserve({"model": "gpt-6-luna", "max_output_tokens": 4096})
        with self.assertRaises(TrialError):
            budget.reserve({"model": "gpt-6-luna", "max_output_tokens": 4096})
        budget.reconcile({"input_tokens": 1000, "output_tokens": 200,
                          "input_tokens_details": {"cached_tokens": 200, "cache_write_tokens": 400,
                              "cache_write_tokens_details": {"ttl_30m_tokens": 300, "ttl_12h_tokens": 100}}})
        self.assertEqual(budget.spent_usd, Decimal("0.0002045"))
        budget.reserve({"model": "gpt-6-luna", "max_output_tokens": 4096})

    def test_unknown_usage_keeps_reservation_and_blocks_every_arm(self):
        # A lost reply may still be charged. Neither a retry nor another arm is safe.
        budget = ComparisonBudget()
        budget.begin_arm("legacy")
        payload = {"model": "gpt-6-luna", "max_output_tokens": 4096}
        budget.reserve(payload)
        self.assertEqual(budget.pending_usd, Decimal("0.528072"))
        with self.assertRaises(TrialError):
            budget.reconcile(None)
        self.assertEqual(budget.spent_usd, Decimal("0.528072"))
        with self.assertRaises(TrialError):
            budget.reserve(payload)
        with self.assertRaises(TrialError):
            budget.begin_arm("viewport")

    def test_call_deadline_and_combined_dollar_limits(self):
        # A controlled monotonic clock covers equality at the deadline, without sleep.
        now = [10.0]
        budget = ComparisonBudget(limit_usd="0.5281", calls_per_arm=1, clock=lambda: now[0])
        payload = {"model": "gpt-6-luna", "max_output_tokens": 4096}
        budget.begin_arm("legacy")
        budget.reserve(payload)
        budget.reconcile({"input_tokens": 1000, "output_tokens": 200})
        with self.assertRaises(TrialError):
            budget.reserve(payload)
        budget.begin_arm("radius3")
        with self.assertRaisesRegex(TrialError, "Insufficient"):
            budget.reserve(payload)
        self.assertEqual(budget.calls["radius3"], 0)
        with self.assertRaises(TrialError):
            budget.begin_arm("legacy")
        budget = ComparisonBudget(clock=lambda: now[0])
        budget.begin_arm("legacy")
        now[0] = 3610.0
        with self.assertRaises(TrialError):
            budget.reserve(payload)

    def test_long_context_and_reasoning_are_not_under_or_double_counted(self):
        # 300k uncached inputs cost $0.06, 100 output tokens cost $0.000075.
        usage = {"input_tokens": 300000, "output_tokens": 100,
                 "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                 "output_tokens_details": {"reasoning_tokens": 80}}
        self.assertEqual(usage_cost(usage), Decimal("0.060075"))
        with self.assertRaises(TrialError):
            usage_cost({"input_tokens": 5, "output_tokens": 1,
                        "input_tokens_details": {"cached_tokens": 6}})


if __name__ == "__main__":
    unittest.main()
