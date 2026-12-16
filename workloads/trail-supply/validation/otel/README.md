# Trail Supply telemetry validation

The inherited harness is local to this workload: all application contexts,
protocols, contracts, manifests, probe code and output paths resolve here.
Validation image/cache prefixes are `trail-supply-validation-*`; broad runs use
unique `trail-supply-validation-*` projects, focused Redis runs use
`trail-supply-redis-*`. Service IDs and telemetry namespace stay unchanged.

Historical results are linked in [source lineage](../../docs/UPSTREAM.md); no
copied result file establishes Trail Supply acceptance. Current local execution results, including the completed six-hour soak, are recorded
in [reliability acceptance](RELIABILITY-RESULTS.md). The pinned Redis canonical mirror retains its
inherited pending publication/equality/attestation prerequisites.

## Reproduction

Requires a running local Docker Linux/amd64 engine, Compose v2, Python, Git,
registry/package access and capacity for eleven source builds. From repo root:

```powershell
python workloads/trail-supply/validation/otel/run.py
python workloads/trail-supply/validation/otel/run_redis.py
python workloads/trail-supply/validation/otel/unit.py
```

`run.py` builds locally, runs shopping/RPC/failure/concurrency/sampling/exporter/
shutdown checks, records image labels and source fingerprints, and cleans up its
own project. `--only full|disabled|unavailable|refused|redis|precision` narrows scope;
`--skip-build` still rejects stale image labels. Outputs remain under ignored
`output/<project>/`. No runner publishes images or modifies the canonical manifest.

The transparent fault proxy, optional HTTP fixtures, probe and Collector are test
resources. Assertions retain exact counters, duration counts, context parentage,
privacy canaries and correlated safe log checks. Redis infrastructure signals
remain separate from application SDK export. Cleanup destroys only the synthetic
data in that run's project; images, compiler caches and evidence remain local.

`unit.py` uses read-only source mounts and container-local compilation, plus
Trail Supply-specific dependency-cache volumes. Java tests run during its build.
Recommendation tests include both `test_telemetry` and `test_catalog_deadline`.

## Manual visual review

Use [local Compose](../../local/README.md), which has direct service connections,
no fault proxy/Collector, no automatic cleanup and no loadgenerator by default.
Do not browse the acceptance stack during exact telemetry measurement.

## Bounded gRPC lifecycle regression

```powershell
python workloads/trail-supply/validation/otel/run_lifecycle.py
```

Builds only currencyservice, paymentservice and a validation-only Go health client;
runs existing Node telemetry tests and real connection churn/reuse/idle/reconnect
checks. It does not start a soak or publish images. Requires Python, Git, Docker
Linux/amd64 and build-time registry/package access. Runtime containers use an
isolated internal network with no published ports; SDK export is unavailable.
Raw output stays ignored and cleanup removes only run-owned containers/network.
See [troubleshooting](../../docs/TROUBLESHOOTING.md) for coverage and limitations,
and [focused results](LIFECYCLE-RESULTS.md) for the executed validation record.


## Currency precision regression

`npm test` in the currencyservice image includes exact numerical tests and a real
gRPC server test, including signed int64 endpoints and overflow status codes.
The full `run.py` scenario also asserts exact EUR checkout item/shipping totals
with an independent Fraction oracle and captures the actual CheckoutService
Charge Money at the validation proxy, scoped to the order's trace ID. The original
request is forwarded unchanged to real simulated payment; only Money/status are
recorded, never card data. To run only this boundary check and its seven checkout
application dependencies (plus Redis), run from the repository root:

```powershell
python workloads/trail-supply/validation/otel/run.py --only precision
```

The existing shutdown bound remains unchanged.
See [precision results](PRECISION-RESULTS.md) for commands and outcomes, and
[troubleshooting](../../docs/TROUBLESHOOTING.md) for rounding policy and limitations.


## Reliability acceptance and extended soak

See [reliability preparation and results](RELIABILITY-RESULTS.md) for the tested
revision, image identities, resource budget, thresholds and approval gate.
The versioned soak harness is soak/soak.py. Its --smoke profile is bounded to
65 monotonic seconds per client; it never establishes six-hour acceptance.
Six-hour execution requires explicit owner approval and --prepared-images from
a completed passing smoke on the identical committed source/harness.
Windows matrix/soak preflight waits for Docker Scout to finish without changing
security settings. Keep other host workloads idle; shutdown must remain below 20 s.
