# Application reliability and telemetry acceptance

Related to #35. Bounded validation: 2026-12-15. Six-hour result verified: 2026-12-16.
Dates use America/Toronto unless explicitly UTC.

**Bounded validation: PASS. Owner-approved six-hour soak: PASS, independently verified.**

Qualified code revision: `eb59779ba762beef689117741dadeb51e4c0b7ca`. Base main: `f8ca827`.
The prepared LF checkout remains pinned to that clean committed revision.
[Sanitized source/image identities](RELIABILITY-IDENTITIES.json) record all local
image IDs, harness hashes, source fingerprint and raw evidence manifest digest.
No application or production-manifest changes were required.

## Shutdown finding and correction

A controlled reproduction, `trail-supply-validation-35-final`, remains **FAIL**:
the aggregate stop command took **43.572 s** against the unchanged **20 s** bound.
All application processes finished 0.041-3.220 s after Docker signal events,
with normal exits (0, or 143 for Java), no OOM and no restarts. Docker die events
followed FinishedAt by up to **42.512 s**. The dominant observed delay was Docker
teardown after process completion, beyond application exporter drain.

Windows CPU before/after was 33/97 percent, with 967404/1153428 KiB free physical
memory of 16097532 KiB visible. A subsequent configured two-second sample found
two docker-scout processes consuming 10.906 aggregate CPU seconds and 1638.2 MiB
working set. Private host details remain in ignored output.

After Scout exited naturally, `trail-supply-validation-35-quiescent` reused the
**exact same eleven image IDs and source labels**, without rebuilding. The entire
matrix passed: full-mode shutdown **2.251 s**, disabled 4.346, unavailable 6.069,
refused 3.678, Redis-unavailable 5.387. Full-mode Windows CPU was 15/16 percent,
with 2410556/2642524 KiB free memory. Cleanup succeeded in both runs.

This establishes a local host/runtime overrun after process completion associated
with concurrent Scout work, and supports separating that work from acceptance.
It does not identify Docker's internal bottleneck or retroactively prove the
cause of the historical 20.78/33.90-second failures in PRECISION-RESULTS.md.
Those failures and both historical incomplete soaks retain their original status.

Matrix and soak runners now wait for two Scout-free Windows observations five
seconds apart before traffic, within a bounded 600-second observation window.
The guard records monotonic samples in host-activity.json. Observation failure,
timeout and interruption fail closed. The integrated matrix actually waited
**292.15 s** for Scout before starting application traffic.
No Docker/Scout settings were changed. Docker documents background indexing of
built/pulled images in its [Desktop settings reference](https://docs.docker.com/desktop/settings-and-maintenance/settings/).
The guard is Windows-specific and records NOT_APPLICABLE elsewhere; other host
contention can still cause a valid acceptance failure. Keep other jobs idle.

Both shutdown paths persist before checking the threshold: aggregate monotonic
start/end, Docker lifecycle events, FinishedAt/exit/OOM/restart states, timestamped
service/exporter logs, engine/container statistics and Windows CPU/memory samples.
Timeout and interruption enter the same diagnostic path. Diagnostic collection is
outside the stop-command timer. Cleanup success never substitutes for acceptance.

## Completed regression matrix

Final full matrix: `trail-supply-validation-35-gated`, qualified revision above.
Every phase passed, all owned containers were removed, and diagnostic collection
reported no errors. The strict stop-command requirement remains **less than 20 s**.

| Mode | Shutdown seconds |
| --- | ---: |
| disabled | 2.729 |
| full | 7.068 |
| redis | 6.398 |
| refused | 5.007 |
| unavailable | 6.055 |

Focused unavailable: **5.178 s**, using the exact same eleven
image IDs as the final all-mode run. This closes the matched full/focused comparison.

- PASS: complete shopping, direct RPCs, deterministic failures, deadlines, 20-way
  concurrency, optional HTTP propagation, context parentage and fallback behavior.
- PASS: traces, metrics and correlated logs for all eleven services; exact RED
  counter/attribute agreement and timestamp/severity mapping. Final capture:
  2387 spans and 2971 correlated log records.
- PASS: telemetry disabled, unavailable/refused exporters and Redis-unavailable.
- PASS: exact currency regression, including real gRPC int64 boundaries, signs,
  fractional values, rounding ties, malformed input and overflow status codes.
- PASS: actual CheckoutService -> PaymentService Charge capture, scoped to the
  order trace: exactly one EUR **76.948252985** request with downstream OK.
  Independent Fraction item/shipping assertions and cart clearance also passed.
- PASS: all 13 unit-runner checks across eleven services on the final validation
  images, including Node enabled startup/shutdown with an unavailable exporter.
- PASS: focused lifecycle at `698b13a`, whose Node source bytes equal the final
  source: currency/payment 260/275 business RPCs and 11/11 health RPCs, zero
  errors, maximum six sessions, recovery to one active business channel, active
  reuse, idle closure and reconnect. All clients exited 0; no OOM/restarts;
  scoped cleanup succeeded. Evidence: `trail-supply-lifecycle-2ef10d0a`.
- PASS: Redis/cart identity, security, CRUD/isolation, bounded failure/reconnection,
  storage replacement, metrics/logs/parentage/RED/privacy and disabled/unavailable
  SDK behavior. Evidence: `trail-supply-redis-26a86220`.
- PASS: eleven canonical image builds and build-plan/source/platform/revision
  verification at `3aba199`. Application, protocol and build-contract inputs are
  unchanged since that check; the final matrix rebuilt and ran all eleven images
  at the qualified revision. All 215 application/protocol input files match the
  canonical LF Git-blob fingerprint in RELIABILITY-IDENTITIES.json.
- PASS: 69 local checks: 23 build-plan, 6 Compose, 6 Redis contract, 8 lifecycle
  cleanup, 5 shutdown persistence, 13 soak acceptance/cleanup/prepared-image,
  4 host-activity and 4 numerical tests. Python/Node syntax and diff whitespace
  checks passed; optimized Python is rejected before Docker work.

## Extended harness qualification

Final 65-second smoke: `aml-trail-repaired-smoke-99826ec7`. Each of four clients completed
naturally with exit 0 and valid final evidence; exact currency traffic asserts
USD 10 -> EUR 8.845643521. A client-local Date.now +1-hour step did not shorten
monotonic execution; no host clock setting was changed.

| Service | Business RPCs | Health RPCs | Max HTTP/2 sessions | Peak RSS MiB |
| --- | ---: | ---: | ---: | ---: |
| currencyservice | 646 | 13 | 6 | 64.80 |
| paymentservice | 643 | 13 | 6 | 65.03 |

RPC errors, OOMs and restarts were zero. All observed server sessions closed after client completion;
server samples covered the profile with bounded gaps and cgroup memory evidence.
This short smoke deliberately does **not** evaluate the six-hour late-RSS-growth
criterion. Completed six-hour evidence is reported separately below.

Immutable-image reuse also passed in `aml-trail-repaired-smoke-56d81fb2` without builds.
Final interruption `aml-trail-repaired-smoke-50ff9019` recorded INCOMPLETE;
forced client exit `aml-trail-repaired-smoke-0da4cc6f` recorded FAIL. Both
preserved evidence before successfully removing all six owned containers and
their network. These expected failure-path outcomes remain non-passing runs.
Unit checks also cover missing/bad final results, UTC-independent validation,
diagnostic/removal failure, partial resource registration and prepared-identity drift.

## Approved six-hour run

The owner explicitly approved the run in the Issue #35 conversation. Use the prepared clean LF
checkout pinned to `eb59779ba762beef689117741dadeb51e4c0b7ca`. Do not edit or switch it during
execution. The six-hour path accepts only a completed passing smoke record with
matching source/harness identities and immutable image IDs; it does not rebuild.
Platform, revision labels and key source bytes inside the images are verified.

| Workload | Prepared local image ID |
| --- | --- |
| currencyservice | `sha256:3ee0215ceb3b5f36f1d56ccc6164e7c92fbd16f5339a931a9f6b9b901b73213e` |
| paymentservice | `sha256:762a38438a7863159aadefa5b4638e729efc9c1f8422946483ed3c5cb9aee5cc` |
| healthClient | `sha256:2b69ca3005a76bf32d59bd901f4e76df37c05ab2d729167e7b67179bf0d819aa` |

From that pinned LF checkout, after owner approval:

```powershell
python workloads/trail-supply/validation/otel/soak/soak.py --approved-six-hour `
  --prepared-images workloads/trail-supply/validation/otel/output/aml-trail-repaired-smoke-99826ec7/experiment.json
```

An exact local wrapper, including checkout/record SHA-256 checks and a free-disk
gate, is preserved in ignored
`output/qualification-35-gated/START-SIX-HOUR.ps1`. It was syntax checked and executed after owner approval. The prepared record is also archived there with raw evidence.

Resources and profile:

- Stable AC power and an awake Windows host with Docker Linux/amd64. Keep builds,
  other validation jobs and background analysis outside the measured traffic.
- Six isolated containers: two services, two persistent business clients and two
  Go health clients. Each has 128 MiB/no swap, 0.2 CPU and 128 PIDs: aggregate caps
  768 MiB and 1.2 CPUs, plus Docker/host overhead. No published runtime ports.
- Reserve at least 4 GiB free evidence disk space, plus existing images/build
  cache. The evidence volume had about 45 GiB free after bounded validation.
- Business cadence: one request per 100 ms per service. Health: two Go
  connect/check/close workers per service, ten-second intervals, five-second stagger.
  Application SDK remains enabled against an unavailable local exporter.
- Each client's own monotonic clock must cover 21600 seconds. The host watchdog
  is orchestration only, with 2160 seconds of grace; normal final duration must
  still be within the validator's 15-second completion allowance. Never stop
  clients solely because six wall-clock hours elapsed.

Acceptance and monitoring:

1. Follow the new unique output directory printed by the runner and identified by
   `output/latest-soak-run.json`. Read status.json, container-state.jsonl, per-client
   progress and server samples at the 30-second cadence; monitor host CPU, memory
   and free disk. Preserve evidence and interrupt if a failure requires stopping.
2. Require all four natural exit codes 0 and valid final results, zero RPC errors,
   OOMs and unexpected restarts, at most 32 active HTTP/2 sessions, sample gaps at
   most 90 seconds, and late-hour mean RSS growth at most 16 MiB versus minutes
   10-60. Require successful scoped cleanup. RPC cadence/count checks remain enabled.
3. Accept only completion.json with PASS and fullSixHourAcceptance=true, consistent
   with summary.json and all client/resource evidence. A PASS smoke is insufficient.

Raw investigation evidence remains ignored. The new LF-checkout evidence was
copied into the main workspace under `output/qualification-35-gated/lf-evidence/`;
its SHA-256 manifest covers 747 files (about 63 MiB), including the failed and
incomplete runs. Older investigation directories were left untouched. The initial permission-failed
smoke `aml-trail-repaired-smoke-1bd67374` remains INCOMPLETE; preliminary
interruption/client-failure runs `aml-trail-repaired-smoke-eea33f14` and
`aml-trail-repaired-smoke-7fbd39db` retain INCOMPLETE/FAIL respectively.

Remaining limits: results cover the established six-hour profile; higher churn and
longer durations are not established. The exact
historical shutdown cause remains unproven; Scout preflight does not isolate all
host contention. Payment is a simulator, exchange rates are static, and this is
local acceptance. Release publication, downstream integration and live GKE
acceptance remain outside #35. The issue remains open and the PR remains Draft.

## Completed owner-approved six-hour run

**PASS**: `aml-trail-repaired-soak-98ab71e1` on the qualified clean committed
revision and the same three prepared immutable image IDs. Source and harness
hashes were independently rechecked after completion; none changed.
Owner approval preceded invocation.

Started: **2026-12-16 04:58:38 UTC** (2026-12-15 23:58:38 America/Toronto).
Completed, including cleanup: **2026-12-16 10:58:04 UTC**
(2026-12-16 05:58:04 America/Toronto).

All four clients completed naturally with exit code 0 and valid final results.
Their own monotonic durations ranged from **21600.007530 to 21600.011108 seconds**.
The independent audit replayed acceptance from raw client results, end inspections
and all 721 checkpoints per client, and additionally checked every checkpoint's
error/count agreement and monotonic continuity. No assertion or threshold changed.

| Service | Business RPCs | Health RPCs | Business duration s | Peak RSS MiB | Late mean RSS growth MiB | Max HTTP/2 sessions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| currencyservice | 215,662 | 4,320 | 21600.008939 | 75.375 | +2.060 | 6 |
| paymentservice | 215,669 | 4,320 | 21600.011108 | 74.879 | +1.702 | 6 |

- **439,971 validated RPCs**, zero RPC errors. Health clients each completed 4,320
  real connect/check/close requests. Currency business responses remained exact
  USD 10 -> EUR 8.845643521; simulated payment replies were validated.
- Every service had 722 resource samples. Maximum sample gaps were 30.080 s
  (currency) and 30.096 s (payment), below the unchanged 90-second bound.
- The independently recomputed minutes-10-60 versus late-hour RSS means were
  72.036 -> 74.096 MiB for currency and 71.907 -> 73.609 MiB for payment.
  Growth of 2.060/1.702 MiB passed the unchanged 16 MiB criterion.
- Maximum active server HTTP/2 sessions were six per service, below 32. Each
  server created and closed 4,321 sessions, with zero retained after clients exited.
  Final stream counts exactly matched business plus health RPC counts.
- All 703 container observations recorded no OOM or unexpected restart and both
  servers running until cleanup. AC power remained connected throughout observations.
- All six containers and their network were removed successfully; both servers
  stopped with exit code 0. A fresh Docker query confirmed no run-owned container
  or network remained. Prepared images are retained. Sleep inhibition was released.

The host orchestration clock reported **21563.503450 seconds**; it is recorded
separately from the clients' Go time.Since / Node process.hrtime.bigint clocks.
As declared before execution, monotonic values from different OS domains are not
substituted for each other. Acceptance uses each client's monotonic duration,
not a subtraction of UTC timestamps or a six-hour host-wall-clock cutoff.

completion.json records PASS, fullSixHourAcceptance=true and all four normal
client completions. summary.json and the independent raw-evidence audit agree.
This completes the local six-hour profile; it does not establish higher churn,
external payment settlement or live GKE acceptance.

Original evidence remains in the pinned LF checkout. A byte-identical copy,
console log and independent-audit.json are preserved in the main workspace under
`output/six-hour-35-98ab71e1-final/`. Its SHA-256 manifest covers **63 files,
about 433 MiB**. The manifest digest and sanitized final metrics are recorded in
RELIABILITY-IDENTITIES.json. The earlier 747-file bounded manifest and all failed
or incomplete historical results remain unchanged. PR stays Draft; #35 remains open.
