"""Network-free tests of the closed proposal and exact-byte audit inputs."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from confirmation import ROOT, WORKLOAD, expected, validate


class ConfirmationTests(unittest.TestCase):
    def test_checked_in_proposal(self):
        validate((ROOT / WORKLOAD / 'redis.publication-confirmation-v1.json').read_bytes())

    def test_every_field_is_required_and_bound(self):
        def walk(value, path=()):
            if isinstance(value, dict):
                for key, child in value.items():
                    yield path + (key,)
                    yield from walk(child, path + (key,))
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    yield path + (index,)
                    yield from walk(child, path + (index,))
        for path in walk(expected()):
            for action in ('remove', 'replace'):
                with self.subTest(path=path, action=action):
                    value = copy.deepcopy(expected())
                    parent = value
                    for key in path[:-1]:
                        parent = parent[key]
                    if action == 'remove':
                        del parent[path[-1]]
                    else:
                        parent[path[-1]] = 'incorrect-or-moving-main'
                    with self.assertRaises(ValueError):
                        validate(json.dumps(value))

    def test_malformed_unknown_and_mutable_bypass(self):
        for raw in ('{', '[]', 'null', '{"a":1,"a":2}', '{"a":NaN}', b'\xff'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate(raw)
        for key, item in (('published', True), ('verified', True), ('confirmationVersion', True)):
            value = expected()
            value[key] = item
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(json.dumps(value))

    def test_exact_byte_evidence_required(self):
        fixtures = Path(__file__).parent / 'fixtures'
        for changed in fixtures.iterdir():
            with tempfile.TemporaryDirectory() as directory:
                target = Path(directory)
                for original in fixtures.iterdir():
                    (target / original.name).write_bytes(original.read_bytes())
                (target / changed.name).write_bytes(changed.read_bytes() + b'\n')
                with self.subTest(changed=changed.name), self.assertRaises(ValueError):
                    validate(json.dumps(expected()), target)
                (target / changed.name).unlink()
                with self.assertRaises(FileNotFoundError):
                    validate(json.dumps(expected()), target)

    def test_authorization_cannot_be_weakened_or_fabricated(self):
        for key, replacement in (
            ('acceptedChannels', ['formal-pr-review']),
            ('selfApproveRequired', True),
            ('requiredDecisionContents', ['Explicit acceptance']),
            ('requiredDownstreamChecks', ['Verify merge']),
            ('mergeIsScopedAcceptance', True),
            ('greenChecksAreScopedAcceptance', True),
        ):
            value = expected()
            value['downstream']['authorization'][key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(json.dumps(value))
        value = expected()
        value['ownerDecision']['authorizingDecision'] = {'channel': 'pr-comment', 'accepted': True}
        with self.assertRaises(ValueError):
            validate(json.dumps(value))


if __name__ == '__main__':
    unittest.main()
