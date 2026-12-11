# Currency precision validation

Related to #33. Validation date: 2026-12-11.
Base: `8a1feb79796971f9322920d5ba6f71d534741bcd` (current main, including merged PR #32).
Branch: `fix/33-currency-precision`.

## Numerical and real gRPC checks

`npm test` in the canonical currencyservice image runs nine tests: four numerical,
one real child-process gRPC integration test, and four existing telemetry tests.
All assertions are exact, with no tolerances. The numerical reproduction asserts
the old `304999999` fractional result and the corrected `305000000` nanos.
The real interface verifies EUR 10 -> USD `11.305000000`, fractional/negative
amounts, ties in both directions, identity at both int64 endpoints, conversion
above 2^53, INVALID_ARGUMENT and OUT_OF_RANGE.

An initial run exposed protobufjs optional Long discovery returning null in the
pinned runtime dependency tree. The unconfigured wire round trip changed
`9223372036854775807` into `-9223372036854776000`. Explicit use of proto-loader's
existing Long dependency corrected this; no dependency or schema changes were
needed. Initial failed runs and the pre-fix investigation remain in ignored output.

## Checkout and simulated payment

The full scenario orders two Trail Lanterns (USD 39 each) in EUR. An independent
Python Fraction oracle verifies per-item conversion and shipping before summing:

| Value | Exact EUR amount |
| --- | ---: |
| Item | 34.498009730 |
| Shipping (USD 8.99) | 7.952233525 |
| Total for two items and shipping | 76.948252985 |

At reviewed commit `ab824033b2434da38b278feb6f4dbd35af878e66`, the checkout
response and an additional direct PaymentService RPC were checked separately.
That established simulator compatibility, but did **not** observe the amount sent
by CheckoutService to PaymentService. That earlier acceptance claim is qualified
accordingly; the review follow-up below closes the boundary-observation gap.
Payment remains a card-validation simulator, so this does not establish external
settlement or ledger correctness. Existing checkout payment/shipping/email/cart-clear failure
scenarios remain enforced.

## Reproduction commands

From repository root with Docker Linux/amd64:

```powershell
node --test workloads/trail-supply/src/currencyservice/money.test.js
python workloads/trail-supply/validation/otel/run_lifecycle.py
python workloads/trail-supply/validation/otel/run.py --project trail-supply-validation-precision-final
python workloads/trail-supply/validation/otel/unit.py --output workloads/trail-supply/validation/otel/output/unit-precision-final
python -m unittest discover -s workloads/trail-supply/validation/otel -p test_lifecycle_cleanup.py
python -m unittest discover -s workloads/trail-supply/validation/build -p test_build_plan.py
python workloads/trail-supply/local/test_compose.py
```

## Execution results

- PASS: standalone numerical regression (4 tests).
- PASS: final service unit suite, all 13 runner checks across 11 services,
  including Node enabled startup/shutdown with an unavailable exporter.
- PASS: isolated bounded lifecycle run for currencyservice and paymentservice:
  respectively 271/255 business RPCs and 11/11 health requests, zero RPC errors,
  zero OOMs/restarts, normal clients and successful cleanup. Churn, active reuse,
  idle closure, reconnect and recovery assertions all passed.
- PASS: lifecycle cleanup failure-path suite (8 tests).
- PASS: build-plan contract suite (23 tests).
- PASS: local Compose contract suite (6 tests).

The final full telemetry run observed spans, metrics and correlated logs for all
11 services, with exact RED counter/attribute agreement and timestamp/severity
mapping. Full shopping/RPC/failure/concurrency/propagation and telemetry
assertions passed on the final image. Disabled mode also passed, including its
5.42-second shutdown. The all-mode run stopped at the unavailable shutdown bound;
it is not recorded as a fully passing matrix.

Focused final-image runs passed unavailable (7.42-second shutdown) and refused
(6.28-second shutdown), including no-export and normal process-exit assertions.
The focused Redis-unavailable failure-path run passed, including its 12.84-second
shutdown and successful cleanup. All completed final runs removed their owned
containers; the original investigation directory was preserved.
Earlier mixed runs were not accepted: one lifecycle attempt encountered a
missing health evidence file, and full-matrix attempts exceeded the existing
20-second unavailable-mode shutdown bound (20.78 and 33.90 seconds). These failed
outputs are retained. Assertions and timing limits were not relaxed; focused
reruns are reported separately rather than treating those runs as passes.

Raw logs, source
fingerprints, image identities and container states stay under ignored
`validation/otel/output/`; no private investigation files are committed.

## Limitations

This is bounded local validation. Existing static exchange rates, nano rounding,
other services' monetary implementations and the simulated payment model remain
limitations. Extended soak, release publication, final reliability acceptance and
downstream integration are outside this task. No issue is closed by this change.


## PR #34 review follow-up: checkout/payment boundary

The existing validation-only gRPC proxy now supports an explicitly armed payment
capture scoped to the test order's trace ID. It selects only Money fields from
the decoded `PaymentService/Charge`, forwards the original request bytes to the
real simulator,
and records the downstream RPC status. No card, address, email or complete
request/response payload is retained. `/mode` resets the capture; ordinary proxy
traffic is not recorded as payment evidence.

The scenario asserts exactly one captured call, matching the checkout trace,
with `currency_code=EUR`, `units="76"`, `nanos=948252985` and downstream status
`OK`. This is the actual request generated by CheckoutService. The old separate
PaymentService call has been removed. Item/shipping Fraction assertions and cart
clearance checks remain exact. The expected payment Money is a fixed independent
assertion, not only a sum reconstructed from checkout response values.

Focused reproduction (only the seven checkout application dependencies plus
Redis and proxy/probe; no frontend, loadgenerator, broad regression matrix or soak):

```powershell
python workloads/trail-supply/validation/otel/run.py --only precision
```

The command rebuilds the selected canonical images, verifies their source labels,
records image identities and uses the existing scoped cleanup and unchanged
20-second shutdown assertion. The proxy uses a read-only mount of the existing
protobuf contract. Application code, telemetry and production manifests are
unchanged by this review follow-up.

Focused execution result: **PASS**. Exactly one actual checkout Charge was
observed with EUR 76.948252985 and downstream status OK; item/shipping exactness
and cart clearance also passed. Selected application shutdown took
**6.67 seconds** against the unchanged 20-second limit, all seven
application services exited with code 0 without OOM, and scoped cleanup succeeded.
Raw boundary evidence and image records remain ignored under the review run's
output directory. This disabled-SDK focused result is not a repeat of the
unavailable-exporter or full reliability matrix.

The first focused attempt failed AddItem's unchanged 5-second deadline because
the new selected-service startup omitted Redis (it had only been created for
volume ownership). Adding Redis to that startup set corrected the harness;
no RPC deadline or assertion changed. Its failed output is retained. Syntax
checks and `git diff --check` passed. No unrelated successful suite was repeated.

## PR #34 review follow-up: shutdown evidence and reliability handoff

The two retained all-mode runs failed the runner's aggregate wall-clock assertion
around `docker compose stop -t 15` for ten application services: **20.78 s** and
**33.90 s**, against the unchanged **20 s** bound. Both had completed the
unavailable-mode shopping scenario. Both command logs show all ten services
reported stopped and subsequent scoped cleanup succeeded. This does not establish
normal exit codes in those failed phases: the assertion fires before the runner
inspects and saves shutdown states, and cleanup then removes the containers.

All eleven application image IDs in the second failed run exactly match those in
the successful isolated unavailable run (**7.42 s**). That isolated run records
exit codes 0 (143 for Java), no OOM kills and successful cleanup. In the first
failure currencyservice was fifth in the stopped-message order, and in the second
it was first; the last reported service varied. Message order is not per-service
latency and cannot identify the slow component. The original command logs lack
per-command timestamps or Docker stop/die events.

The reviewed precision change did not modify the runner's stop command/timer,
currency/payment telemetry shutdown handlers, watchdogs or gRPC idle settings.
Money conversion remains synchronous request work without a background queue or
shutdown hook. The same-image isolated result and successful bounded lifecycle
checks do not support a currency precision shutdown regression. The failure is
therefore tracked as an unresolved validation/runtime shutdown reliability
finding, separate from numerical acceptance. **Independence is supported, not
causally proven**: there was no matched pre-precision all-mode control, and host
contention, exporter drain, Compose overhead and service shutdown timing cannot
be distinguished from retained evidence. A pre-existing runtime defect or host
contention must not be presented as an established root cause.

For the subsequent reliability acceptance issue, retain the 20-second assertion
and collect before cleanup: aggregate monotonic start/end, Docker stop/die events,
per-container finish times/exit codes/OOM/restarts, service shutdown/exporter logs
and host load. Compare matched baseline and candidate runs without concurrent
validation jobs. Persist diagnostics even when the timing assertion fails. Do not
count scoped cleanup success as shutdown acceptance. No new all-mode, unrelated
successful suite or extended soak was run for this review follow-up.

The existing full-matrix failures remain failures. Numerical correctness and the
focused boundary observation do not claim final application reliability acceptance.
