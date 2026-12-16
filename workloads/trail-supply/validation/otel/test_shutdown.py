"""Shutdown evidence must survive timeout and threshold failures."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from shutdown import stop_application


class ShutdownTests(unittest.TestCase):
    def exercise(self, elapsed, failure=None):
        obj = {"Id": "owned", "Name": "owned", "Image": "sha256:test",
               "Config": {"Labels": {"com.docker.compose.service": "currencyservice"}},
               "State": {"Running": False, "ExitCode": 0, "OOMKilled": False},
               "RestartCount": 0}

        def docker(args, **kwargs):
            value = "{}" if args[0] == "powershell" else "owned" if args[1] == "ps" else json.dumps([obj]) if args[1] == "inspect" else ""
            return subprocess.CompletedProcess(args, 0, value, "")

        def compose(*args):
            self.assertEqual(args, ("stop", "-t", "15", "currencyservice"))
            if failure:
                raise failure

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            with patch("shutdown.subprocess.run", side_effect=docker), \
                    patch("shutdown.time.monotonic", side_effect=[100, 100 + elapsed]):
                if failure:
                    with self.assertRaises(type(failure)):
                        stop_application(compose, {"currencyservice"}, "owned-project", output, "unavailable")
                elif elapsed >= 20:
                    with self.assertRaisesRegex(AssertionError, "shutdown exceeded"):
                        stop_application(compose, {"currencyservice"}, "owned-project", output, "unavailable")
                else:
                    stop_application(compose, {"currencyservice"}, "owned-project", output, "unavailable")
            report = json.loads((output / "shutdown.json").read_text())
            self.assertEqual(report["seconds"], elapsed)
            self.assertEqual(report["services"]["currencyservice"]["state"]["ExitCode"], 0)
            self.assertTrue((output / "events.jsonl").exists())
            self.assertTrue((output / "owned.log").exists())

    def test_normal_shutdown(self):
        self.exercise(7)

    def test_threshold_failure_preserves_evidence(self):
        self.exercise(21)

    def test_command_timeout_preserves_evidence(self):
        self.exercise(30, subprocess.TimeoutExpired("compose", 30))

    def test_interruption_preserves_evidence(self):
        self.exercise(2, KeyboardInterrupt())


if __name__ == "__main__":
    unittest.main()
