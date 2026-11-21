"""Behavior checks for offline historical action extraction and review."""
import json
import tempfile
import unittest
from pathlib import Path

from action_review import extract_run, annotate_rows, apply_reviews, build_collection


class ExtractionTests(unittest.TestCase):
    def test_rejected_arguments_stay_missing_and_interruption_is_retained(self):
        # The trace never recorded rejected arguments. An interrupted dispatch
        # must not be confused with a successfully observed no-op.
        events = [
            {"event": "start", "model": "fixture", "observation_mode": "radius3"},
            {"event": "request", "turn": 1, "input": {"world": {}, "notebook": {"current_plan": "Explore"}}},
            {"event": "response", "turn": 1, "proposed_action": "move"},
            {"event": "rejected", "turn": 1, "rejected": "Game state changed before dispatch."},
            {"event": "request", "turn": 2, "input": {"world": {}, "notebook": {}}},
            {"event": "response", "turn": 2, "proposed_action": "close_menu"},
            {"event": "dispatch", "turn": 2, "action": "close_menu", "args": {}, "notebook": {}},
            {"event": "interruption", "turn": 2, "error": "KeyboardInterrupt"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "trace.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
            rows, manifest = extract_run(root, {"id": "test", "path": "trace.jsonl", "cohort": "fixture", "confounds": []})
        self.assertEqual(len(rows), 2)
        self.assertIsNone(rows[0]["args"])
        self.assertIsNone(rows[0]["plan_accepted"])
        self.assertEqual(rows[0]["execution_status"], "rejected_before_dispatch")
        self.assertEqual(rows[1]["args"], {})
        self.assertIsNone(rows[1]["after"])
        self.assertEqual(rows[1]["execution_status"], "dispatched_without_observation")
        self.assertEqual(rows[1]["source_lines"]["interruption"], [8])
        self.assertEqual(manifest["decision_count"], 2)

    def test_request_without_response_is_diagnostic_not_an_invented_decision(self):
        # Provider timeouts before a response are run evidence, not model choices.
        events = [{"event": "start"}, {"event": "request", "turn": 1, "input": {}},
                  {"event": "interruption", "turn": 1, "error": "TimeoutError"}]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "trace.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
            rows, manifest = extract_run(root, {"id": "test", "path": "trace.jsonl", "cohort": "fixture"})
        self.assertEqual(rows, [])
        self.assertEqual(manifest["request_turns_without_response"], [1])
        self.assertEqual(manifest["run_events"][0]["event"]["error"], "TimeoutError")

    def test_duplicate_response_is_rejected_instead_of_overwritten(self):
        # An event join must not silently discard multiple model responses.
        events = [{"event": "start"}, {"event": "response", "turn": 1}, {"event": "response", "turn": 1}]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "trace.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
            with self.assertRaisesRegex(ValueError, "duplicate response"):
                extract_run(root, {"id": "test", "path": "trace.jsonl", "cohort": "fixture"})


class AnnotationTests(unittest.TestCase):
    def row(self, **changes):
        # A small literal watering scenario with a visible dry planted tile.
        row = {"id": "test:0001", "run_id": "test", "turn": 1, "source_sha256": "abc",
               "plan_seen": "Water the crop", "plan_accepted": "Water the crop",
               "action": "use", "args": {"direction": "up"}, "execution_status": "observed",
               "before": {"day": 1, "location": "Farm", "position": [1, 2]},
               "after": {"day": 1, "location": "Farm", "position": [1, 2]},
               "selected_item": {"name": "Watering Can"}, "effects": {}, "rejection": None,
               "requested_target": {"position": [1, 1], "facts": {"crop": {"seed_id": "472"}, "watered": False}},
               "tile_transitions": [{"position": [1, 1], "tags": ["water_crop"]}],
               "compatibility_flags": [], "action_result": None}
        row.update(changes)
        return row

    def test_intended_watering_progress_and_cursor_confounded_failure_differ(self):
        # Successful watering at the requested tile is evidence of progress.
        # An old-build failure cannot identify whether the model chose badly.
        good = self.row()
        failed = self.row(id="test:0002", turn=2, tile_transitions=[],
                          effects={"no_observed_change": True},
                          compatibility_flags=["pre_directional_targeting_fix"])
        annotate_rows([good, failed], {})
        self.assertEqual(good["assistant_review"]["label"], "positive")
        self.assertEqual(failed["assistant_review"]["label"], "uncertain")

    def test_no_displacement_and_new_tiles_do_not_automatically_judge_exploration(self):
        # Observation coverage is not proof that an exploratory move was useful.
        row = self.row(action="move", args={"dx": 0, "dy": 1}, tile_transitions=[],
                       plan_accepted="Explore Town", requested_target=None)
        annotate_rows([row], {})
        self.assertEqual(row["assistant_review"]["label"], "uncertain")

    def test_review_is_separate_and_mismatched_source_is_rejected(self):
        # Human corrections must survive reruns without mutating assistant labels
        # or silently attaching to different evidence with the same turn number.
        row = self.row()
        annotate_rows([row], {})
        review = {"id": row["id"], "source_sha256": "abc", "label": "uncertain", "note": "Check target", "reviewer": "human"}
        apply_reviews([row], [review])
        self.assertEqual(row["assistant_review"]["label"], "positive")
        self.assertEqual(row["human_review"]["label"], "uncertain")
        with self.assertRaisesRegex(ValueError, "source"):
            apply_reviews([row], [dict(review, source_sha256="changed")])

    def test_unrelated_tile_change_is_not_intended_progress(self):
        # Cursor redirection can change a different tile while leaving the
        # requested crop dry. Preserve the effect without crediting intent.
        row = self.row(tile_transitions=[{"position": [2, 2], "tags": ["water_crop"]}])
        annotate_rows([row], {})
        self.assertEqual(row["assistant_review"]["label"], "uncertain")

    def test_negated_goal_and_descriptive_tilled_soil_do_not_earn_positive(self):
        # A matching activity word is not enough: it may be prohibited or merely
        # describe existing terrain rather than state a goal to perform work.
        negated = self.row(plan_seen="Do not water the crop. Preserve water.",
                           plan_accepted="Do not water the crop. Preserve water.")
        descriptive = self.row(id="test:0002", turn=2,
                               plan_accepted="Use existing tilled soil for remaining seeds.",
                               tile_transitions=[{"position": [1, 1], "tags": ["till"]}])
        annotate_rows([negated, descriptive], {})
        self.assertEqual(negated["assistant_review"]["label"], "uncertain")
        self.assertEqual(descriptive["assistant_review"]["label"], "uncertain")

    def test_arrival_alone_does_not_prove_usefulness_of_the_destination(self):
        # Arrival proves movement, but may serve a stale or otherwise invalid
        # objective. The first-stage rules leave this for contextual review.
        arrived = self.row(action="move", tile_transitions=[], plan_accepted="Travel to Town",
                           after={"day": 1, "location": "Town", "position": [1, 2]})
        prohibited = self.row(id="test:0002", turn=2, action="move", tile_transitions=[],
                              plan_accepted="Avoid Town, return to Farm",
                              after={"day": 1, "location": "Town", "position": [1, 2]})
        annotate_rows([arrived, prohibited], {})
        self.assertEqual(arrived["assistant_review"]["label"], "uncertain")
        self.assertEqual(prohibited["assistant_review"]["label"], "uncertain")


class ExportTests(unittest.TestCase):
    def test_review_round_trip_preserves_original_and_existing_output(self):
        # Exercise the real export/import boundary, including old traces that
        # never recorded an observation mode and review files saved with a BOM.
        import csv
        events = [
            {"event": "start"},
            {"event": "request", "turn": 1, "input": {"world": {}, "notebook": {"current_plan": "Explore"}}},
            {"event": "response", "turn": 1, "proposed_action": "move"},
            {"event": "rejected", "turn": 1, "rejected": "Move offsets must each be within three tiles."},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "trace.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
            (root / "annotations.json").write_text("{}")
            config = {"annotations": "annotations.json", "runs": [{"id": "test", "path": "trace.jsonl", "cohort": "fixture", "expected_responses": 1}]}
            config_path = root / "config.json"
            config_path.write_text(json.dumps(config))
            first = root / "first"
            summary = build_collection(root, config_path, first)
            self.assertEqual(summary["by_mode"]["not_recorded"]["decisions"], 1)
            with (first / "review.csv").open(newline="") as stream:
                reader = csv.DictReader(stream)
                fields = reader.fieldnames
                review = next(reader)
            review.update(human_label="uncertain", human_note="Need raw args", human_reviewer="User")
            correction = root / "correction.csv"
            with correction.open("w", newline="", encoding="utf-8-sig") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerow(review)
            build_collection(root, config_path, root / "second", correction)
            revised = json.loads((root / "second" / "actions.jsonl").read_text())
            self.assertEqual(revised["assistant_review"]["label"], "negative")
            self.assertEqual(revised["human_review"]["label"], "uncertain")
            self.assertIsNone(revised["args"])
            original = (first / "actions.jsonl").read_bytes()
            with self.assertRaisesRegex(ValueError, "preserve reviews"):
                build_collection(root, config_path, first)
            self.assertEqual((first / "actions.jsonl").read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
