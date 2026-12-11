"""Failure-path checks without Docker or application changes."""
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

SCRIPT = pathlib.Path(__file__).with_name("run_lifecycle.py")
spec = importlib.util.spec_from_file_location("lifecycle_runner", SCRIPT)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class LifecycleCleanupTests(unittest.TestCase):
    def test_optimized_execution_is_rejected_before_work(self):
        for flags, optimize in [(["-O"], None), (["-OO"], None), ([], "1")]:
            with self.subTest(flags=flags, optimize=optimize):
                env = os.environ.copy()
                env.pop("PYTHONOPTIMIZE", None)
                if optimize:
                    env["PYTHONOPTIMIZE"] = optimize
                # Any subprocess call (including Docker) is an error in this child.
                code = ("import runpy,subprocess; from unittest.mock import patch; "
                        "p=patch('subprocess.run',side_effect=RuntimeError('unexpected external command')); "
                        "p.start(); runpy.run_path(" + repr(str(SCRIPT)) + ",run_name='__main__')")
                child = subprocess.run([sys.executable, *flags, "-c", code],
                                       capture_output=True, text=True, env=env, timeout=10)
                self.assertNotEqual(child.returncode, 0)
                self.assertIn("acceptance assertions must remain enabled", child.stderr)
                self.assertEqual(child.stdout, "")
                self.assertNotIn("unexpected external command", child.stderr)

    def exercise(self, failures=(), initial_status="PASS"):
        with tempfile.TemporaryDirectory() as directory:
            output = pathlib.Path(directory)
            unrelated = output / "unrelated.txt"
            unrelated.write_text("preserve", encoding="utf-8")
            calls = []
            owned = ["current-first", "current-second"]
            if "log_write" in failures:
                (output / "current-second.log").mkdir()

            def command(args, **kwargs):
                calls.append(args)
                if args[:2] == ["docker", "logs"] and args[-1] == "current-second":
                    if "logs_exception" in failures:
                        raise subprocess.TimeoutExpired(args, 1)
                    if "logs_exit" in failures:
                        return types.SimpleNamespace(returncode=1, stdout="unavailable")
                if args[:3] == ["docker", "rm", "-f"] and args[-1] == "current-second":
                    if "remove_exception" in failures:
                        raise OSError("container removal unavailable")
                    if "remove_exit" in failures:
                        return types.SimpleNamespace(returncode=1, stdout="")
                if args[:3] == ["docker", "network", "rm"]:
                    if "network_exception" in failures:
                        raise OSError("network removal unavailable")
                    if "network_exit" in failures:
                        return types.SimpleNamespace(returncode=1, stdout="")
                return types.SimpleNamespace(returncode=0, stdout="diagnostic log")

            def inspect(name):
                calls.append(["inspect", name])
                if name == "current-second" and "inspect" in failures:
                    raise OSError("inspection unavailable")
                return {"name": name}

            def save(name, value):
                if name == "current-second-before-cleanup.json" and "snapshot_write" in failures:
                    raise OSError("snapshot write unavailable")
                (output / name).write_text(json.dumps(value), encoding="utf-8")

            result = {"status": initial_status, "services": {}}
            runner.finalize_run(result, owned, "current-network", command, inspect, save, output)
            summary = json.loads((output / "summary.json").read_text())
            self.assertEqual(summary, result)
            self.assertEqual(summary["status"], "FAIL" if failures else initial_status)
            self.assertEqual(len(summary["cleanup"]), 3)
            self.assertEqual([c[-1] for c in calls if c[:3] == ["docker", "rm", "-f"]],
                             ["current-second", "current-first"])
            self.assertEqual([c[-1] for c in calls if c[:3] == ["docker", "network", "rm"]],
                             ["current-network"])
            self.assertIn(["docker", "logs", "current-second"], calls)
            self.assertIn(["docker", "logs", "current-first"], calls)
            self.assertEqual(unrelated.read_text(), "preserve")
            if failures:
                self.assertTrue(any(entry.get("diagnosticErrors") or entry.get("error")
                                    or entry.get("removeExitCode") != 0 for entry in summary["cleanup"]))

    def test_diagnostic_failures_still_attempt_all_removals_and_save_summary(self):
        for failure in ["inspect", "snapshot_write", "logs_exception", "logs_exit", "log_write"]:
            with self.subTest(failure=failure):
                self.exercise([failure])

    def test_container_removal_failures_do_not_block_other_resources(self):
        for failure in ["remove_exception", "remove_exit"]:
            with self.subTest(failure=failure):
                self.exercise([failure])

    def test_network_removal_failures_are_recorded_and_summary_survives(self):
        for failure in ["network_exception", "network_exit"]:
            with self.subTest(failure=failure):
                self.exercise([failure])

    def test_main_fails_closed_and_persists_summary_after_cleanup_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            output = pathlib.Path(directory) / "run"

            def fake_run(args, **kwargs):
                if args[:3] == ["docker", "network", "rm"]:
                    raise OSError("simulated network cleanup exception")
                value = "linux" if args[:2] == ["docker", "info"] else "test-identity"
                return subprocess.CompletedProcess(args, 0, stdout=value)

            # Exercise main's actual finalization/exit path without builds or Docker.
            with patch.object(runner, "OUT", output), patch.object(runner, "SERVICES", {}), \
                    patch.object(runner.subprocess, "run", side_effect=fake_run), patch("builtins.print"):
                with self.assertRaisesRegex(RuntimeError, "Lifecycle validation or scoped cleanup failed"):
                    runner.main()
            summary = json.loads((output / "summary.json").read_text())
            self.assertEqual(summary["status"], "FAIL")
            self.assertIn("simulated network cleanup exception", summary["cleanup"][0]["error"])

    def test_combined_failures_remain_independent(self):
        self.exercise(["inspect", "logs_exception", "remove_exception", "network_exception"])

    def test_success_only_removes_registered_resources(self):
        self.exercise()

    def test_cleanup_never_upgrades_an_existing_failure(self):
        self.exercise(initial_status="FAIL")


if __name__ == "__main__":
    unittest.main()
