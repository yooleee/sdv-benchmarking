"""Regression checks for grounded tile memory across edits, actions and revisits."""
import json
import unittest

from pilot import empty_notebook, update_notebook, validate, view
from test_pilot import Game, response
from tile_findings import observe_findings


class TileFindingTests(unittest.TestCase):
    def setUp(self):
        self.world = view(json.loads(Game().observe()))
        self.world["tiles"] = [{"position": [5, 5], "object": "Weeds"}, {"position": [5, 6]}]
        self.finding = {"slot": 0, "text": "Weeds at (5,5).", "tiles": [{"x": 5, "y": 5}]}

    def write(self, finding):
        proposal = response("wait", seconds=1, current_plan=None, finding_update=finding)
        _, _, edit, _ = validate(proposal, self.world)
        return update_notebook(empty_notebook(), edit, 7)

    def test_link_must_be_local_and_well_formed(self):
        # An ungrounded link is dropped with its reason and nothing is written. The action
        # itself is kept (see the dropped-edit tests in test_pilot).
        for coords in ({"x": True, "y": 5}, {"x": 5}, {"x": 99, "y": 5}):
            with self.subTest(coords=coords):
                finding = {**self.finding, "tiles": [coords]}
                proposal = response("wait", seconds=1, current_plan=None, finding_update=finding)
                name, _, edit, dropped = validate(proposal, self.world)
                self.assertEqual((name, edit), ("wait", None))
                self.assertEqual([d["field"] for d in dropped], ["finding_update"])
                self.assertEqual(self.write(finding), empty_notebook())

    def test_warp_out_of_view_and_changes_on_an_unlinked_tile(self):
        original = self.write(self.finding)
        for new_world in ({**self.world, "location": "FarmCave", "tiles": [{"position": [5, 5]}]},
                          {**self.world, "tiles": [{"position": [5, 6], "object": "Stone"}]}):
            self.assertEqual(observe_findings(original, new_world, 8), original)
        changed_neighbor = {**self.world, "tiles": [self.world["tiles"][0], {"position": [5, 6], "object": "Stone"}]}
        link = observe_findings(original, changed_neighbor, 8)["findings"][0]["tiles"][0]
        self.assertEqual(link["last_seen_turn"], 8)
        self.assertNotIn("last_change", link)

    def test_observed_tool_change_survives_later_sightings_with_its_original_turn(self):
        start = self.write(self.finding)
        before = {**self.world, "inventory": [{"slot": 4, "name": "Scythe"}], "selected_slot": 4}
        after = {**before, "tiles": [{"position": [5, 5]}]}
        notebook = observe_findings(start, after, 7, before=before, action="use")
        later = observe_findings(notebook, after, 25)
        link = later["findings"][0]["tiles"][0]
        self.assertEqual(link["last_seen_turn"], 25)
        self.assertEqual(link["last_change"], {"turn": 7, "from": {"object": "Weeds"}, "to": {},
                                              "observed_after": "use", "selected_item": "Scythe"})

    def test_revisit_changes_evidence_without_crediting_an_unobserved_action(self):
        start = self.write(self.finding)
        hidden = {**self.world, "tiles": []}
        later = {**self.world, "tiles": [{"position": [5, 5]}]}
        new = observe_findings(start, later, 17, before=hidden, action="move")
        link = new["findings"][0]["tiles"][0]
        self.assertEqual(link["last_change"], {"turn": 17, "from": {"object": "Weeds"}, "to": {}})
        self.assertEqual(start["findings"][0]["tiles"][0]["latest"], {"object": "Weeds"})
        self.assertEqual(new["findings"][0]["text"], self.finding["text"])

    def test_replacing_or_clearing_a_slot_releases_its_links(self):
        start = self.write(self.finding)
        for text in ("General finding.", ""):
            edit = (None, {"slot": 0, "text": text, "tiles": []}, None)
            updated = update_notebook(start, edit, 9)
            self.assertEqual(updated["findings"][0], {"text": text, "written_turn": 9} if text else None)
