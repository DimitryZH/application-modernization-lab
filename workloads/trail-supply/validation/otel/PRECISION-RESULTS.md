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

The actual CheckoutService RPC succeeds and empties the cart. A PaymentService
RPC accepts that exact total and returns a valid transaction UUID. Payment remains
a card-validation simulator, so this does not establish external settlement or
ledger correctness. Existing checkout payment/shipping/email/cart-clear failure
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
