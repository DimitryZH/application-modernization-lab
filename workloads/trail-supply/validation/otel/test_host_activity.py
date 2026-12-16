from pathlib import Path
import json
import tempfile
import unittest

from host_activity import wait_for_scout


class HostActivityTests(unittest.TestCase):
    def exercise(self, samples, expected, error=None):
        current = [0]
        seen = iter(samples)

        def read():
            if error:
                raise error
            return next(seen, [123])

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "host-activity.json"
            kwargs = dict(timeout=25, read=read, monotonic=lambda: current[0],
                          sleep=lambda seconds: current.__setitem__(0, current[0] + seconds))
            if expected == "QUIET":
                wait_for_scout(path, **kwargs)
            else:
                with self.assertRaises(type(error) if error else TimeoutError):
                    wait_for_scout(path, **kwargs)
            report = json.loads(path.read_text())
            self.assertEqual(report["status"], expected)
            return report

    def test_waits_for_analysis_to_finish_and_two_quiet_samples(self):
        report = self.exercise([[1], [], [2], [], []], "QUIET")
        self.assertEqual(report["elapsedSeconds"], 20)

    def test_persistent_analysis_times_out_without_pass(self):
        self.exercise([[1]], "INCOMPLETE")

    def test_failed_observation_is_not_quiet(self):
        self.exercise([], "INCOMPLETE", RuntimeError("observation failed"))

    def test_interruption_preserves_wait_evidence(self):
        self.exercise([], "INCOMPLETE", KeyboardInterrupt())
