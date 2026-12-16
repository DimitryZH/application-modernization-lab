# Versioned Trail Supply platform handoff

Issue [#37](https://github.com/DimitryZH/application-modernization-lab/issues/37).
The primary path is AML → CI Build Platform → Docker Hub → Container Platform →
SRE Platform. SDP remains a complementary native Cloud Build delivery path, with
future external artifact intake. This handoff publishes no application images,
changes no downstream repository and deploys no infrastructure.

## Source release and reproduction

`trail-supply/v1.0.0` identifies immutable source commit
`e6a3be1aedebbca3573e7811bda8ceeb7f986c29` (merged PR #36).
[source-release.json](../source-release.json) records the full source identity,
deterministic all-component plan hash and acceptance linkage. The release tag is
annotated; consumers must resolve it to this SHA and reject any mismatch. Never
move/reuse published version tags. This is a source release, not an image release.

Use workload-scoped semantic versions: major for incompatible application or
portable interface changes, minor for compatible functionality, patch for
compatible fixes. Each version selects a new immutable SHA and explicitly
reevaluates acceptance. Contract schema versions evolve independently. Keep
source version, build execution identity, registry digest and platform bundle ID
separate. Future workloads select their own workload path/version; do not infer
selection from a display name or telemetry namespace.

From a new destination outside build contexts:

```powershell
git clone --no-checkout https://github.com/DimitryZH/application-modernization-lab trail-supply-source
git -C trail-supply-source config core.autocrlf false
git -C trail-supply-source checkout --detach e6a3be1aedebbca3573e7811bda8ceeb7f986c29
Set-Location trail-supply-source
python workloads/trail-supply/build_plan.py --revision e6a3be1aedebbca3573e7811bda8ceeb7f986c29 --components adservice cartservice checkoutservice currencyservice emailservice frontend loadgenerator paymentservice productcatalogservice recommendationservice shippingservice
```

Use the planner from that checkout, compare its canonical JSON SHA-256 with the
release record, verify materialized input bytes, and retain the plan with build
results. The verifier added by #37 runs from the handoff branch/commit:
`python -B workloads/trail-supply/validation/verify_baseline.py` (Python 3.10+,
Git history and release tag required). It compares committed acceptance inputs
and checks the complete plan without Docker or network access. It does not
certify arbitrary untracked files as a clean build context.

Reproducibility means retrieving identical source and deterministic declared
build inputs. Mutable base tags, OS repositories and incomplete dependency locks
prevent a byte-identical image guarantee. Use [BUILDING.md](BUILDING.md) for
clean LF checkout, per-component context/arguments and build verification.

## Contracts and accepted evidence

All eleven components retain contract v1, linux/amd64, no preparation or host
generation, final Dockerfile stage and full SHA `SOURCE_REVISION` labeling.
[RUNTIME.md](RUNTIME.md) enumerates every listener, dependency and profiler
setting; [TELEMETRY.md](TELEMETRY.md) defines all eleven signal contracts.
Loadgenerator is an auxiliary source build; include it only in a reviewed runtime
profile. Redis is external and never a twelfth AML build.

| Acceptance | Evidence and relation to selected source |
| --- | --- |
| Storefront, assets, catalog and owner acceptance | [Storefront results](../validation/STOREFRONT-RESULTS.md), [footer refinement](../validation/FOOTER-REFINEMENT.md); historical tested revisions remain recorded. Subsequent currency/reliability changes are covered below. |
| Exact currency and checkout/payment boundary | [Precision results](../validation/otel/PRECISION-RESULTS.md); qualified reliability matrix repeats numerical and actual Charge assertions. |
| Eleven builds, telemetry, RPC/failure/concurrency, Redis and shutdown | [Reliability results](../validation/otel/RELIABILITY-RESULTS.md), [sanitized identities](../validation/otel/RELIABILITY-IDENTITIES.json). |
| Six-hour currency/payment reliability | Same qualified revision `eb59779ba762beef689117741dadeb51e4c0b7ca`; 439,971 RPCs, zero errors/OOM/restarts; client monotonic durations ≥21600 s; maximum six sessions; RSS growth 2.060/1.702 MiB. This is a two-service soak, not an eleven-service six-hour claim. |

The verifier proves identical application/protocol/build/runtime/telemetry harness
inputs between the qualified revision and selected merge commit. It does not
claim that local images labeled with the earlier SHA were built at the merge SHA.
New CI images must carry the selected source SHA and undergo artifact/runtime
validation. Raw evidence remains local/ignored; sanitized identities and manifest
hashes are committed. Failed/incomplete historical runs remain non-passing.
PR #36 is merged and #35 is closed; accepted local evidence grants no release
trust, cloud acceptance or downstream promotion authority.

## Platform ownership and adoption gates

| Owner | Required handoff / next action |
| --- | --- |
| AML | Own source, protocols, assets, build/runtime/telemetry interfaces and application evidence. Provide version + full SHA + explicit component selection. Keep historical image mappings distinct from new artifacts. |
| CI Build Platform | Review workload selection before dispatch: current producer is fixed to `workloads/online-shop`, not Trail Supply. Generalize through a reviewed workload allowlist, same-revision planner and explicit publication mapping. Do not bypass this by changing a path in an unreviewed privileged job. |
| Docker Hub / CI | Use reviewed destinations and unique non-overwritten build tags. Verify manifest/config/platform and OCI source revision after publication; distinguish local/config IDs from manifest digests. Retain per-component build-result v1, contract/plan hashes, request/build run IDs, attempts and tooling/workflow revisions. No result or registry digest is fabricated here. |
| Container Platform | Review a Trail Supply profile/inventory and first-party allowlist before composing a full digest-pinned release. V1 currently fixes `application.name=online-shop`; decide a compatible profile mapping or versioned schema change explicitly. Historical third-party copies are not newly built first-party images. Require exact membership, traceability, registry checks, integration evidence and review. Record immutable Container commit + manifest path. |
| SRE Platform | Consume that exact approved bundle through a separate reviewed GitOps change; own Helm/Argo configuration, environment authorization, rollout/readiness, network policy, resource sizing, SLOs, alerts and rollback. Reconcile rendered image set with the bundle; preserve digest set across promotion. No current enforcement or Trail Supply deployment is claimed. |
| SDP (future) | Preserve source/build/digest/evidence identities for external intake alongside native Cloud Build. Review registry policy and producer authentication; do not invent a Cloud Build service account for an external producer. Any registry transfer must reverify destination bytes/digest. Independent verification, separate signing, digest-bound admission and deployment authorization remain SDP responsibilities. CI metadata or Container approval is not an SDP attestation. |

CI live acceptance and runner create/start/re-registration/template verification
remain pending in its documented producer path. Serialize requests and verify
ephemeral runner/VM cleanup; a successful Terraform apply does not prove a stopped
runner restarted. No dispatch is performed in this issue.

SRE must supply OTLP/gRPC collection and stdout JSON parsing: applications expose
no common Prometheus scrape endpoint or SDK log exporter. Preserve component
service names and `online-shop` namespace, explicitly set version/environment,
map RED metrics to SLO queries with identical numerator/denominator attributes,
and test collection, unavailable export and shutdown in the target runtime.
Allow at least the accepted 20-second aggregate shutdown budget and validate
target grace periods; isolate environments to prevent identity/state collisions.
Keep assistant/packaging disabled, profilers off and synthetic load opt-in.

Redis ownership includes source/license/update review, approved registry identity,
independent mirror equality, availability, network isolation and ephemeral state
lifecycle. [REDIS.md](REDIS.md), `redis.runtime.json` and `redis.source-v2.json`
are authoritative. Canonical mirror publication/equality/SDP attestation remain
pending even though local Redis/cart acceptance passed. Map AML `redis-cart:6379`
to SRE `redis:6379` explicitly. No public port, credentials or persistent storage
are required by the accepted profile. Preserve non-root/read-only/capability
restrictions and writable ephemeral `/data`; never flush shared carts. Production
authentication/TLS, persistence or HA requires separate review and acceptance.

## Architecture review references

Reviewed on 2026-12-16 (local repositories read only):

- [Portfolio target architecture](https://github.com/DimitryZH/cloud-platform-portfolio/blob/main/README.md): shared CI with complementary reliability/GitOps and trusted GCP delivery paths; target integration is not completed integration.
- [CI producer](https://github.com/DimitryZH/ci-build-platform/blob/079dea8c0b477cdf517f15fb543655584b77ed5b/docs/online-shop-builds.md).
- [Container release contract](https://github.com/DimitryZH/container-platform/blob/54f04cd9cd8b2e03fbd15401cd5a4fa708be1b6c/docs/release-contract.md).
- [SRE architecture](https://github.com/DimitryZH/sre-platform/blob/0a1c420011378a1e90cda9be3931012f2ac04abf/docs/architecture.md).
- [SDP release model](https://github.com/DimitryZH/secure-delivery-platform/blob/main/docs/architecture/release-model.md): verification/signing/admission stay separate from production and promotion.

Remaining limitations include simulated payment/shipping/email, static rates,
ephemeral carts, untested optional cloud backends, mutable external build inputs,
and no higher-churn/longer-duration or target-cloud acceptance. Downstream owners
must retain these limits with their release evidence.

## Issue #37 validation

2026-12-16: baseline verifier PASS (all eleven plans, canonical plan hash,
tag-to-commit resolution and qualified-input equivalence); existing build-plan
suite 23/23, render-only Compose suite 6/6, Redis contract suite 6/6 and storefront
suite 4/4 PASS. `git diff --check` passed. Compose checks used the CLI without
starting containers. No rebuild, runtime rerun or repeat soak was needed because
application, build and executable harness inputs are unchanged; evidence reuse
is explicit above. These checks do not close the downstream adoption gates.
