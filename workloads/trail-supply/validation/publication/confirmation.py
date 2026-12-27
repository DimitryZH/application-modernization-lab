"""Closed v1 proposal contract; offline only, never an authorization evaluator."""
import hashlib
from functools import lru_cache
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[4]
WORKLOAD = 'workloads/trail-supply/'
HANDOFF = 'b9f7f5ca943de284cc751441586aa8fb3a47fc99'
SOURCE = 'e6a3be1aedebbca3573e7811bda8ceeb7f986c29'
STORAGE = '6f7b4c6c665e70413cff4fbd882ab70671cc9745'
IMPLEMENTATION = '5e16029e4c55eb0e04926dbd7f236a4f55bec7c9'
CONTRACTS = {
    'redis.source-v2.json': '050c315a444a936eacc31da9b5409810f3be8bfd1a986fcd0faae16d0653c37a',
    'redis.runtime.json': '12324ccfae81d46eaead0f17f7fa2453e9b293fd647382252b60bcd2a0e41682',
}
EVIDENCE = {
    'redis-verification.json': ('docs/evidence/issue-19/consumer/', 'ccc05caa55242ec2f940e88d61b50c95c2ee6ff93a3514c34b54c000fa279de4'),
    'capture-source.py.txt': ('docs/evidence/issue-19/consumer/', 'b9d992be1631621ac89c217432835b415852a74eee69ac9312a51baffb0c2df0'),
    'redis-reconciliation-proposal.md': ('docs/', 'ad29b9aa74bff20c6bfdaf246fd39f84651b7d1076494b9491bd9c561558238b'),
}


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result
    def constant(value):
        raise ValueError('Non-finite JSON number: ' + value)
    return json.loads(data, object_pairs_hook=pairs, parse_constant=constant)


@lru_cache(maxsize=None)
def git_bytes(revision, path):
    return subprocess.check_output(['git', 'show', revision + ':' + path], cwd=ROOT)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def expected():
    source = strict_json(git_bytes(HANDOFF, WORKLOAD + 'redis.source-v2.json'))
    return {
        'confirmationVersion': 1,
        'purpose': 'redis-only-publication-equality-proposal',
        'original': {
            'repository': 'https://github.com/DimitryZH/application-modernization-lab',
            'sourceRevision': SOURCE, 'handoffRevision': HANDOFF,
            'tag': 'trail-supply/v1.0.0', 'publicationStatus': 'pending',
            'contracts': [{'path': WORKLOAD + name, 'sha256': digest} for name, digest in CONTRACTS.items()],
            'redisDocumentationPath': WORKLOAD + 'docs/REDIS.md',
            'publicationAssociations': 'unchanged; Redis is external to the eleven first-party publications',
        },
        'identity': {
            'component': 'redis-cart', 'redisVersion': '7.4.12', 'platform': 'linux/amd64',
            'canonicalRepository': source['canonical']['repository'],
            'upstreamRepository': source['upstream']['repository'],
            'manifestDigest': source['canonical']['manifestDigest'],
            'configDigest': source['upstream']['configDigest'],
        },
        'consumerEvidence': {
            'repository': 'https://github.com/DimitryZH/container-platform',
            'storageRevision': STORAGE, 'implementationRevision': IMPLEMENTATION,
            'artifacts': [{'path': prefix + name, 'sha256': digest} for name, (prefix, digest) in EVIDENCE.items()],
            'startedAtUtc': '2026-12-27T02:23:15.069+00:00',
            'finishedAtUtc': '2026-12-27T02:23:16.830+00:00',
        },
        'ownerDecision': {
            'status': 'proposed', 'authorization': 'incomplete', 'authorizingDecision': None,
            'proposal': 'Accept the identified consumer record as sufficient evidence for scoped canonical publication and canonical/upstream equality confirmation at manifest/config metadata scope for the selected linux/amd64 artifact at the recorded observation time, subject to explicit owner review.',
            'rationale': 'Both repositories returned exact-byte matching manifest/config SHA-256; descriptor sizes, media types and platform passed through certificate- and hostname-verified TLS.',
            'ifRejected': 'Retain unresolved publication and record the specific outstanding requirement in owner review.',
        },
        'boundaries': {
            'publicationEquality': 'Historical point-in-time manifest/config observation only; no layers, publishing actor/time, future retention or current registry state established.',
            'provenance': 'Original source contract retains index/source/provenance references and declared trust basis. Unsigned BuildKit provenance is not a verified publisher signature. Capture did not reverify source, tag, multi-platform index, provenance payloads, signatures or publisher identity.',
            'runtimeTelemetry': 'No Redis/cart, full application or telemetry acceptance follows.',
            'sdp': 'Approved-registry intake and equality after transfer, producer authentication, required-attestor signing, occurrence/signature readback and admission remain separate requirements.',
            'container': 'Separate reviewed dependency intake/reconciliation is required; no eligibility override, candidate mutation, release approval or automatic completion of issue #19.',
            'tls': 'Schannel observation does not repair default Python TLS; managed CA remediation and default-transport verification remain separate.',
            'freshness': 'Consumer must apply an explicit reviewed freshness rule; no deadline or perpetual availability is asserted.',
        },
        'downstream': {
            'input': 'Additional dependency input pinned externally by full merged AML commit, addendum path and exact-byte SHA-256; retain original source/handoff and producing associations.',
            'authorization': {
                'acceptedChannels': ['pr-comment', 'formal-pr-review'],
                'selfApproveRequired': False,
                'requiredDecisionContents': [
                    'Explicit acceptance of scoped publication/equality confirmation',
                    'Full reviewed HEAD commit SHA',
                    'Exact-byte SHA-256 of addendum and explanatory document, with their paths',
                    'Rationale and limitations',
                ],
                'requiredDownstreamChecks': [
                    'Verify actual decision author identity and repository owner authority',
                    'Retrieve decision comment/review by URL and ID and verify it belongs to this PR',
                    'Check subsequent PR discussion and reviews for withdrawal or replacement; reject withdrawn, superseded or dismissed decisions',
                    'Verify both declared hashes against raw committed bytes at full reviewed HEAD and final immutable merged revision',
                    'Verify merge belongs to this PR and decision applies to final merged bytes; changed bytes require renewed decision',
                    'Record channel, decision URL/ID, author/authority evidence, reviewed HEAD, merge revision, paths and both hashes in separate downstream intake after merge',
                ],
                'mergeIsScopedAcceptance': False,
                'greenChecksAreScopedAcceptance': False,
            },
            'failClosed': 'Reject absent, unresolved, rejected, stale or mismatched authorization/evidence. Proposal validation grants no eligibility; never resolve moving main or accept mutable published/verified flags.',
        },
    }


def validate(data, fixtures=None):
    value = strict_json(data)
    # This version deliberately accepts only the complete, closed proposal.
    require(type(value) is dict and value == expected(), 'Incomplete or mismatched v1 proposal')
    # JSON booleans and integers compare equal in Python; compare canonical types too.
    require(json.dumps(value, sort_keys=True) == json.dumps(expected(), sort_keys=True), 'Invalid field type')
    for name, digest in CONTRACTS.items():
        raw = git_bytes(HANDOFF, WORKLOAD + name)
        require(hashlib.sha256(raw).hexdigest() == digest, 'Original contract hash mismatch')
        require(git_bytes('HEAD', WORKLOAD + name) == raw, 'Historical contract changed')
    source = strict_json(git_bytes(HANDOFF, WORKLOAD + 'redis.source-v2.json'))
    runtime = strict_json(git_bytes(HANDOFF, WORKLOAD + 'redis.runtime.json'))
    identity = value['identity']
    for key in ('component', 'redisVersion', 'platform'):
        require(source[key] == runtime[key] == identity[key], 'Contract identity mismatch')
    require(source['publicationStatus'] == 'pending', 'Historical status changed')
    require(source['upstream']['manifestDigest'] == identity['manifestDigest'], 'Upstream mismatch')
    require(runtime['configDigest'] == identity['configDigest'], 'Config mismatch')
    require(subprocess.check_output(['git', 'rev-parse', 'trail-supply/v1.0.0^{commit}'], cwd=ROOT).decode().strip() == SOURCE, 'Tag mismatch')
    fixtures = fixtures or Path(__file__).parent / 'fixtures'
    for name, (_, digest) in EVIDENCE.items():
        require(hashlib.sha256((fixtures / name).read_bytes()).hexdigest() == digest, 'Evidence hash mismatch: ' + name)
    record = strict_json((fixtures / 'redis-verification.json').read_bytes())
    require(record['implementationRevision'] == IMPLEMENTATION and record['amlHandoffRevision'] == HANDOFF, 'Evidence revision mismatch')
    require(record['metadataVerificationPassed'] is True and record['equality']['manifest'] is True and record['equality']['config'] is True, 'Incomplete observation')
    require(record['recorderSha256'] == EVIDENCE['capture-source.py.txt'][1], 'Procedure reference mismatch')
    for field in ('startedAtUtc', 'finishedAtUtc'):
        require(record[field] == value['consumerEvidence'][field], 'Interval mismatch')
    require(record['transport']['certificateVerification'] is True and record['transport']['hostnameVerification'] is True, 'Unverified TLS')
    require(len(record['repositories']) == 2, 'Incomplete repositories')
    for row in record['repositories']:
        require(row['repository'] == identity[row['role'] + 'Repository'], 'Repository mismatch')
        require(row['reference'] == row['repository'] + '@' + identity['manifestDigest'], 'Reference mismatch')
        require(row['platform'] == identity['platform'], 'Platform mismatch')
        for kind in ('manifest', 'config'):
            require(row[kind]['expectedDigest'] == row[kind]['observedDigest'] == identity[kind + 'Digest'], 'Digest mismatch')
    return value


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('confirmation', nargs='?', default=str(ROOT / WORKLOAD / 'redis.publication-confirmation-v1.json'))
    args = parser.parse_args()
    validate(Path(args.confirmation).read_bytes())
    print('PASS: complete v1 proposal and pinned offline evidence; owner authorization remains incomplete')
