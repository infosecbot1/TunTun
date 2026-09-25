# Owner Approval Projection Correction Report

## Status and scope

DONE and frozen for independent corrective review. Modified only the four released files and created this report:

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py`
- `tests/unit/api/test_owner_approval_history_verifier.py`
- `apps/core/src/tuntun_core/api/owner_approval_projection.py`
- `tests/unit/api/test_owner_approval_projection.py`
- `.superpowers/sdd/owner-approval-projection-correction-report.md`

The evidence domain, repository/port, SQL selector, private bodies, public contracts, composition, and other tests remained unchanged.

## Delivered corrections

- C2 now rejects every non-null nested memory-draft commitment unless its key ID is the exact configured approval-history key. This applies before relationship folding, so an underlying-only, intention-only, or paired cohort cannot legitimize a repeated unknown nested key.
- C2 uses one complete commitment comparator—exact algorithm and key plus `hmac.compare_digest` over the canonical base64 digest—for intended-stage draft relationships and both decision/closure owning-request bindings.
- Projection remains keyless and performs the same complete constant-time equality for bypass/mutation revalidation. It neither receives keys nor claims to authenticate the nested digest's purpose/preimage.
- Real-signer/C2 tests cover known and unknown nested-key underlying-only, intention-only, and paired cohorts through both full verification and stage-one selection. A delegating digest spy proves the real comparison is reached for intended-stage, decision-owner, and closure-owner links.
- Authenticated positive projection witnesses now show accepted approve/edit-approve/reject support and exactly/just-after-expiry support cannot override the underlying memory lifecycle.
- An exhaustive regression partitions the complete current `PHASE1_ACTION_PROVIDER_ACTIONS` set into non-overlapping memory, identity, provider, budget, and sensitive cohorts and invokes actual projection for each action.

## TDD evidence

### I1 genuine C2 RED

Tests were added before production changes and run with:

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_verifier.py -k 'unknown_nested_memory_draft_key or relationship_and_event_bindings or intended_memory_proposal_requires' -q --tb=short
```

Chunk `b94d48`, exit `1`, 2.86 seconds:

```text
.FFFFFFF                                                                 [100%]
...
Failed: DID NOT RAISE ...
...
assert (nested, nested) in calls
7 failed, 1 passed, 101 deselected in 1.19s
```

All six real outer-signed unknown-key cases were incorrectly accepted: three cohorts through each of full verify and authenticated stage-one selection. The seventh failure proved the nested and event-owner relationships did not call the required comparison.

After the C2 correction, and after extending the same spy to both decision and closure owning-request paths, the final focused rerun was:

```text
chunk 1bb5f6, exit 0
........                                                                 [100%]
8 passed, 101 deselected in 1.62s
```

### Projection comparison RED and witness-only additions

The first focused projection run, chunk `2e561e`, exited `1`. Six failures were test-fixture mistakes: C2 reconstructs authenticated request objects, so identity assertions against the pre-verification fixtures were invalid. Those assertions were corrected to exact value equality; this was not counted as product RED.

The corrected focused run used:

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_projection.py -k 'authenticated_accepted_support or authenticated_elapsed_support or intended_draft_and_event_bindings or finite_projection_partition' -q --tb=short
```

Chunk `a9aacb`, exit `1`, 3.62 seconds:

```text
.....F.                                                                  [100%]
assert (digest, digest) in calls
E   AssertionError: ... in []
1 failed, 6 passed, 66 deselected in 1.79s
```

This is the genuine projection I1 RED. The six I2/M1 cases passed unchanged behavior, as expected: they close missing evidence rather than reproduce a product defect.

After adding the projection comparator, the same focused set (with the precise renamed comparison test) returned chunk `759bd1`, exit `0`:

```text
.......                                                                  [100%]
7 passed, 66 deselected in 4.72s
```

## Final frozen-byte gates

### Pure covering gate

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_projection.py tests/unit/actions/test_local_execution.py tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
```

Chunk `b8bae2`, terminal exit `0`, 14.50 seconds:

```text
........................................................................ [ 12%]
........................................................................ [ 25%]
........................................................................ [ 37%]
........................................................................ [ 50%]
........................................................................ [ 62%]
........................................................................ [ 75%]
........................................................................ [ 87%]
......................................................................   [100%]
574 passed in 12.44s
```

### Static gates

An initial check correctly reported two overlong lines (`b117b9`) and format changes required in those same two files (`ea2873`). Both were corrected manually with `apply_patch`; no formatter rewrote source.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/api/test_owner_approval_history_verifier.py apps/core/src/tuntun_core/api/owner_approval_projection.py tests/unit/api/test_owner_approval_projection.py
```

Chunk `ac0cb3`, exit `0`: `All checks passed!`

```sh
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/api/test_owner_approval_history_verifier.py apps/core/src/tuntun_core/api/owner_approval_projection.py tests/unit/api/test_owner_approval_projection.py
```

Chunk `ea2873`, exit `0`: `4 files already formatted`

```sh
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-projection-correction-mypy apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py apps/core/src/tuntun_core/api/owner_approval_projection.py
```

Chunk `e5cfd8`, exit `0`, 6.04 seconds:

```text
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 2 source files
```

The mypy line is the existing informational configuration note. No test/static command yielded a live session; every listed invocation returned its terminal exit code in the original response.

## Frozen hashes

```text
47c2c491cace2945f8576f7e150bff637ed9090f5dfad1362788b62e6c595fd3  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
55bba23e295fa3ddb5c99234c2297e418c87228b10e50da80b7563f7b541648e  tests/unit/api/test_owner_approval_history_verifier.py
88bcbe2446f28ddb4a4abc93ae74343825062edba6530df84a6dbb286a5e0961  apps/core/src/tuntun_core/api/owner_approval_projection.py
8ae309a0f7af88960be735fc1f66c24040103f4b13591c38590194a0f8d1a96e  tests/unit/api/test_owner_approval_projection.py
```

## Self-review and concerns

- The exact-known-key check occurs only after the real outer request has authenticated and revalidated; it does not parse or trust unauthenticated nested metadata.
- The comparator deliberately short-circuits on public algorithm/key disagreement and uses constant-time comparison for the MAC when those exact metadata fields agree.
- No private draft is loaded or recomputed, and the code makes no new claim that shape/equality alone proves a nested digest's preimage or purpose.
- Supporting-action tests cross the real signer and C2 verifier; they remain synthetic signed-history fixtures and do not claim mutation-writer integration.
- No unresolved concern within the corrective scope. Root fresh pure/static and selector/producer SQL gates plus independent review remain required for acceptance.
