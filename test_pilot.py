"""Exercise the three-day runner at its game and model boundaries, entirely offline."""

from contextlib import redirect_stderr, redirect_stdout
import base64
import errno
from functools import partial
from io import StringIO
import json
import socket
import ssl
from httpcore2._backends.sync import SyncStream
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, Mock, patch

import pilot
from baseline import request_action
from parsnip import TrialError
from pilot import run_pilot
from memory_features import FEATURES, MemoryFeatures

STEPS_ON = MemoryFeatures(steps=True)


class Game:
    """Small in-memory farmhouse. A visible sleep question advances only on an explicit Yes."""

    def __init__(self):
        self.day = 1
        self.paused = False
        self.menu = {"type": "No Menu"}
        self.actions = []
        self.location = "FarmHouse"

    def pause_game(self):
        self.paused = True

    def resume_game(self):
        self.paused = False

    def observe(self):
        return json.dumps({
            "Player": {"Name": "private-farmer", "Location": self.location, "Position": {"X": 5, "Y": 5},
                       "Health": 100, "Stamina": 270, "Money": 500, "FacingDirection": 1,
                       "Inventory": [{"Name": "Hoe", "Quantity": 1}], "CurrentInventory": {"Index": 0}},
            "GameState": {"DayOfMonth": self.day, "Year": 1, "Season": "spring", "Time": 600, "Weather": "Sunny"},
            "CurrentMenuData": self.menu, "Exits": [], "Furnitures": [], "Buildings": [], "Crops": [],
            "SurroundingsData": [{"position": [5, 5], "tile_properties": "", "furniture_at_tile": "Bed"}],
            "ScreenShot": "private-pixels",
        })

    def interact(self, direction):
        assert not self.paused
        self.actions.append(("interact", self.day))
        self.menu = {"type": "DialogueBox", "dialogues": ["Go to sleep for the night?"],
                     "responses": [{"responseKey": "Yes", "responseText": "Yes"}]}

    def choose_option(self, index):
        assert not self.paused
        self.actions.append(("choose_option", self.day))
        self.menu = {"type": "No Menu"}
        self.day += 1

    def get_tile_info(self, x, y):
        assert not self.paused
        return json.dumps({"position": [x, y]})


def response(name, **args):
    args.setdefault("finding_update", None)
    return {"model": "gpt-6-luna", "status": "completed", "usage": {"output_tokens": 12},
            "output": [{"type": "function_call", "name": name, "arguments": json.dumps(args)}]}


def mock_socket(family=socket.AF_INET, address="192.0.2.1"):
    """Emulate the SDK stream's socket without binding or connecting to a network."""
    raw = MagicMock()
    raw.family = family
    raw.getpeername.return_value = (address, 443)
    raw.getsockname.return_value = ("127.0.0.1", 10001)
    raw.dup.return_value.__enter__.return_value = raw
    raw.getsockopt.side_effect = OSError(errno.ENOTCONN, "private-marker")
    raw.fileno.return_value = -1
    raw.send.side_effect = len
    return raw


def mock_http_reply(raw, model_reply):
    body = json.dumps(model_reply).encode()
    raw.recv.return_value = (f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                             f"Content-Length: {len(body)}\r\n\r\n".encode() + body)


class PilotTests(unittest.TestCase):
    def test_out_of_range_slot_and_overlong_finding_are_dropped_and_the_action_kept(self):
        # A malformed finding must not cost the game action. The edit is dropped with its
        # reason and its proposed value, so the trace keeps what the model tried to write.
        state = pilot.observe(Game())
        for slot, text in ((4, "outside notebook"), (True, "not an integer slot"), (0, "x" * 161)):
            with self.subTest(slot=slot):
                finding = {"slot": slot, "text": text}
                name, args, edit, dropped = pilot.validate(
                    response("wait", seconds=1, current_plan=None, finding_update=finding), state)
                self.assertEqual((name, args, edit), ("wait", {"seconds": 1}, None))
                self.assertEqual([d["field"] for d in dropped], ["finding_update"])
                self.assertIn("finding update", dropped[0]["reason"])
                self.assertEqual(dropped[0]["proposed"], finding)

    def test_close_menu_with_a_tile_linked_finding_is_accepted_while_a_menu_is_open(self):
        # The fault recorded in issues.md: a menu observation lists no tiles, so a finding
        # that links a tile could not be grounded and the whole close_menu was rejected.
        game = Game()
        game.menu = {"type": "DialogueBox", "dialogues": ["A letter."], "responses": []}
        state = pilot.observe(game)
        state["tiles"] = []  # Real menu observations list no tiles. The offline game still does.
        finding = {"slot": 0, "text": "Bed at (5,5).", "tiles": [{"x": 5, "y": 5}]}
        name, args, edit, dropped = pilot.validate(
            response("close_menu", current_plan=None, finding_update=finding), state)
        self.assertEqual((name, args, edit), ("close_menu", {}, None))
        self.assertEqual(dropped, [{"field": "finding_update", "proposed": finding,
                                    "reason": "A linked finding tile must be listed in the current area."}])

    def test_a_dropped_edit_does_not_cost_the_other_edit_in_the_same_action(self):
        # Each notebook field is judged on its own, in both directions.
        state = pilot.observe(Game())
        good_finding = {"slot": 1, "text": "Bed is at (5,5)."}
        _, _, edit, dropped = pilot.validate(
            response("wait", seconds=1, current_plan="x" * 301, finding_update=good_finding), state)
        self.assertEqual(edit, (None, good_finding, None))
        self.assertEqual([d["field"] for d in dropped], ["current_plan"])
        invented = {"slot": 0, "text": "Pond.", "tiles": [{"x": 99, "y": 99}]}
        _, _, edit, dropped = pilot.validate(
            response("wait", seconds=1, current_plan="Go outside.", finding_update=invented), state)
        self.assertEqual(edit, ("Go outside.", None, None))
        self.assertEqual([d["field"] for d in dropped], ["finding_update"])

    def test_a_dropped_edit_is_traced_with_its_value_and_reported_to_the_model_without_it(self):
        # End to end through the runner, with an invented tile and no menu open. The trace
        # keeps the proposed value. The model is told only which field and why.
        game, events = Game(), []
        invented = {"slot": 0, "text": "Pond.", "tiles": [{"x": 99, "y": 99}]}
        decisions = [response("wait", seconds=1, current_plan="Look around.", finding_update=invented),
                     response("wait", seconds=1, current_plan=None)]
        run_pilot(game, Mock(side_effect=decisions), events.append, limit=2, delay=lambda _: None)
        first, second = [e for e in events if e["event"] == "dispatch"]
        self.assertEqual(first["action"], "wait")
        self.assertEqual(first["notebook"], {"current_plan": "Look around.", "findings": [None] * 4})
        self.assertEqual(first["dropped_edits"][0]["proposed"], invented)
        self.assertNotIn("dropped_edits", second)  # Traces without a drop keep their old shape.
        seen = [e for e in events if e["event"] == "request"][1]["input"]["notebook"]["recent_actions"][-1]
        self.assertEqual(seen["notebook_edit_dropped"], [{
            "field": "finding_update", "reason": "A linked finding tile must be listed in the current area."}])

    def test_step_list_is_off_by_default_and_leaves_the_notebook_and_schema_alone(self):
        # Recorded conditions must stay rebuildable, so the step list changes nothing unless on.
        self.assertFalse(pilot.MemoryFeatures().steps)
        self.assertFalse(FEATURES.steps)
        self.assertEqual(set(pilot.empty_notebook()), {"current_plan", "findings"})
        for tool in pilot.model_tools(pilot.MemoryFeatures()):
            self.assertNotIn("step_updates", tool["parameters"]["properties"])
        for tool in pilot.model_tools(STEPS_ON):
            props = tool["parameters"]["properties"]
            self.assertEqual(tool["parameters"]["required"], list(props))
            item = props["step_updates"]["anyOf"][1]["items"]
            self.assertEqual(item["properties"]["slot"]["enum"], list(range(6)))
            self.assertEqual(item["required"], ["slot", "text"])

    def test_step_list_wording_describes_the_list_and_leaves_other_conditions_word_for_word(self):
        # The wording agreed with the owner informs and does not require. With the list
        # off, the paragraph must not change by a character.
        off, on = pilot.notebook_instructions(pilot.MemoryFeatures()), pilot.notebook_instructions(STEPS_ON)
        self.assertNotIn("step", off)
        self.assertTrue(off.startswith(
            "Your episode notebook has a current_plan (300 characters) and four retained findings"))
        self.assertTrue(on.startswith(
            "Your episode notebook has a current_plan (300 characters), six steps (slots 0–5, 80 characters each) "
            "and four retained findings (slots 0–3, 160 characters each). You choose what to remember. With any "
            "action, current_plan can replace the plan, and step_updates can write any number of step slots, and "
            "finding_update can write one slot"))
        self.assertIn("Null keeps it unchanged. Steps hold what you mean to do beyond the step in hand. Each stays "
                      "as written, with its turn and day, until you change it, so replacing current_plan does not "
                      "erase it. The notebook includes recent_actions", on)
        # The wording speaks of current_plan, so the list cannot be on without it.
        with self.assertRaisesRegex(ValueError, "Steps require current_plan"):
            MemoryFeatures(current_plan=False, steps=True)

    def test_steps_are_written_several_at_once_and_survive_a_rewritten_plan(self):
        # The failure this targets: the plan is rewritten nearly every turn and later steps
        # fall out. Steps written once must still be shown after the plan is replaced, and
        # the trace must record what an overwrite replaced.
        game, events = Game(), []
        def act(plan, steps):
            return response("wait", seconds=1, current_plan=plan, step_updates=steps)
        decisions = [
            act("Till the plot.", [{"slot": 0, "text": "plant all 15 seeds"},
                                   {"slot": 1, "text": "water every crop"},
                                   {"slot": 2, "text": "ship the harvest"}]),
            act("Walk to the pond.", None),
            act("Refill the can.", [{"slot": 0, "text": ""}, {"slot": 1, "text": "water the last three crops"}]),
            act(None, []),
        ]
        run_pilot(game, Mock(side_effect=decisions), events.append, limit=4, delay=lambda _: None,
                  features=STEPS_ON)
        books = [e["input"]["notebook"] for e in events if e["event"] == "request"]
        self.assertEqual(books[0]["steps"], [None] * 6)
        written = {"written_turn": 1, "written_day": 1}
        self.assertEqual(books[1]["steps"][:3], [{"text": "plant all 15 seeds", **written},
                                                 {"text": "water every crop", **written},
                                                 {"text": "ship the harvest", **written}])
        self.assertEqual(books[2]["current_plan"], "Walk to the pond.")
        self.assertEqual(books[2]["steps"], books[1]["steps"])
        self.assertEqual(books[3]["steps"][:3], [
            None, {"text": "water the last three crops", "written_turn": 3, "written_day": 1},
            {"text": "ship the harvest", **written}])
        dispatches = [e for e in events if e["event"] == "dispatch"]
        self.assertEqual(dispatches[0]["step_edits"][0], {"slot": 0, "text": "plant all 15 seeds", "replaced": None})
        self.assertNotIn("step_edits", dispatches[1])
        self.assertEqual(dispatches[2]["step_edits"], [
            {"slot": 0, "text": "", "replaced": "plant all 15 seeds"},
            {"slot": 1, "text": "water the last three crops", "replaced": "water every crop"}])
        self.assertNotIn("step_edits", dispatches[3])  # An empty list is no edit.
        self.assertEqual(dispatches[3]["notebook"]["steps"], books[3]["steps"])

    def test_an_invalid_step_edit_is_dropped_whole_and_the_action_and_plan_are_kept(self):
        # Same rule as findings. The whole list is dropped on any fault, so a partly
        # applied list never has to be explained to the model.
        state = pilot.observe(Game())
        schemas = {t["name"]: t["parameters"]["properties"] for t in pilot.model_tools(STEPS_ON)}
        ok = {"slot": 0, "text": "water"}
        cases = {"seven edits": [{"slot": n % 6, "text": "x"} for n in range(7)],
                 "repeated slot": [ok, {"slot": 0, "text": "ship"}],
                 "slot out of range": [{"slot": 6, "text": "x"}],
                 "boolean slot": [{"slot": True, "text": "x"}],
                 "overlong text": [{"slot": 0, "text": "x" * 81}],
                 "extra key": [{**ok, "done": True}],
                 "not a list": ok}
        for label, steps in cases.items():
            with self.subTest(label):
                name, _, edit, dropped = pilot.validate(
                    response("wait", seconds=1, current_plan="Keep this.", step_updates=steps), state, schemas=schemas)
                self.assertEqual((name, edit), ("wait", ("Keep this.", None, None)))
                self.assertEqual([(d["field"], d["proposed"]) for d in dropped], [("step_updates", steps)])
        _, _, edit, dropped = pilot.validate(
            response("wait", seconds=1, current_plan=None, step_updates=[ok]), state, schemas=schemas)
        self.assertEqual((edit, dropped), ((None, None, [ok]), []))

    def test_default_tools_and_notebook_wording_still_match_an_archived_episode(self):
        # Archived traces are only comparable while their condition can be rebuilt. This
        # pins the default action schema and notebook wording to a recorded Viewport episode.
        trace = Path(__file__).parent / "runs/20261127-farm-viewport-1/episode.jsonl"
        if not trace.exists():
            self.skipTest("runs/ is not tracked. The archived episode is not on this machine.")
        with trace.open(encoding="utf-8") as lines:
            start = json.loads(next(lines))
        self.assertEqual(start["event"], "start")
        self.assertEqual(pilot.model_tools(pilot.MemoryFeatures()), start["tools"])
        recorded = pilot.MemoryFeatures(**start["memory_features"])
        self.assertIn(pilot.notebook_instructions(recorded).replace(
            "effects.target names the tile acted on", "effects.target names the intended adjacent tile"),
            start["instructions"])

    def test_validated_notebook_edits_persist_independently_and_rejections_do_not_write(self):
        game, events = Game(), []
        decisions = [
            response("wait", seconds=1, current_plan="Explore.", finding_update={"slot": 0, "text": "First observation."}),
            response("wait", seconds=1, current_plan=None, finding_update={"slot": 1, "text": "Second observation."}),
            response("wait", seconds=40, current_plan="Bad move.", finding_update={"slot": 0, "text": ""}),
            response("wait", seconds=1, current_plan="Revise plan."),
            response("wait", seconds=1, current_plan=None, finding_update={"slot": 0, "text": ""}),
        ]
        run_pilot(game, Mock(side_effect=decisions), events.append, limit=5, delay=lambda _: None)
        requests = [e["input"]["notebook"] for e in events if e["event"] == "request"]
        self.assertEqual(requests[0], {**pilot.empty_notebook(), "recent_actions": []})
        self.assertEqual(requests[2]["findings"], requests[3]["findings"])
        self.assertEqual(requests[2]["current_plan"], requests[3]["current_plan"])
        self.assertIn("rejected", requests[3]["recent_actions"][-1])
        self.assertEqual(requests[4]["findings"], requests[2]["findings"])
        last = [e["notebook"] for e in events if e["event"] == "dispatch"][-1]
        self.assertEqual(last, {"current_plan": "Revise plan.", "findings": [
            None, {"text": "Second observation.", "written_turn": 2}, None, None]})

    def test_cli_traces_each_handshake_before_retry_or_post(self):
        # Only DNS, TCP, TLS and the game are simulated. Run the real CLI,
        # HTTP serializer, retry loop and flushed JSONL sink for all three cases.
        endpoints = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.0.2.1", 443)),
                     (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2001:db8::1", 443, 0, 0))]
        for failures in (0, 1, 2):
            with self.subTest(failures=failures), TemporaryDirectory() as tmp:
                game = Game()
                project = Path(tmp)
                streams = []

                def attempts_on_disk():
                    trace = next((project / "runs").glob("*.jsonl"))
                    return [r for r in map(json.loads, trace.read_text().splitlines())
                            if r["event"] == "connection_attempt"]

                def connect(**kwargs):
                    if streams:
                        self.assertEqual(attempts_on_disk()[0]["outcome"], "failed")
                    endpoint = endpoints[len(streams)]
                    raw = mock_socket(endpoint[0], endpoint[4][0])
                    if failures == 0:
                        # The optional TCP-counter duplicate can fail independently of the live socket.
                        raw.dup.side_effect = OSError(errno.EMFILE, "no spare descriptor")
                    return SyncStream(raw)

                def wrap(context, raw, *, server_hostname):
                    self.assertEqual(server_hostname, "api.openai.com")
                    self.assertTrue(context.check_hostname)
                    tls = mock_socket()
                    streams.append(tls)
                    def handshake():
                        if hasattr(context, "_msg_callback"):
                            msg = ssl._TLSMessageType
                            context._msg_callback(tls, "write", 0, 22, msg.CLIENT_HELLO, b"private-marker")
                        if len(streams) <= failures:
                            raise TimeoutError(errno.ETIMEDOUT, "private-marker")
                        if hasattr(context, "_msg_callback"):
                            context._msg_callback(tls, "read", 0, 22, msg.FINISHED, b"private-marker")
                    handshake()
                    mock_http_reply(tls, response("interact", direction="right", current_plan=None))
                    return tls

                with (patch.object(pilot, "PROJECT", project), patch.object(pilot, "PilotClient", return_value=game),
                      patch.object(pilot, "read_key", return_value="private-marker"),
                      patch("httpcore2.SyncBackend.connect_tcp", side_effect=connect),
                      patch.object(ssl.SSLContext, "wrap_socket", autospec=True, side_effect=wrap),
                      patch("sys.argv", ["pilot.py", "--max-calls", "1"]),
                      redirect_stdout(StringIO()), redirect_stderr(StringIO())):
                    self.assertEqual(pilot.main(), 2 if failures == 2 else 1)
                rows = attempts_on_disk()
                self.assertEqual([r["attempt"] for r in rows], list(range(1, len(streams) + 1)))
                self.assertEqual(len(rows), 1 if failures == 0 else 2)
                for i, r in enumerate(rows):
                    self.assertEqual(r["turn"], 1)
                    self.assertEqual(r["outcome"], "failed" if i < failures else "connected")
                    peer = {"family": endpoints[i][0].name, "address": endpoints[i][4][0]}
                    self.assertEqual(r["peer"], peer)
                    self.assertIn("tls", r["connection_ms"])
                    if failures:
                        self.assertEqual(r["timeout_s"], 45)
                        if hasattr(ssl.SSLContext, "_msg_callback"):
                            messages = r["tls_messages"]
                            self.assertEqual(messages[0]["message"], "CLIENT_HELLO")
                            self.assertEqual(messages[-1]["message"], "CLIENT_HELLO" if i < failures else "FINISHED")
                            self.assertGreaterEqual(messages[0]["elapsed_ms"], 0)
                        self.assertIn(r["tcp_counters"]["status"], ("unavailable", "unsupported"))
                    else:
                        self.assertNotIn("tls_messages", r)
                        self.assertNotIn("tcp_counters", r)
                posts = [call for stream in streams for call in stream.send.call_args_list
                         if bytes(call.args[0]).startswith(b"POST ")]
                self.assertEqual(len(posts), int(failures < 2))
                self.assertEqual(len(game.actions), int(failures < 2))
                self.assertNotIn("private-marker", next((project / "runs").glob("*.jsonl")).read_text())

    def test_interruptions_in_flushed_cli_traces(self):
        # The model and the one failing game command exercise their real transports
        # against fake sockets. The rest of the game is the in-memory farmhouse.
        for scenario in ("headers", "partial_observe", "lost_move", "headers_and_resume", "resume"):
            with self.subTest(scenario=scenario), TemporaryDirectory() as tmp:
                game, live = Game(), pilot.PilotClient(10783)
                private = "private-fixture-marker"
                link = MagicMock()
                wire = link.__enter__.return_value
                wire.recv.side_effect = ([private.encode(), TimeoutError(private)]
                                         if scenario == "partial_observe" else [TimeoutError(private)])
                if scenario == "partial_observe":
                    original = game.observe
                    # Time out reading the post-decision world, after two good reads.
                    reads = iter([original, original, live.observe])
                    game.observe = lambda: next(reads)()
                if scenario in ("headers_and_resume", "resume"):
                    game.resume_game = live.resume_game
                if scenario == "lost_move":
                    raw = json.loads(game.observe())
                    raw["SurroundingsData"].append({"position": [6, 5]})
                    game.observe = lambda: json.dumps(raw)
                    game.move_offset = live.move_offset
                with (patch.object(pilot, "PROJECT", Path(tmp)),
                      patch.object(pilot, "read_key", return_value=private),
                      patch.object(pilot, "PilotClient", return_value=game),
                      patch("parsnip.socket.create_connection", return_value=link),
                      patch("httpcore2.SyncBackend.connect_tcp") as https,
                      patch.object(ssl.SSLContext, "wrap_socket") as wrap,
                      patch("sys.argv", ["pilot.py", "--max-calls", "1"]),
                      redirect_stdout(StringIO()), redirect_stderr(StringIO())):
                    conn = mock_socket()
                    https.return_value = SyncStream(mock_socket())
                    wrap.return_value = conn
                    if scenario.startswith("headers"):
                        conn.recv.side_effect = TimeoutError(private)
                    else:
                        mock_http_reply(conn, response("move", dx=1, dy=0, current_plan=None))
                    self.assertEqual(pilot.main(), 2)
                text = next((Path(tmp) / "runs").glob("*.jsonl")).read_text()
                self.assertNotIn(private, text)
                rows = [json.loads(line) for line in text.splitlines()]
                failures = [r for r in rows if r["event"] == "interruption"]
                expected = {
                    "headers": [("OpenAI", "responses.create", "response_headers")],
                    "partial_observe": [("StarDojo", "observe_v2", "receive")],
                    "lost_move": [("StarDojo", "move_relative", "receive")],
                    "resume": [("StarDojo", "resume", "receive")],
                    "headers_and_resume": [("OpenAI", "responses.create", "response_headers"),
                                           ("StarDojo", "resume", "receive")],
                }
                self.assertEqual([(r["service"], r["operation"], r["stage"]) for r in failures], expected[scenario])
                for r in failures:
                    self.assertEqual(r["turn"], 1)
                    self.assertEqual(r["error"], "TimeoutError")
                    self.assertTrue(r["utc"].endswith("+00:00"))
                    self.assertGreaterEqual(r["elapsed_s"], 0)
                    self.assertEqual(r["timeout_s"], 45 if r["service"] == "OpenAI" else 30)
                self.assertEqual(rows[-1]["outcome"], "interrupted")
                self.assertEqual(rows[-1]["summary"]["calls_attempted"], 1)
                events = [r["event"] for r in rows]
                if scenario == "headers":
                    self.assertEqual(events[-3:], ["interruption", "clock_resume", "end"])
                elif scenario == "partial_observe":
                    self.assertEqual(failures[0]["reply_bytes"], len(private))
                elif scenario == "lost_move":
                    self.assertEqual(events[-3:], ["dispatch", "interruption", "end"])
                    self.assertEqual(failures[0]["command_outcome"], "unknown")
                    wire.sendall.assert_called_once_with(b"move_relative%1%0")
                elif scenario == "resume":
                    self.assertEqual(events[-3:], ["response", "interruption", "end"])
                else:
                    self.assertEqual(events[-3:], ["interruption", "interruption", "end"])
                    self.assertIn("OpenAI", rows[-1]["reason"])
                posts = [c for c in conn.send.call_args_list if bytes(c.args[0]).startswith(b"POST ")]
                self.assertEqual(len(posts), 1)

    @patch("baseline.TimedHTTPSConnection")
    def test_open_map_attaches_one_image_and_menu_rules_still_apply(self, connect):
        # Inspect the serialized request at the HTTP boundary without making a paid call.
        game, events = Game(), []
        png = b"map image fixture"
        game.open_map = lambda: setattr(game, "menu", {"type": "Map"})
        game.exit_menu = lambda: setattr(game, "menu", {"type": "No Menu"})
        game.map_png = Mock(return_value=png)
        conn = connect.return_value
        result = conn.getresponse.return_value
        result.status = 200
        actions = [response("open_map", current_plan=None), response("move", dx=0, dy=1, current_plan=None),
                   response("close_menu", current_plan=None), response("wait", seconds=1, current_plan=None)]
        result.read.side_effect = [json.dumps(a).encode() for a in actions]
        with TemporaryDirectory() as directory:
            run_pilot(game, partial(request_action, key="dummy", tools=pilot.TOOLS),
                      events.append, limit=4, delay=lambda _: None, map_archive=Path(directory) / "map-images")
            meta = next(e["map_image"] for e in events if "map_image" in e)
            self.assertEqual((Path(directory) / meta["file"]).read_bytes(), png)
        inputs = [json.loads(call.args[2])["input"] for call in conn.request.call_args_list]
        self.assertEqual([isinstance(i, str) for i in inputs], [True, False, True, True])
        text, image = inputs[1][0]["content"]
        self.assertEqual(json.loads(text["text"])["world"]["menu"]["type"], "Map")
        self.assertEqual(image, {"type": "input_image", "detail": "high",
                                 "image_url": "data:image/png;base64," + base64.b64encode(png).decode()})
        self.assertEqual(json.loads(inputs[-1])["world"]["menu"]["type"], "No Menu")
        self.assertEqual([e["turn"] for e in events if "map_image" in e], [2])
        self.assertEqual([e["rejected"] for e in events if e["event"] == "rejected"], ["A menu is open."])
        game.map_png.assert_called_once()

    def test_can_level_survives_projection_even_when_unselected_and_empty(self):
        raw = json.loads(Game().observe())
        can = {"Name": "Watering Can", "Quantity": 1}
        raw["Player"]["Inventory"].append(can)
        for level in (None, 0, 40, 39):
            if level is not None:
                can["WaterLeft"] = level
            slot = pilot.view(raw)["inventory"][1]
            self.assertEqual(slot["quantity"], 1)
            if level is None:
                self.assertNotIn("water_left", slot)
            else:
                self.assertEqual(slot["water_left"], level)
        self.assertNotIn("water_left", pilot.view(raw)["inventory"][0])

    def test_targeted_tile_is_named_and_an_empty_result_is_explicit(self):
        # An empty effects dict could mean "nothing there", "wrong tile" or "the game failed".
        # Naming the target and flagging no change removes the first two ambiguities.
        floor = {"location": "SeedShop", "position": [8, 23], "facing": "right",
                 "tiles": [{"position": [8, 22], "static_passable": True}]}
        turned = {**floor, "facing": "up"}
        effects = pilot.describe_target({"facing": "up"}, floor, turned, "up")
        self.assertEqual(effects, {"facing": "up", "no_observed_change": True,
                                   "target": {"position": [8, 22], "facts": {"static_passable": True},
                                              "changed": False}})
        # A tile outside the listed tiles has unknown facts, which differs from a bare tile.
        unlisted = pilot.describe_target({}, floor, floor, "left")
        self.assertIsNone(unlisted["target"]["facts"])
        self.assertTrue(unlisted["no_observed_change"])

    def test_target_after_an_area_change_reports_only_what_was_aimed_at(self):
        # Facts in a new area cannot show whether the old target changed.
        porch = {"location": "Farm", "position": [64, 15], "facing": "up",
                 "tiles": [{"position": [64, 14], "door": "Farmhouse"}]}
        inside = {"location": "FarmHouse", "position": [3, 11], "facing": "up", "tiles": []}
        effects = pilot.describe_target({"location": "FarmHouse"}, porch, inside, "up")
        self.assertEqual(effects["target"], {"position": [64, 14], "facts": {"door": "Farmhouse"}})
        self.assertNotIn("no_observed_change", effects)

    def test_nondefault_game_reply_is_kept_as_the_action_result(self):
        # The mod answers "Message received" by default; anything else is an explicit outcome.
        state = {"menu": {"type": "No Menu"}}
        for reply, expected in (("Message received", {}), (None, {}),
                                ("nothing_selected_to_ship", {"action_result": "nothing_selected_to_ship"})):
            client = Mock()
            client.interact.return_value = reply
            with self.subTest(reply=reply), patch("pilot.settle", return_value=state):
                _, details = pilot.dispatch(client, "interact", {"direction": "up"}, state, lambda s: None)
                self.assertEqual(details, expected)
                client.interact.assert_called_once_with(0)

    def test_water_tiles_survive_projection(self):
        # The guide says the can refills from adjacent water, so water must be observable.
        # Raw tile_properties render the game's "T" flag as "True"; only that flag marks water.
        raw = json.loads(Game().observe())
        raw["SurroundingsData"] = [
            {"position": [5, 4], "tile_properties": "Water: True; ", "static_passable": False},
            {"position": [5, 6], "tile_properties": "Diggable: True; "},
            {"position": [6, 5], "tile_properties": "Water: False; "}]
        tiles = {tuple(t["position"]): t for t in pilot.view(raw)["tiles"]}
        self.assertIs(tiles[(5, 4)]["water"], True)
        self.assertNotIn("water", tiles[(5, 6)])
        self.assertNotIn("water", tiles[(6, 5)])

    def test_voluntary_sleep_and_note_survive_to_day_four_without_a_fourth_day_action(self):
        # The fake model decides to sleep early. A fully played date horizon requires no reward.
        game = Game()
        events = []
        def decide(inputs):
            self.assertTrue(game.paused)
            if game.menu["type"] == "No Menu":
                if game.day > 1:
                    self.assertEqual(inputs["notebook"]["current_plan"], "I chose an early bedtime.")
                return response("interact", direction="right", current_plan="I chose an early bedtime.")
            return response("choose_option", index=1, current_plan=None)
        outcome = run_pilot(game, decide, events.append, limit=6, delay=lambda _: None)
        self.assertEqual(outcome, "completed")
        self.assertEqual(game.day, 4)
        self.assertFalse(game.paused)
        self.assertEqual(len(game.actions), 6)
        self.assertFalse(any(d == 4 for _, d in game.actions))
        totals = pilot.summarize(events)
        self.assertEqual(totals["calls_attempted"], 6)
        self.assertEqual(list(totals["days"]), [1, 2, 3])
        for day in totals["days"].values():
            self.assertEqual(day["night_ending"], "selected_sleep")
            self.assertEqual(day["last_note"], "I chose an early bedtime.")

    def test_wrong_save_spends_zero_calls(self):
        # Spring 2 in the farmhouse looks playable but is not the requested experiment.
        game, decide = Game(), Mock()
        game.day = 2
        with self.assertRaisesRegex(TrialError, "Spring 1"):
            run_pilot(game, decide, lambda _: None)
        decide.assert_not_called()
        self.assertFalse(game.actions)

    def test_bad_slot_consumes_budget_without_moving_or_advancing(self):
        # A malformed integer (JSON true) must never select inventory slot 1.
        game, events = Game(), []
        decide = Mock(return_value=response("choose_item", slot_index=True, current_plan=None))
        self.assertEqual(run_pilot(game, decide, events.append, limit=121), "budget_exhausted")
        self.assertEqual(decide.call_count, 121)
        self.assertEqual(len([e for e in events if e["event"] == "rejected"]), 121)
        self.assertFalse(game.actions)
        self.assertEqual(pilot.summarize(events)["last_observed"]["day"], 1)

    def test_provider_exception_or_ctrl_c_restores_clock(self):
        # A connection failure or operator stop can happen while the game is paused.
        for error in (TimeoutError(), KeyboardInterrupt()):
            game = Game()
            with self.assertRaises(type(error)):
                run_pilot(game, Mock(side_effect=error), lambda _: None)
            self.assertFalse(game.paused)
            self.assertFalse(game.actions)

    def test_lost_game_reply_is_logged_before_dispatch_and_never_replayed(self):
        # The game may have applied the interaction before losing its reply.
        game, events = Game(), []
        game.interact = Mock(side_effect=ConnectionError())
        with self.assertRaises(ConnectionError):
            run_pilot(game, Mock(return_value=response("interact", direction="down", current_plan=None)), events.append)
        game.interact.assert_called_once_with(2)
        self.assertEqual(events[-1]["event"], "dispatch")

    def test_model_can_decline_sleep(self):
        # The runner must respect No and cannot auto-sleep to satisfy the deadline.
        game = Game()
        game.menu = {"type": "DialogueBox", "dialogues": ["Go to sleep for the night?"], "responses": [
            {"responseKey": "Yes"}, {"responseKey": "No"}]}
        before = pilot.observe(game)
        # This mock ignores every press, like the real game on a fresh question. Since
        # 2026-11-24 an answer that visibly did nothing is pressed once more, and only once.
        game.choose_option = Mock()
        after, detail = pilot.dispatch(game, "choose_option", {"index": 2}, before, lambda _: None)
        self.assertEqual(game.choose_option.call_args_list, [((2,),), ((2,),)])
        self.assertEqual(after["day"], 1)
        self.assertNotIn("sleep_selected", detail)

    def test_same_sleep_prompt_is_confirmed_at_most_twice(self):
        # Match the behavior observed live: the first press only renders the question.
        game = Game()
        game.interact(1)
        before = pilot.observe(game)
        ordinary = game.choose_option
        game.choose_option = Mock()
        def answer_on_second(index):
            if game.choose_option.call_count == 2:
                ordinary(index)
        game.choose_option.side_effect = answer_on_second
        after, detail = pilot.dispatch(game, "choose_option", {"index": 1}, before, lambda _: None)
        self.assertEqual(after["day"], 2)
        self.assertTrue(detail["same_sleep_question_confirmed_twice"])

    def test_local_observation_only_and_crops_report_water(self):
        # Nearby entities describe this world. A distant building and raw save metadata stay local.
        raw = json.loads(Game().observe())
        raw["Buildings"] = [{"name": "private-distant", "doorPosition": "15, 12"}]
        raw["Exits"] = [{"target": "Farm", "position": "5, 5"}]
        raw["Crops"] = [{"position": "5, 5", "isWatered": True}]
        view = pilot.view(raw)
        self.assertNotIn("private", json.dumps(view))
        self.assertTrue(view["tiles"][0]["watered"])
        self.assertEqual(view["tiles"][0]["exit"], "Farm")

    def test_only_a_ready_crop_is_marked_ready_to_harvest(self):
        # The six baseline episodes harvested by accident, because a mature crop looked
        # the same as a seedling. The mod now reports the game's own readiness test. The
        # tile must carry it when true and stay unmarked when false, so an unready crop
        # is never shown as ready.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": False, "ready_for_harvest": True}]
        self.assertIs(pilot.view(raw)["tiles"][0]["ready_to_harvest"], True)
        raw["Crops"] = [{"position": "5, 5", "isWatered": False, "ready_for_harvest": False}]
        self.assertNotIn("ready_to_harvest", pilot.view(raw)["tiles"][0])

    def test_a_crop_record_without_the_readiness_flag_projects_as_before(self):
        # Builds before November 25 and every archived trace have no readiness flag.
        # Absent means not reported. It must not be read as ready, and it must not break
        # replaying an old observation.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": True}]
        tile = pilot.view(raw)["tiles"][0]
        self.assertNotIn("ready_to_harvest", tile)
        self.assertTrue(tile["watered"])

    def test_a_readiness_flag_that_is_not_a_boolean_is_refused(self):
        # A truthy string such as "False" would otherwise mark an unready crop as ready
        # and send the model to harvest nothing.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": True, "ready_for_harvest": "False"}]
        with self.assertRaises(pilot.TrialError):
            pilot.view(raw)

    def test_a_growing_crop_shows_its_growth_stage(self):
        # In the first intervention two episodes skipped watering and could not see
        # that their crops had stopped advancing. The stage is what a player reads from
        # the crop's sprite. It must appear on a growing crop, with the crop's own total.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": True, "ready_for_harvest": False,
                         "current_phase": 2, "growth_phases": 4}]
        self.assertEqual(pilot.view(raw)["tiles"][0]["growth_stage"], "2 of 4")

    def test_a_ready_or_dead_crop_shows_no_growth_stage(self):
        # A ready crop already carries ready_to_harvest, and a second field saying
        # "4 of 4" would add nothing. A dead crop will never advance, so a stage on it
        # would read as progress that cannot continue.
        raw = json.loads(Game().observe())
        crop = {"position": "5, 5", "isWatered": True, "current_phase": 4, "growth_phases": 4}
        raw["Crops"] = [{**crop, "ready_for_harvest": True}]
        self.assertNotIn("growth_stage", pilot.view(raw)["tiles"][0])
        raw["Crops"] = [{**crop, "current_phase": 1, "ready_for_harvest": False, "isDead": True}]
        self.assertNotIn("growth_stage", pilot.view(raw)["tiles"][0])

    def test_a_crop_record_without_the_phase_count_shows_no_growth_stage(self):
        # Builds before the growth build and every archived trace send current_phase
        # without the total. A bare stage has no scale, so nothing is shown and old
        # observations replay as before.
        raw = json.loads(Game().observe())
        raw["Crops"] = [{"position": "5, 5", "isWatered": True, "current_phase": 2}]
        self.assertNotIn("growth_stage", pilot.view(raw)["tiles"][0])

    def test_a_malformed_growth_stage_is_refused(self):
        # A stage the game cannot produce (a non-integer, a negative, a stage past the
        # total or a total of zero) means the mod and runner disagree. Showing it would
        # give the model a false picture of the crop, so the observation is refused.
        raw = json.loads(Game().observe())
        for phase, total in ((True, 4), ("2", 4), (2, "4"), (-1, 4), (5, 4), (0, 0), (None, 4)):
            with self.subTest(phase=phase, total=total):
                raw["Crops"] = [{"position": "5, 5", "isWatered": True, "ready_for_harvest": False,
                                 "current_phase": phase, "growth_phases": total}]
                with self.assertRaises(pilot.TrialError):
                    pilot.view(raw)

    def test_wrong_tile_is_visible_in_effects(self):
        # Compare absolute positions so that a wrong-side hoe hit remains visible to Luna.
        before = pilot.observe(Game())
        after = json.loads(json.dumps(before))
        after["tiles"][0]["terrain"] = "HoeDirt"
        self.assertEqual(pilot.changes(before, after)["changed_tiles"], after["tiles"])

    def test_local_collision_preserves_blocked_open_and_unmeasured_tiles(self):
        raw = json.loads(Game().observe())
        raw["SurroundingsData"] = [
            {"position": [5, 5], "building_info": "Farmhouse", "static_passable": True},
            {"position": [5, 6], "static_passable": False},
            {"position": [5, 7]}, {"position": [15, 5], "static_passable": True}]
        tiles = pilot.view(raw)["tiles"]
        self.assertEqual(tiles, [
            {"position": [5, 5], "building": "Farmhouse", "static_passable": True},
            {"position": [5, 6], "static_passable": False}, {"position": [5, 7]}])

    def test_nearby_exit_without_terrain_is_visible_and_selectable_on_different_maps(self):
        # Warps can lie beyond either edge of the map's terrain grid.
        for location, origin, offset, target in (
                ("FarmHouse", (3, 11), (0, 1), "Farm"),
                ("Farm", (40, 1), (0, -2), "Backwoods")):
            with self.subTest(location=location):
                raw = json.loads(Game().observe())
                x, y = origin
                dx, dy = offset
                warp = [x + dx, y + dy]
                raw["Player"].update(Location=location, Position={"X": x, "Y": y})
                raw["SurroundingsData"] = [{"position": list(origin)}]
                raw["Exits"] = [{"target": target, "position": f"{warp[0]}, {warp[1]}"},
                               {"target": "Distant", "position": f"{x + 4}, {y}"}]
                state = pilot.view(raw)
                self.assertEqual(state["tiles"], [{"position": list(origin)}, {"position": warp, "exit": target}])
                self.assertEqual(pilot.validate(response("move", dx=dx, dy=dy, current_plan=None), state),
                                 ("move", {"dx": dx, "dy": dy}, None, []))
                for unseen in (1, 4):
                    with self.assertRaises(ValueError):
                        pilot.validate(response("move", dx=unseen, dy=0, current_plan=None), state)

    def test_area_boundary_refuses_only_exits_that_leave_the_allowed_areas(self):
        # The farm stage keeps the farmer on Farm and FarmHouse. The crossing between those two
        # must stay open, and a run with no boundary must accept every exit as before.
        allowed = ("Farm", "FarmHouse")
        for location, target, permitted in (("FarmHouse", "Farm", True), ("Farm", "FarmHouse", True),
                                            ("Farm", "BusStop", False), ("Farm", "FarmCave", False)):
            with self.subTest(location=location, target=target):
                raw = json.loads(Game().observe())
                raw["Player"]["Location"] = location
                raw["Exits"] = [{"target": target, "position": "6, 5"}]
                state = pilot.view(raw)
                move = response("move", dx=1, dy=0, current_plan=None)
                self.assertEqual(pilot.validate(move, state)[0], "move")
                if permitted:
                    self.assertEqual(pilot.validate(move, state, allowed_areas=allowed)[0], "move")
                else:
                    with self.assertRaisesRegex(ValueError, f"exit to {target} is closed"):
                        pilot.validate(move, state, allowed_areas=allowed)

    def test_refused_exit_sends_no_move_and_is_reported_to_the_model(self):
        # A refusal must cost the model a turn and tell it why, without the game ever
        # receiving the move. Otherwise the boundary would be a silent no-op or a real crossing.
        game = Game()
        game.move_offset = Mock()
        base = game.observe
        def observe():
            raw = json.loads(base())
            raw["Exits"] = [{"target": "BusStop", "position": "6, 5"}]
            return json.dumps(raw)
        game.observe = observe
        seen, events = [], []
        def decide(inputs):
            seen.append(inputs["notebook"]["recent_actions"])
            return response("move", dx=1, dy=0, current_plan=None)
        outcome = run_pilot(game, decide, events.append, limit=2, delay=lambda _: None,
                            allowed_areas=("Farm", "FarmHouse"))
        self.assertEqual(outcome, "budget_exhausted")
        game.move_offset.assert_not_called()
        self.assertEqual(seen[1], [{"turn": 1, "rejected": "The exit to BusStop is closed. "
                                    "This episode is limited to Farm and FarmHouse."}])
        self.assertEqual([e["event"] for e in events].count("rejected"), 2)

    def test_leaving_the_allowed_areas_stops_the_episode_with_the_evidence_recorded(self):
        # The pre-dispatch refusal reads tile labels. If the farmer leaves anyway (an unlabelled
        # warp, a door, a game event), the runner must stop instead of measuring play elsewhere.
        game, events = Game(), []
        def interact(direction):
            game.location = "BusStop"
        game.interact = interact
        decide = Mock(return_value=response("interact", direction="right", current_plan=None))
        with self.assertRaisesRegex(TrialError, "outside the allowed areas") as caught:
            run_pilot(game, decide, events.append, limit=5, delay=lambda _: None,
                      allowed_areas=("Farm", "FarmHouse"))
        self.assertEqual(caught.exception.boundary_breach, {"location": "BusStop", "allowed": ["Farm", "FarmHouse"]})
        self.assertEqual(decide.call_count, 1)
        self.assertFalse(game.paused)
        # The observed event precedes the stop, so the trace shows where the farmer ended up.
        self.assertEqual(events[-1]["event"], "observed")
        self.assertEqual(events[-1]["state"]["location"], "BusStop")
        self.assertEqual(pilot.failure_event(caught.exception, 1)["boundary_breach"]["location"], "BusStop")

    def test_no_boundary_by_default(self):
        # Existing callers pass no allowed areas and must be free to change area.
        game = Game()
        def interact(direction):
            game.location = "BusStop"
        game.interact = interact
        decide = Mock(return_value=response("interact", direction="right", current_plan=None))
        self.assertEqual(run_pilot(game, decide, lambda _: None, limit=2, delay=lambda _: None), "budget_exhausted")

    def test_blocked_move_reports_actual_position_and_no_fallback(self):
        game = Game()
        game.move_offset = Mock(return_value="False")
        before = pilot.observe(game)
        before["tiles"].append({"position": [6, 5]})
        name, args, _, _ = pilot.validate(response("move", dx=1, dy=0, current_plan=None), before)
        after, details = pilot.dispatch(game, name, args, before, lambda _: None)
        self.assertEqual(after["position"], before["position"])
        self.assertEqual(details["path_reply"], "False")
        game.move_offset.assert_called_once_with(1, 0)

    def test_fourth_day_detected_before_dispatch(self):
        # Day rollover between resume and dispatch discards even a valid pending action.
        game = Game()
        decide = Mock(return_value=response("interact", direction="right", current_plan=None))
        orig_resume = game.resume_game
        def resume():
            orig_resume()
            game.day += 1
        game.resume_game = resume
        events = []
        self.assertEqual(run_pilot(game, decide, events.append, limit=3), "completed")
        self.assertFalse(game.actions)
        self.assertEqual(pilot.summarize(events)["days"][3]["night_ending"], "unknown")

    def test_longer_episode_plays_through_day_six_and_stops_on_the_seventh_morning(self):
        # The farm stage runs six days. Days 4 to 6 must be playable, and their record must
        # reach the summary, or a harvest on Spring 5 would be invisible to the evaluator.
        game, events = Game(), []
        def decide(inputs):
            if game.menu["type"] == "No Menu":
                return response("interact", direction="right", current_plan="Sleep.")
            return response("choose_option", index=1, current_plan=None)
        outcome = run_pilot(game, decide, events.append, limit=12, delay=lambda _: None, stop_day=7)
        self.assertEqual(outcome, "completed")
        self.assertEqual(game.day, 7)
        self.assertEqual(len(game.actions), 12)
        self.assertFalse(any(d == 7 for _, d in game.actions))
        totals = pilot.summarize(events, stop_day=7)
        self.assertEqual(list(totals["days"]), [1, 2, 3, 4, 5, 6])
        self.assertEqual(totals["days"][6]["night_ending"], "selected_sleep")

    def test_stop_day_defaults_to_the_fourth_morning(self):
        # Existing three-day callers pass no stop day and must keep their exact behavior,
        # including the summary that leaves the arrival morning out of the played days.
        self.assertIs(pilot.calendar({"year": 1, "season": "spring", "day": 4}, 3), True)
        self.assertIs(pilot.calendar({"year": 1, "season": "spring", "day": 4}, 3, stop_day=7), False)
        with self.assertRaisesRegex(TrialError, "calendar"):
            pilot.calendar({"year": 1, "season": "spring", "day": 5}, 4)

    def test_calendar_still_rejects_a_skipped_or_out_of_range_day(self):
        # A longer horizon must not weaken the wrong-save guard: days advance one at a time
        # and never pass the stop day.
        for day, previous in ((6, 4), (8, 7), (2, 3)):
            with self.assertRaisesRegex(TrialError, "calendar"):
                pilot.calendar({"year": 1, "season": "spring", "day": day}, previous, stop_day=7)
        with self.assertRaises(ValueError):
            run_pilot(Game(), Mock(), lambda _: None, stop_day=1)

    def test_six_day_cap_is_accepted_and_one_more_is_refused(self):
        # The farm stage allows 1,200 decisions for each of six days. The runner must take
        # that cap, show it to the model as the true limit, and still refuse a larger one.
        game, requests = Game(), []
        def decide(inputs, **_):
            requests.append(inputs)
            raise TrialError("stop after the first request")
        with self.assertRaisesRegex(TrialError, "first request"):
            run_pilot(game, decide, lambda _: None, limit=7200, delay=lambda _: None)
        self.assertEqual(requests[0]["call_limit"], 7200)
        with self.assertRaisesRegex(ValueError, "7200"):
            run_pilot(game, Mock(), lambda _: None, limit=7201)
        # The command line keeps its own, older default and range.
        self.assertEqual(pilot.CALL_LIMIT, 4500)

    def test_cli_with_fake_provider_writes_parseable_trace_and_daily_summary(self):
        # Exercise the real CLI and file writer while replacing only the game and paid endpoint.
        game = Game()
        with TemporaryDirectory() as temporary:
            project = Path(temporary)
            env = project / ".env"
            env.write_text("OPENAI_API_KEY=dummy-test-secret\n", encoding="utf-8")
            with (patch.object(pilot, "PROJECT", project), patch.object(pilot, "PilotClient", return_value=game),
                  patch.object(pilot.PilotProvider, "request_action", return_value=response("interact", direction="right",
                                current_plan="Explore.")) as api,
                  patch("sys.argv", ["pilot.py", "--env-file", str(env), "--max-calls", "1"]),
                  redirect_stdout(StringIO())):
                self.assertEqual(pilot.main(), 1)
            text = next((project / "runs").glob("*.jsonl")).read_text()
            rows = [json.loads(line) for line in text.splitlines()]
            self.assertNotIn("dummy-test-secret", text)
            self.assertEqual(api.call_args.kwargs["tools"], pilot.TOOLS)
            self.assertEqual(rows[-1]["summary"]["days"]["1"]["actions"], {"interact": 1})
            self.assertEqual(rows[-1]["outcome"], "budget_exhausted")

    def test_read_only_check_uses_neither_key_nor_provider(self):
        # Check-start is usable before setting up any paid connection.
        with (patch.object(pilot, "PilotClient", return_value=Game()), patch.object(pilot, "read_key") as key,
              patch.object(pilot.PilotProvider, "request_action") as api, patch("sys.argv", ["pilot.py", "--check-start"]),
              redirect_stdout(StringIO())):
            self.assertEqual(pilot.main(), 0)
            key.assert_not_called()
            api.assert_not_called()

    def test_visible_menu_options_match_star_dojo_index_conventions(self):
        # StarDojo buys with one-based options, but its chest command directly indexes the stack.
        game = Game()
        game.choose_option, game.take_stack = Mock(), Mock()
        for menu in ({"type": "ShopMenu", "shopMenuData": [{"name": "Seeds", "price": 20}]},
                     {"type": "Chest", "ItemsInChest": [{"Name": "Seeds", "Quantity": 15}]}):
            game.menu = menu
            before = pilot.observe(game)
            with self.assertRaises(ValueError):
                pilot.validate(response("choose_option", index=2, current_plan=None), before)
            pilot.dispatch(game, "choose_option", {"index": 1}, before, lambda _: None)
        game.choose_option.assert_called_once_with(1, 1)
        game.take_stack.assert_called_once_with(0, 15)


if __name__ == "__main__":
    unittest.main()
