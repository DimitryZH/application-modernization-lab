# Reliability acceptance preparation

Related to #35. Base: `f8ca827` (main after PR #34). Status: **IN PROGRESS**.

Historical failures and incomplete soaks retain their status and ignored output.
PRECISION-RESULTS.md and LIFECYCLE-RESULTS.md remain unchanged.

## Changes and confirmed findings

The old shutdown assertion ran before state inspection, losing failure evidence.
Both matrix shutdown paths now persist monotonic stop-command timing, project
Docker events, full states (FinishedAt, exit code, OOM, restarts), timestamped logs,
engine information and resource snapshots before enforcing the unchanged 20-second
limit. Command timeout and interruption enter the same diagnostic path. Diagnostic
collection is outside the measured stop-command interval. Resource snapshots may
include unrelated containers; raw evidence stays ignored and requires sanitizing.

The cause of the historical 20.78/33.90-second timeouts remains unknown. No
application shutdown behavior has changed. Matched reproduction is pending.

The repaired historical soak is versioned as a candidate in `soak/`. It builds
current images, requires a clean committed checkout, records immutable image IDs,
source/harness hashes and revision labels, checks key image source bytes, and
monitors source stability. It waits for four natural client exits and validates
monotonic duration, cadence, final results and checkpoint continuity. Currency
traffic asserts exact USD 10 -> EUR 8.845643521. Payment remains a simulator.
The actual checkout-to-payment regression remains a separate matrix scenario.
Six-hour execution requires immutable image IDs from a completed passing smoke
whose source revision and harness hashes match; it never rebuilds those images.
Resources are registered before launch; final evidence precedes scoped cleanup.
The smoke profile injects a Date.now step.

## Validation

PASS: 23 build-plan tests, 6 Compose contract tests, 6 Redis contract tests,
8 lifecycle cleanup tests, 4 shutdown persistence tests (normal, threshold failure,
command timeout, interruption), 13 soak acceptance/cleanup/prepared-image tests and 4 exact currency
numerical tests. Python compilation, Node client syntax and diff whitespace passed.

Docker CLI/Desktop are installed, but Linux Engine is unavailable:
`open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`.
After the owner restored Desktop, Engine became available outside the sandbox;
inside the sandbox Docker pipe access is denied. Runtime validation is continuing
with the required access. The initial permission-failed smoke remains INCOMPLETE.

Pending: bounded soak completion, active interruption, partial startup, client and
monitor failure, cleanup failure, resource/session monitoring and lifecycle recovery;
the full functional/telemetry/disabled/unavailable/refused/Redis/boundary matrix,
unit-in-image suite and build/runtime image verification. Unit checks do not
establish runtime properties. The candidate is **not ready for the six-hour run**.

## Execution gates and procedure

Restore Linux/amd64 Engine, qualify bounded failure paths, run the complete matrix
without concurrent validation jobs, resolve shutdown under 20 seconds, and commit
the final tested revision. Verify revision labels, source byte hashes and image
IDs and record them here before requesting owner approval.

Bounded candidate command (clean committed checkout, Windows host):

```powershell
python workloads/trail-supply/validation/otel/soak/soak.py --smoke
```

Reserved command, only after successful bounded validation and owner approval:

```powershell
python workloads/trail-supply/validation/otel/soak/soak.py --approved-six-hour --prepared-images <qualified-smoke-directory>/experiment.json
```

Provide stable AC power, an awake Windows host, Docker Linux/amd64, evidence disk
space and capacity above the six containers' combined limits: 768 MiB RAM and
1.2 CPUs plus engine/build overhead. Each container has 128 MiB, no swap, 0.2 CPU
and 128 PIDs. Do not run other validation or builds concurrently.

Monitor the unique ignored output directory identified by
`output/latest-soak-run.json`: status.json, container-state.jsonl, client progress
and server samples at 30-second cadence. Require completion.json PASS with all four
natural exits and valid final results. Each client must cover 21600 monotonic
seconds; wall time alone never establishes completion. Require zero RPC errors,
OOMs and restarts; at most 32 active HTTP/2 sessions; sample gaps at most 90 s;
late-hour mean RSS growth at most 16 MiB over minutes 10-60; and successful scoped
cleanup. Smoke completion never establishes six-hour acceptance.

No six-hour run has started. Release publication, downstream integration and live
GKE acceptance remain outside this issue. Do not merge or close the issue.

## Runtime progress after Engine recovery

On revision `698b13a`, the first 65-second smoke completed naturally for all four
clients: currency business/health 637/13 RPCs, payment business/health 643/13 RPCs,
zero errors, six maximum sessions per service, no OOM/restarts and successful cleanup.
The Date.now step did not affect completion. RSS peaked at 66.10/64.79 MiB; this
short profile deliberately does not evaluate the six-hour late-growth criterion.
Output: `aml-trail-repaired-smoke-cc7466b1`.

Bounded interruption (`aml-trail-repaired-smoke-eea33f14`) recorded INCOMPLETE;
forced business-client exit (`aml-trail-repaired-smoke-7fbd39db`) recorded FAIL.
Both preserved evidence and removed all six registered containers and their network.
These expected failure-path results are not application soak passes.

The first complete matrix (`trail-supply-validation-35-baseline`) passed all five
modes, telemetry for all 11 services and the exact actual checkout/payment boundary.
Shutdown seconds: full 14.736, disabled 9.244, unavailable 15.164, refused 10.601,
Redis-unavailable 8.470. All exits were normal (0, or 143 for Java), no OOM/restarts,
and cleanup left no owned containers. Application source fingerprint:
`8bf3aad931bb` (full fingerprint is reproducible from source bytes).

For the unavailable phase, engine kill-event to FinishedAt intervals ranged from
0.038 to 3.295 seconds. FinishedAt to Docker die-event intervals reached 11.361
seconds. This localizes substantial latency in this successful reproduction after
process completion, rather than in exporter drain alone. It does not retroactively
prove the cause of historical failures, which lack the necessary evidence. No
application timeout change is justified by this run; the 20-second limit remains.

Final LF-checkout lifecycle, unit, build/runtime, Redis and matched matrix checks
are in progress. Prepared identities for the final harness remain pending.
