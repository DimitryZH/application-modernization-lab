"""Verify a committed source baseline and its acceptance linkage; no Docker/network."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
WORKLOAD = 'workloads/trail-supply'


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])


def main():
    baseline = json.loads((ROOT / WORKLOAD / 'source-release.json').read_text())
    revision = baseline['sourceRevision']
    assert git('rev-parse', baseline['tag'] + '^{commit}').decode().strip() == revision, 'release tag drift'
    spec = importlib.util.spec_from_file_location('build_plan', ROOT / WORKLOAD / 'build_plan.py')
    planner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(planner)
    contract = json.loads(git('show', revision + ':' + WORKLOAD + '/build.contract.json'))
    ids = [c['id'] for c in contract['components']]
    plan = planner.plan(ROOT, revision, ids)
    assert len(ids) == len(set(ids)) == 11
    encoded = (json.dumps(plan, sort_keys=True, indent=2) + '\n').encode()
    assert hashlib.sha256(encoded).hexdigest() == baseline['planSha256'], 'plan drift'
    qualified = baseline['acceptanceRevision']
    paths = [WORKLOAD + '/' + p for p in baseline['acceptanceEquivalentPaths']]
    assert not git('diff', '--name-only', qualified, revision, '--', *paths).strip(), 'acceptance inputs changed'
    assert not git('diff', '--name-only', revision, 'HEAD', '--', *paths).strip(), 'current committed inputs changed'
    assert not git('diff', revision, '--', *paths).strip(), 'working inputs changed'
    identities = json.loads(git('show', revision + ':' + WORKLOAD + '/validation/otel/RELIABILITY-IDENTITIES.json'))
    assert identities['qualifiedRevision'] == qualified
    assert identities['status'] == 'BOUNDED_AND_SIX_HOUR_PASS'
    print(json.dumps({'status': 'PASS', 'version': baseline['version'], 'sourceRevision': revision,
                      'components': ids, 'planSha256': baseline['planSha256'],
                      'acceptanceRevision': qualified}, indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('optimized Python is unsupported')
    main()
