import json
from pathlib import Path
import tempfile
import unittest

from acceptance import load_prepared


class PreparedImagesTests(unittest.TestCase):
    def exercise(self, field=None, value=None):
        record = {"sourceRevision": "revision", "harnessSha256": {"soak.py": "hash"},
                  "images": {"currencyservice": "sha256:" + "a" * 64,
                             "paymentservice": "sha256:" + "b" * 64},
                  "probeImage": "sha256:" + "c" * 64}
        completion = {"status": "PASS", "scope": "short_validation",
                      "allRequiredClientsCompletedNormally": True}
        if field == "status":
            completion[field] = value
        elif field:
            record[field] = value
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "experiment.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            (path.parent / "completion.json").write_text(json.dumps(completion), encoding="utf-8")
            if field:
                with self.assertRaises(ValueError):
                    load_prepared(path, "revision", {"soak.py": "hash"})
            else:
                self.assertEqual(load_prepared(path, "revision", {"soak.py": "hash"}), record)

    def test_passed_prepared_identities(self):
        self.exercise()

    def test_incomplete_or_failed_smoke_rejected(self):
        for status in ["INCOMPLETE", "FAIL"]:
            self.exercise("status", status)

    def test_source_and_harness_drift_rejected(self):
        self.exercise("sourceRevision", "different")
        self.exercise("harnessSha256", {})

    def test_mutable_image_reference_rejected(self):
        self.exercise("probeImage", "probe:latest")
