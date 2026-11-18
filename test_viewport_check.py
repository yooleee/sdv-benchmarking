"""Check synchronized capture integrity and screen-coordinate overlays without a game."""

import base64
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from PIL import Image

from test_viewport import viewport_raw
from parsnip import TrialError
import viewport_check as check


def bundle():
    """Return a tiny valid rendered bundle for integrity and overlay checks."""
    raw = viewport_raw()
    raw["Observation"]["capture_phase"] = "rendered"
    image = Image.new("RGB", (128, 129), (20, 30, 40))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    png = buffer.getvalue()
    return {"observation": raw, "image": {"capture_id": "fixture-1", "phase": "rendered",
            "width": 128, "height": 129, "sha256": sha256(png).hexdigest(),
            "png": base64.b64encode(png).decode()}}, png


class CaptureTests(unittest.TestCase):
    def test_bundle_binds_state_identity_dimensions_and_png_bytes(self):
        # Each inconsistency could pair valid-looking terrain with the wrong image.
        original, png = bundle()
        world, actual = check.validate_bundle(original)
        self.assertEqual(actual, png)
        self.assertEqual(world["coverage"]["capture_phase"], "rendered")
        for key, value in (("capture_id", "other-frame"), ("width", 129),
                           ("sha256", "0" * 64), ("phase", "update")):
            altered = deepcopy(original)
            altered["image"][key] = value
            with self.subTest(key=key), self.assertRaises(TrialError):
                check.validate_bundle(altered)
        with self.assertRaises(TrialError):
            check.validate_bundle({"error": "frame_changed"})

    def test_overlay_uses_world_zoom_not_ui_scale(self):
        # Tile (9,6) starts at world offset (64,128). UI scale must not shift it.
        world, _ = check.validate_bundle(bundle()[0])
        world["coverage"].update(zoom=.75, ui_scale=1.25)
        self.assertEqual(check.tile_rectangle(world["coverage"], [9, 6]), (48, 96, 96, 144))

    def test_overlay_and_report_preserve_the_raw_frame(self):
        # The last row is a one-pixel sliver, and the offscreen column is absent.
        raw, png = bundle()
        world, _ = check.validate_bundle(raw)
        overlay, report = check.render_overlay(world, png)
        self.assertEqual(report["ground_tiles"], 6)
        self.assertEqual(report["partial_tiles"], [[8, 6], [9, 6]])
        self.assertEqual(report["boundary_exits"], [])
        self.assertEqual(Image.open(BytesIO(png)).getpixel((1, 1)), (20, 30, 40))
        self.assertEqual(overlay.width, 128)

    def test_capture_retries_frame_race_and_writes_revalidatable_artifacts(self):
        # The local transport simulates a draw race, followed by a stable frame.
        client = Mock()
        client._post_message.side_effect = [json.dumps({"error": "frame_changed"}),
                                            json.dumps(bundle()[0])]
        with TemporaryDirectory() as temp:
            directory = Path(temp) / "capture"
            report = check.capture(client, directory, keep_paused=True)
            self.assertEqual(report["attempts"], 2)
            saved = json.loads((directory / "capture.json").read_text())
            saved["image"]["png"] = base64.b64encode((directory / "frame.png").read_bytes()).decode()
            self.assertEqual(check.validate_bundle(saved)[1], bundle()[1])
            client.resume_game.assert_not_called()
            with self.assertRaises(FileExistsError):
                check.capture(client, directory)

    def test_capture_failures_release_pause_and_bound_race_retries(self):
        # Retaining pause is permitted only after success, even when requested.
        for error, attempts in (("frame_changed", 3), ("capture_timeout", 1)):
            client = Mock()
            client._post_message.return_value = json.dumps({"error": error})
            with self.subTest(error=error), TemporaryDirectory() as temp:
                directory = Path(temp) / "capture"
                with self.assertRaises(TrialError):
                    check.capture(client, directory, keep_paused=True)
                self.assertFalse(directory.exists())
                self.assertEqual(client._post_message.call_count, attempts)
                client.resume_game.assert_called_once()

    def test_capture_rejects_a_different_observation_mode(self):
        # A valid viewport frame must not silently replace the requested control.
        client = Mock()
        client._post_message.return_value = json.dumps(bundle()[0])
        with TemporaryDirectory() as temp:
            directory = Path(temp) / "capture"
            with self.assertRaisesRegex(TrialError, "mode"):
                check.capture(client, directory, mode="radius3")
            self.assertFalse(directory.exists())
            client.resume_game.assert_called_once()


if __name__ == "__main__":
    unittest.main()
