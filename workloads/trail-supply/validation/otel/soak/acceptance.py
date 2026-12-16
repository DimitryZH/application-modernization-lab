"""Acceptance of private client evidence; no UTC duration arithmetic."""
import math
import json


def load_prepared(path, revision, harness):
    prepared = json.loads(path.read_text(encoding="utf-8"))
    completion = json.loads((path.parent / "completion.json").read_text(encoding="utf-8"))
    if (completion.get("status") != "PASS" or completion.get("scope") != "short_validation"
            or not completion.get("allRequiredClientsCompletedNormally")):
        raise ValueError("Prepared images require a completed passing smoke")
    if prepared.get("sourceRevision") != revision or prepared.get("harnessSha256") != harness:
        raise ValueError("Prepared source/harness identity mismatch")
    images = prepared["images"]
    if (set(images) != {"currencyservice", "paymentservice"}
            or not all(value.startswith("sha256:") and len(value) == 71
                       and all(c in "0123456789abcdef" for c in value[7:])
                       for value in [*images.values(), prepared["probeImage"]])):
        raise ValueError("Immutable prepared image IDs required")
    return prepared

def validate_client(kind, duration, state, result, points):
    if result is None:
        return 'INCOMPLETE', {'finalOutcomePresent': False}
    expected = sum(math.ceil(max(0, duration - w * 5) / 10) for w in range(2)) if kind == 'health' else math.ceil(duration / .1)
    gaps = [b['elapsedSeconds'] - a['elapsedSeconds'] for a, b in zip(points, points[1:])]
    checks = {
        'normalExit': not state['State']['Running'] and state['State']['ExitCode'] == 0,
        'noOOM': not state['State']['OOMKilled'],
        'noRestart': state['RestartCount'] == 0,
        'monotonicClock': result.get('clockSource') == ('Go time.Since monotonic' if kind == 'health' else 'process.hrtime.bigint'),
        'requestedDuration': result.get('expectedDurationSeconds') == duration,
        'actualDuration': duration - .01 <= result.get('durationSeconds', -1) <= duration + 15,
        'profile': result.get('intervalMs') == (10000 if kind == 'health' else 100) and result.get('concurrencyBound') == (2 if kind == 'health' else 1),
        'rpcCount': max(1, math.floor(expected * .9)) <= result.get('requests', 0) <= math.ceil(expected * 1.1) + 2,
        'zeroErrors': result.get('errors') == 0 and result.get('codes') == {},
        'validatedRPC': result.get('validated') == result.get('requests'),
        'checkpointContinuity': bool(points) and points[0]['elapsedSeconds'] <= 5 and points[-1]['elapsedSeconds'] >= duration - 1 and all(0 <= gap <= 90 for gap in gaps),
        'checkpointFinalCounts': bool(points) and all(points[-1].get(k) == result.get(k) for k in ['requests', 'errors', 'validated']),
    }
    return ('PASS' if all(checks.values()) else 'FAIL'), checks
