from pathlib import Path
from types import SimpleNamespace
import unittest

from cleanup import cleanup_resources


class CleanupTests(unittest.TestCase):
    def exercise(self, failure):
        calls = []

        def command(args, check):
            calls.append(args)
            if failure == "stop" and args[1] == "stop":
                raise TimeoutError("stop timeout")
            return SimpleNamespace(returncode=1 if failure == "remove" and args[1] == "rm" else 0)

        def inspect(name):
            if failure == "inspect":
                raise RuntimeError("diagnostic failed")
            return {}

        result = cleanup_resources(["owned-first", "owned-partial"], "owned-network",
                                   command, inspect, lambda *args: None, Path("output"))
        self.assertEqual([args[-1] for args in calls if args[1] == "rm"],
                         ["owned-partial", "owned-first"])
        self.assertEqual(calls[-1], ["docker", "network", "rm", "owned-network"])
        self.assertEqual(len(result), 3)
        if failure:
            self.assertTrue(any(x.get("errors") or x.get("removeExitCode") for x in result))

    def test_partial_startup_only_removes_registered_resources(self):
        self.exercise(None)

    def test_diagnostic_failure_still_removes_resources(self):
        self.exercise("inspect")

    def test_stop_timeout_still_removes_resources(self):
        self.exercise("stop")

    def test_failed_removal_is_reported_and_other_removals_continue(self):
        self.exercise("remove")
