"""Offline contract checks for the three observation treatments and spending guard."""

from decimal import Decimal
from copy import deepcopy
from hashlib import sha256
import json
import unittest

import pilot
import observation_comparison as comparison
from comparison_budget import ComparisonBudget, usage_cost
from parsnip import TrialError
from prompt_comparison import CONTROL_SHA256
from test_viewport import viewport_raw


def complete_scene():
    """Return synthetic complete terrain at the fixed display for projection checks."""
    raw = viewport_raw()
    raw["Observation"].update(viewport=[0, 0, 2056, 1329], tile_bounds=[0, 0, 12, 12],
                              **comparison.DISPLAY)
    raw["SurroundingsData"] = [{"position": [x, y], "static_passable": True}
                               for x in range(12) for y in range(12)]
    return raw


class PreviewTests(unittest.TestCase):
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
