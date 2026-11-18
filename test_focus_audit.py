"""Offline checks for the macOS auditor's launch and unavailable-target contracts."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "requires macOS and Swift")
class FocusAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.binary = Path(work.name) / "focus_audit"
        subprocess.run(["swiftc", "-swift-version", "6", "-warnings-as-errors",
                        "-module-cache-path", work.name, str(Path(__file__).with_name("focus_audit.swift")),
                        "-o", cls.binary], check=True)

    def test_requires_positive_observation_duration(self):
        result = subprocess.run([self.binary, str(os.getpid()), "0"], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")

    def test_non_game_pid_is_unknown(self):
        result = subprocess.run([self.binary, str(os.getpid()), "1"], capture_output=True)
        self.assertEqual(result.returncode, 1)
        row = json.loads(result.stdout)
        self.assertEqual((row["pid"], row["event"], row["focus"], row["reason"]),
                         (os.getpid(), "end", "unknown", "target_unavailable"))
        self.assertTrue(row["utc"].endswith("Z"))

    def test_one_shot_check_refuses_a_non_game_process(self):
        # A live PID alone is insufficient evidence of the intended foreground game.
        result = subprocess.run([self.binary, "--check", str(os.getpid())], capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["reason"], "target_unavailable")
