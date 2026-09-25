# Task5B pure approval projection report

Status: DONE, frozen for independent review and root fresh verification. Only the
two new assigned source/test files and this report were created. No shared file,
SQL, bootstrap, public contract or installed behavior was changed.

## Delivered

- Exact four-field frozen/slotted ProjectedApprovalRequest and pure
  project_approval_requests(history, *, now) interface.
- Exact history/tuple/request/fact/key validation, domain revalidation, whole-input
  duplicate/dangling/household/lifecycle/time rejection before any folding.
- Approved/rejected use original reviewed_at, including structurally permitted
  null historical review; deadline cannot erase a completed verified decision.
  Strict-before-deadline closure is closed; equality/after becomes expired;
  untouched requests use exact now>=deadline. No workflow inference.
- Exact underlying memory key/version/target/household/full-draft folding;
  supporting decisions cannot override the memory's own state. Intention without
  underlying remains independent, as do record delete/export and enrollment/cancel.
- Deterministic created-time/namespace/UUID-bytes/version ordering over the full
  canonical tuple; no filters/page cap/tokens/current-authority hint.
- Fixed finite presentation partition matches the existing producer's closed
  action-name vocabulary, rejects unknown/mismatched kind/action, and does not
  consult current registry/risk/assurance. Guardian-review is never emitted.

Root clarified terminal_unknown during implementation: a closure needs known
closed_at to distinguish invalidation-before-deadline from elapsed expiry. Unknown
closure time rejects whole input; known terminal_unknown uses the same boundary
with approval.closed.unknown. Nullable human reviewed_at remains explicitly
allowed. No frozen C2/domain edit was needed.

## Test construction and scope

66 projection cases use local synthetic metadata and the actual signer/C2
verification for ordinary positive histories; no imports of other tests or fake
verifier callbacks. Malformed-history cases deliberately mutate the verified
result. Two declared-but-not-currently-emitted C2 shapes (nullable human review,
terminal_unknown closure) are exercised by explicit fact replacement and clearly
do not claim a newly admitted legacy producer cohort.

Coverage includes five kinds, underlying create/replace/delete across five
states, exact closure/expiry boundaries, original review preserved beyond expiry,
actor distinct from target, multiple decision/expire folding, intended staging,
record/enrollment independence, ordering permutations, 101 canonical rows without
pagination, unavailable original memory facts, finite copy, no guardian hint,
invalid containers/types/keys/fields/duplicate/dangling facts/future times,
whole-input malformed folded rows, unknown/preemptive action denial and exact
relationship mismatches. Version1 is the existing domain; forged version2 is
rejected rather than inventing a second supported version.

These fixtures prove projection over authenticated synthetic metadata, not actual
event-writer or action execution integration. The function cannot reauthenticate
without keys; production must pass the actual C2 verifier result. Filtering,
limit1/100, cursors, public DTO assembly, eligibility and actual owner/consent
authorization remain the subsequent reader's responsibility.

## Exact RED/GREEN evidence

TDD skill used for the real callable RED; verification-before-completion used for
the final frozen-byte gates. No Git action was performed.

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_projection.py::test_empty_verified_history_projects_exact_empty_tuple -q --tb=short
```

Chunk `b013f1`, exit1, 1 failed in1.52s. The real verifier produced empty history;
project_approval_requests raised the temporary NotImplementedError at its body.
No missing import/fixture failure was called RED.

After authoring the initial matrix and before implementation:
`.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_projection.py -q --tb=short`
returned chunk `a7fed8`, exit1, 50failed in3.19s. Its large trace was truncated;
the isolated complete empty-callable RED above is the primary RED evidence.
After complete initial implementation the same module command returned
`e139db`, exit0, 50passed in2.37s. Additional boundary/clarification regression
cases increased this module to66 cases in the covering gate.

## Final frozen-byte verification

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_projection.py tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_approval_projection.py tests/unit/api/test_owner_approval_projection.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/api/owner_approval_projection.py tests/unit/api/test_owner_approval_projection.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-projection-mypy apps/core/src/tuntun_core/api/owner_approval_projection.py
```

- Final test start `4d28df`, session63565, polled same handle to `fd30c9`: exit0,
  **555passed in27.02s**. No warning from the pure test gate.
- Final Ruff `ffee8e`: exit0, All checks passed.
- Final format check `4026b4`: exit0, 2files already formatted.
- Final strict start `18aaf6`, session19304, polled same handle to `c5c4af`:
  exit0, no issues in1source. Existing informational note retained:
  `pyproject.toml: unused section(s): module = ['LocalAuthentication']`.

Intermediate disclosures: Ruff initially found one import grouping issue
(`6a2738`), fixed with apply_patch. First covering gate session21205 terminated
`b9fd3b` with555pass59.44s, but is not the final-byte gate. First strict session77254
terminated `6962e6` with one local variable-type assignment error: the optional
lookup reused an earlier nonnullable loop variable. Renamed it selected_fact
without behavior change, then reran all exact final commands above. Scoped Ruff
format was the only non-apply_patch file rewrite. Every nested result/session was
printed and same-handle-polled; **no live handles remain**.

## Frozen hashes

Read-only shasum chunk `161a59`, exit0:

```text
f2d88e971f2368ddf87e54bafdd414dffbdc6fb6f9404ecbc46074572acc0e9a  apps/core/src/tuntun_core/api/owner_approval_projection.py
12a125deac440e6eb232bada34573f4c790bc6f0b654643d7059eef527644d79  tests/unit/api/test_owner_approval_projection.py
```

## Self-review / handoff

Self-read the source against the entire released brief. No successful scaffold,
registry lookup, private body output, hidden filter, arbitrary summary fallback,
guardian hint or mutation authority remains. Unknown kind/action fails before a
row could disappear through dedup. No scope expansion or unresolved product
decision is required. Independent review/root verification are still necessary;
this does not complete SQL selectors, actual event writers, GET, installed owner
assembly, home readiness or Phase1.
