# Focused gRPC lifecycle validation

Issue: [#31](https://github.com/DimitryZH/application-modernization-lab/issues/31).

## Scope and tested identity

Validation date: 2026-12-11. Base revision:
`12ca7759918d5ceb1f6afb89ce200f4b3a434fa6`, plus the two idle-option changes and
versioned lifecycle fixtures in this change. Application and harness SHA-256 values,
local image IDs, command logs, final client outcomes and container states are
retained in ignored local output. This is local focused validation, not a release
artifact or final application/GKE reliability acceptance.

## Commands

From the repository root:

```powershell
python workloads/trail-supply/validation/otel/run_lifecycle.py
```

The runner builds both canonical Dockerfiles for linux/amd64, checks grpc-js
1.14.1 option support and installed source hashes, and runs the following in each
freshly built service image:

```text
docker run --rm --network none --entrypoint npm <service-image-id> test
```

It also builds the validation-only Go client from the existing checkoutservice
module/checksums (grpc-go 1.71.0). No runtime dependency or application image is
published. Runtime containers have no published ports and use a scoped internal
network, 128 MiB/no swap, 0.2 CPU and 128 PID limit.

## Initial focused results

Initial focused execution: **PASS**, process exit 0. Both services passed all six
lifecycle checks, and all four clients exited naturally before scoped cleanup.

| Check | currencyservice | paymentservice |
|---|---:|---:|
| Existing telemetry unit tests | 4 passed | 4 passed |
| Business-client monotonic duration | 74.127 s | 73.827 s |
| Successful exact business responses | 276 | 276 |
| Successful health RPCs (9 Go churn + 2 idle/reconnect) | 11 | 11 |
| Unexpected RPC errors | 0 | 0 |
| Maximum active HTTP/2 sessions | 5 | 6 |
| Recovered active sessions while business remained active | 1 | 1 |
| Business / Go client exit codes | 0 / 0 | 0 / 0 |
| Server running before cleanup | yes | yes |
| OOMKilled / unexpected restarts | false / 0 | false / 0 |
| Transient snapshot-read retries | 0 | 1 |

Idle closure, successful RPC on a new transport, preservation of the continuously
used business transport and session recovery all passed. Cleanup removed six
run-owned containers and their network with exit 0. No run-owned containers or
networks remained; local images were retained.

Local image IDs (not published artifacts):

- Currency: `sha256:c1cafd0e474e319a3ddb49ac3fa4b4dbc72c298abae4bc03d66833add286d81a`.
- Payment: `sha256:33831400e6ef2f9af378b845329f402a27b8fc2496d8e67e5a751cc304cfe9d1`.
- Go health client: `sha256:e2dd3aee9a463bc3661f51146d6103e5f7e04ae76b73507b69fd4405e0898588`.

SHA-256 of the tested server files:

- Currency: `87d4d3d8fa7a76f04c10649de9dc9f0c468981dd3d4ae2487ee53af8921ac2c3`.
- Payment: `3beae3b6cad81e358c7867587ea6a9ca3d446a03ac4ea5ad4bcae069d5426fc9`.

All recorded application-context and harness hashes matched the files inspected
for that initial execution. The application diff against the base is exactly the two constructor
options; telemetry, protobuf, dependencies and conversion arithmetic are unchanged.
Python syntax, 19 relative documentation links and Git diff hygiene passed.

## Review hardening validation

Tested starting revision: `7d03add851baf775689df4250446443bd7992cc9`, plus the
review corrections to the runner, failure-path tests and documentation.
Application sources, runtime dependencies, lifecycle fixtures and all acceptance
thresholds are unchanged. The workload README now describes the completed
storefront foundation without stale PR/issue coordination status.

```powershell
python -m unittest discover -s workloads/trail-supply/validation/otel -p test_lifecycle_cleanup.py -v
python workloads/trail-supply/validation/otel/run_lifecycle.py
```

Failure-path suite: **8 tests passed**, with no Docker work. It verifies:

- `-O`, `-OO` and `PYTHONOPTIMIZE=1` are rejected before any external command,
  so optimized execution cannot bypass acceptance assertions and produce PASS.
- Inspect failures, snapshot-write failures, log-command exceptions/nonzero exits
  and log-write failures still permit attempted removal of every registered
  run-owned container and the run network.
- Container and network removal exceptions/nonzero exits are recorded; cleanup
  proceeds independently for other registered resources. No broad cleanup occurs.
- Diagnostic/cleanup failures mark the result FAIL and preserve the final summary;
  combined failures are covered. Main's real finalization path persists a network
  removal exception and raises an error rather than returning success. Successful
  cleanup never upgrades a prior validation failure.

The guard rejects optimized Python unconditionally before runner setup. Cleanup
uses independent diagnostic/removal blocks; missing diagnostics are fail-closed.
The final summary is saved after all recoverable cleanup attempts. An unavailable
or unwritable summary destination is an unrecoverable storage failure, not a PASS.

Bounded rerun: **PASS**, runner exit 0. All four clients completed naturally before
cleanup. The accepted profile and all six lifecycle checks are unchanged.

| Check | currencyservice | paymentservice |
|---|---:|---:|
| Existing telemetry unit tests | 4 passed | 4 passed |
| Business-client monotonic duration | 74.303 s | 64.078 s |
| Successful exact business responses | 275 | 238 |
| Successful health RPCs (9 Go churn + 2 idle/reconnect) | 11 | 11 |
| Unexpected RPC errors | 0 | 0 |
| Maximum active HTTP/2 sessions | 6 | 5 |
| Recovered active sessions while business remained active | 1 | 1 |
| Business / Go client exit codes | 0 / 0 | 0 / 0 |
| Server running before cleanup | yes | yes |
| OOMKilled / unexpected restarts | false / 0 | false / 0 |
| Transient snapshot-read retries | 1 | 0 |

All six run-owned containers and their network were removed successfully; no
diagnostic or cleanup error was recorded. Source/image hash checks and installed
grpc-js option support passed. The application-context and runtime harness hashes
matched the inspected files after execution. Application behavior and downstream
repositories are unchanged; this remains focused local acceptance only.

Reviewed-run local image IDs (not published artifacts):

- currencyservice: `sha256:14ae63267ece8def4f9e91599664bc92a57538e5391f6be61fc529bbbd19e21f`.
- paymentservice: `sha256:63c5d0b4dee1b862a924fa6836af0d22c881f6703693a0bc06fa9b57b26c9f70`.
- healthClient: `sha256:e2dd3aee9a463bc3661f51146d6103e5f7e04ae76b73507b69fd4405e0898588`.

The direct command `python -O workloads/trail-supply/validation/otel/run_lifecycle.py`
also exited 1 with the startup-guard message, without starting validation.


## Development checks and limitations

Development attempts remain failed in ignored output. They exposed observer
interference from diagnostic exec, transient Docker Desktop snapshot replacement,
and grpc-js client transport pooling. The final fixtures isolate the service
observer, bound snapshot-read tolerance to 1.5 seconds and give the idle health
client its own subchannel pool. Persistent evidence loss still fails.

A faster development profile (two new connections per second) failed the
32-session cap, with 36 observed. That profile is **not accepted** by this change.
The final regression retains the established ten-second/two-worker cadence with a
five-second stagger; it still requires recovery to the single active business
connection and separate idle closure/reconnect. No new unmitigated control was run;
existing diagnostic evidence was reused. The tests do not establish a safe maximum
churn rate.

The two historical extended experiments remain INCOMPLETE. No new extended soak
was started. Long-term memory stability, faster churn profiles, long-lived RPCs,
live GKE behavior and complete application/telemetry acceptance remain unproven.
The lifecycle test enables the SDK against an unavailable exporter; it does not
verify end-to-end OTLP delivery. Currency conversion precision is unchanged and
remains a separate known defect. The exact lifecycle root cause is still qualified.

A subsequent native-cadence development run reached idle/reconnect checks but failed
when Docker Desktop bind sharing briefly made a replaced observer snapshot
unavailable (`ENOENT`). Snapshot reads now tolerate only a recently read complete
sample for up to 1.5 seconds; persistent evidence loss still fails. This was a
harness failure, not a successful application validation.

A further development run exposed grpc-js transport pooling across distinct client
objects: the idle health client shared the busy business transport, so the required
independent idle session was never created. The validation-only health client now
uses its own local subchannel pool. Reconnection is checked by a new server session
carrying a stream, allowing clients that reconnect proactively after closure.

Existing telemetry tests and exact monetary assertions were not relaxed. Lifecycle
business inputs use exact EUR-to-EUR fractional conversion and simulated successful
payments. Raw evidence and generated files remain ignored. See
[troubleshooting](../../docs/TROUBLESHOOTING.md) for diagnosis and pending acceptance.
