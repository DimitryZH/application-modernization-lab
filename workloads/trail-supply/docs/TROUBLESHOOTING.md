# Trail Supply troubleshooting

Current versioned baseline and accepted evidence: [platform handoff](PLATFORM-HANDOFF.md).

## gRPC connection retention and memory pressure

Tracking: [application issue #31](https://github.com/DimitryZH/application-modernization-lab/issues/31).

### Symptoms and operational impact

Currencyservice and paymentservice experienced repeated OOMKilled events under a
128 MiB limit in GKE. Process restarts interrupt service availability. A rising
server HTTP/2 session count alongside RSS growth is useful diagnostic evidence;
RSS alone does not identify the retained objects or establish a leak.

### Reproduction and qualified diagnosis

Historical accelerated local controls using Go-style gRPC
`DialContext -> Health.Check -> Close` churn reproduced OOM after approximately
203–204 seconds. Session creation outpaced closure; reused-channel and JavaScript
client controls did not show the same retention pattern. Installed grpc-js
1.14.1 cleanup code and session counters associate retained sessions with memory
pressure. The exact low-level grpc-go / Node HTTP/2 / grpc-js close interaction
remains a qualified hypothesis, not a conclusively established upstream defect.

For diagnosis, correlate server session created/closed/active counts, monotonic
RSS measurements, cgroup OOM events, container restart history and actual client
outcomes. Separate health RPC traffic from business telemetry. Preserve image and
source identities, client cadence and resource limits with each result.

### Corrective change and trade-offs

Both real service constructors set `grpc.max_connection_idle_ms` to `10000`.
The pinned grpc-js 1.14.1 implementation supports this server option. Ten seconds
bounds dormant connections on the scale of the existing health-probe interval;
focused checks retain that two-worker, staggered health cadence. Experimental
comparisons found bounded sessions with this setting. It is a practical mitigation,
not a claim that ten seconds is optimal for every workload.

Idle connections can close and subsequent calls reconnect, trading some connection
setup work for lower retention. The timer is based on the absence of active RPCs;
a reused unary channel with long gaps can also reconnect. It is not an RPC deadline,
a maximum connection age or a substitute for request cancellation. Long-lived RPCs
and other deployment/proxy/client profiles require their own acceptance. No runtime
configuration layer, dependency update, protocol change or telemetry change is
introduced.

### Experimental evidence — incomplete acceptance

Two extended experimental runs remain **INCOMPLETE**:

- A nearly six-hour experiment recorded more than 213,000 successful business
  RPCs per service, bounded sessions and no recorded RPC errors/OOM. A harness
  timing defect prevented complete acceptance.
- A repaired experiment stopped after approximately 2 hours 18 minutes when AC
  power was disconnected. Last client checkpoints recorded 165,086 successful
  business RPCs across both services, RSS below 76 MiB per service, at most six
  active sessions, no recorded RPC errors/OOM and no unexpected restarts. Cleanup
  terminated all four clients before their final outcomes were written.

These observations justify the focused mitigation and regression work. Neither
elapsed wall time, zero errors in partial checkpoints nor zero exit codes sampled
from running containers establishes successful completion. Require all intended
clients to finish naturally, each with its own monotonic duration and final result.
Do not compare monotonic origins across operating systems or use UTC for duration
acceptance. Final resource samples written during cleanup are not full-load data.

### Focused regression

Run from the repository root with Python, Git and a local Docker Linux/amd64
engine; builds require registry/package access:

```powershell
python workloads/trail-supply/validation/otel/run_lifecycle.py
```

The runner builds the two canonical service contexts and a validation-only Go
client using checkoutservice's existing grpc-go 1.71.0 module/checksums. It checks
installed grpc-js option support and source/image hashes, then runs each service's
existing `npm test` telemetry suite. No host Node or Go installation is required.

Each service runs with 128 MiB/no swap, 0.2 CPU and a validation-only observer of
public HTTP/2 events. Two Go health workers connect/check/close every ten seconds, staggered by five
seconds, for 45 seconds, concurrent with exact business checks every approximately 250 ms.
The test requires 8–10 successful churn RPCs, at most 32 active sessions,
recovery to the single business connection, preservation of that connection,
idle health-session closure and a successful RPC over a new connection. The
validation health client has its own subchannel pool so its idle transport cannot
be shared with the continuously busy business channel. Polling
allows up to 25 seconds for asynchronous closure/recovery; RPC cancellation and
client/runner watchdogs keep execution bounded. Snapshot replacement on Docker
Desktop may briefly be invisible; reads can reuse a complete sample for at most
1.5 seconds, while persistent evidence loss fails. Actual client exits, OOM state,
server availability and restart counts are checked before scoped cleanup.

Currency checks assert exact EUR-to-EUR conversion including nanos; payment checks
assert distinct valid simulated UUIDs. Existing cross-currency exactness assertions
are not relaxed. At the time of the lifecycle fix, EUR 10 -> USD had a separate one-nano
precision defect; the lifecycle test did not claim currency arithmetic acceptance.
The Issue #33 case below records its subsequent correction.

Outputs, command logs, source/image identities and raw samples stay under the
existing ignored `validation/otel/output/` directory. The isolated internal Docker
network has no published ports. Cleanup removes only this run's containers/network;
local images and unrelated resources remain. On failure, inspect the saved client
logs and container snapshots before drawing a lifecycle conclusion.

Focused execution results are recorded in
[the lifecycle validation record](../validation/otel/LIFECYCLE-RESULTS.md).

### Pending acceptance and lessons learned

A short lifecycle test establishes connection behavior, not long-term memory
stability or live GKE reliability. Subsequent work must validate the finalized,
versioned application with complete monotonic client outcomes, sustained resource
measurements, application correctness and telemetry delivery/failure behavior.
The focused test enables the SDK with an unavailable exporter; its existing unit
suite checks instrumentation invariants, not end-to-end OTLP delivery. The observer
is validation-only and is never part of a release image.

Keep connection-lifecycle fixes, currency precision, final application reliability
acceptance and versioned platform adoption separate. Preserve experimental failures
and interruption evidence. Use a completion oracle based on final client outcomes,
not wall-clock duration or the success of cleanup commands. Provision reliable test
power and handle infrastructure interruption as incomplete acceptance. Do not
publish private operational identifiers or raw investigation transcripts.


## Currency conversion numerical precision (Issue #33)

### Symptom and root cause

EUR 10 converted to USD returned `11.304999999` instead of `11.305000000`.
The private precision triage reproduced the same result on the original baseline
and lifecycle mitigation; it remains ignored under `validation/otel/output/`.
The old converter coerced decimal rate strings and int64 units into binary
floating point, rounded an intermediate EUR amount, then floored the target.
For this case the scaled fractional product was `304999999.9999997`.
Connection idle settings were unrelated.

### Implementation and arithmetic policy

`currencyservice/money.js` parses the existing decimal rate strings as rational
integers. It combines units and nanos into signed BigInt nanos, multiplies by the
target/source rate ratio, and rounds only the final quotient. Rounding is nearest
nano, with exact half-nano ties away from zero, symmetrically for negative values.
There is no intermediate EUR rounding and no cent quantization. Identity conversion
preserves every nano. Division truncates toward zero and the remainder has the
same sign, producing normalized Money with consistent units/nanos signs.

The protobuf schema is unchanged. Units enter and leave the converter as decimal
strings; only the bounded nanos remainder becomes a Number. Input units must fit
signed int64, nanos must be integral and within +/-999999999, and signs must agree.
Unsupported currency or invalid Money returns gRPC INVALID_ARGUMENT; a rounded
result outside int64 units returns OUT_OF_RANGE instead of wrapping.

`currencyservice/proto.js` explicitly configures protobufjs with proto-loader's
already installed Long dependency. In the pinned dependency tree optional Long
discovery returned null: `longs: String` alone still corrupted int64 boundary
values during serialization. Configuring the loader's own module preserves wire
precision without adding packages. The same setup is used by the real gRPC test.
Telemetry wrappers, service methods, lifecycle settings, Dockerfiles and ports
remain unchanged.

### Validation and limitations

See [currency precision results](../validation/otel/PRECISION-RESULTS.md) for
commands, exact assertions and execution outcomes. Regression coverage includes
the original defect, fractional/negative amounts, identity, half-nano boundaries,
normalization carry, integers above 2^53, signed int64 endpoints and overflow.
The real server tests protobuf round trips and gRPC error codes.

Checkout validation orders two USD 39 lanterns in EUR and independently computes
the expected amounts using Python Fraction. It asserts item, shipping and total
nanos and emptied cart. The validation proxy captures the actual CheckoutService
Charge request for that order's trace ID and asserts Money `EUR 76.948252985`
and a successful response from the real simulated PaymentService. The earlier
separate PaymentService RPC did not verify this boundary and has been removed.
The payment simulator validates card data and returns a UUID; it does not settle
money or independently validate a banking ledger. Shipping's existing quote
calculation and other services' arithmetic remain outside this focused change.
Rates remain the existing static dataset, not live or accounting-grade rates.
Sub-nano fractions are intentionally rounded; conversions need not round-trip
exactly. Extended soak, release publication and downstream integration are excluded.


### Review follow-up: aggregate shutdown timeout

Two all-mode runs exceeded the existing 20-second unavailable-mode stop bound
(20.78 s and 33.90 s); a focused run with identical application image IDs passed
in 7.42 s. The timer covers Compose stopping ten services, not currencyservice
alone. Shutdown handlers, time limits and lifecycle settings were unchanged by
the numerical fix. Evidence supports a separate validation/runtime reliability
finding, but does not prove its root cause or pre-existence: failed runs lack
per-container timing/states because the assertion precedes diagnostic persistence.
See the [review analysis and reliability handoff](../validation/otel/PRECISION-RESULTS.md)
for evidence, uncertainty and required subsequent diagnostics. The failures remain
recorded; subsequent Issue #35 reliability acceptance passed. No limit was weakened.


## Issue #35 shutdown evidence

See [completed reliability acceptance](../validation/otel/RELIABILITY-RESULTS.md)
for results and execution gates. Matrix diagnostics are persisted under
`validation/otel/output/<project>/shutdown-<mode>/` before checking the unchanged
20-second threshold. Compare shutdown.json, containers.json, events.jsonl and
timestamped logs before attributing latency to a service. Docker message order
does not establish per-service latency. Cleanup success is not shutdown acceptance.
Preserve failed output and use unique projects for reruns.

A controlled Issue #35 reproduction localized a 43.572-second aggregate stop to
post-process Docker teardown while Docker Scout consumed substantial host CPU/RAM.
The same eleven images passed the full matrix after Scout exited naturally
(full-mode stop 2.251 seconds). Application exits were normal in both runs.
The matrix and soak now wait for two Scout-free Windows samples before traffic;
the bounded preflight writes host-activity.json. Keep other validation/build work
idle as well. Do not disable security analysis or relax the 20-second threshold.
This mechanism does not retroactively prove the cause of older failures that
lack per-container evidence; their original status remains unchanged.

The owner-approved six-hour Issue #35 run completed PASS on the same qualified
revision and immutable images: all four clients completed 21600 monotonic seconds
with exit 0, zero RPC errors/OOM/restarts, at most six server HTTP/2 sessions and
late mean RSS growth 2.060/1.702 MiB below the 16 MiB limit. All run-owned resources
were removed. See RELIABILITY-RESULTS.md for independent verification and the
separate host/client clock domains. Historical failures keep their original status.
