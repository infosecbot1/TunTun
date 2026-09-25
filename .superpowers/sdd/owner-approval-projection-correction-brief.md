# Projection review correction — exact pure release

Root main-read review bb1190, complete projection source/test1e40a3/90bd9e/4d3ad6,
and implicated C2 source/tests da0b19. Review I1/I2 and M1 are adopted with the
technical qualifications below. This is bounded corrective work, not new policy.

## Exact ownership and current freeze handoff

SOURCE RELEASED to owner_privacy_ui_implementation for exactly:

- apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
- tests/unit/api/test_owner_approval_history_verifier.py
- apps/core/src/tuntun_core/api/owner_approval_projection.py
- tests/unit/api/test_owner_approval_projection.py
- NEW .superpowers/sdd/owner-approval-projection-correction-report.md

Four beforecopies/hashes are preserved under owner-approval-projection-correction-before/.
Accepted domain7e37c810, repositoryd49645da, port5717a2a1 and all selector bytes
remain FROZEN. No other source/test/fixture edit. Selector author has explicitly
released its SQL lane after terminal31pass and82combinedpass (e91566/607d1c).
Root all handles are terminal (560pure24c249/strict1458f1). No SQL runs/importing
concurrently changing source are authorized until corrective source freezes.

Do not update accepted manifests yourself. Their C2 entries become pre-correction
baselines, not acceptance of revised bytes. Root owns review/fresh gates/acceptance.

## I1 — exact known key and constant-time comparison

1. In C2, after the exact real signer opens each complete request envelope, require
   every non-null memory_draft_commitment to name the current exact configured
   keys.request_decision_material.key_id. This applies to underlying memory alone,
   intention alone and paired intentions; unknown keys cannot gain legitimacy
   merely because both signed requests repeat the same unknown nested key.
   Existing domain revalidation already closes algorithm/value grammar. Retain it.
2. Replace the intention/underlying digest equality in C2 and projection with
   complete algorithm/key equality plus hmac.compare_digest of canonical digest
   strings. Small private helpers in those two modules are sufficient; no change
   to frozen evidence domain, new key interface or private draft lookup is needed.
3. The same C2 helper should replace its two request-commitment dataclass equalities
   for decision/closure binding. Keep all existing checks; there is no new legacy
   cohort or fallback. Do not replace unrelated scalar equality wholesale.
4. Projection remains keyless. Its comparison checks exact validated values but
   cannot independently decide which key is trusted; that responsibility remains
   C2's real authenticated boundary, as the existing interface explicitly states.

Important qualification: the nested value has no purpose field and this body-free
reader cannot recompute a private draft's MAC. The accepted producer's actual
commit_memory_draft helper establishes the fixed purpose. Outer signatures bind
that producer metadata; reader key validation and equality enforce the adopted
relationship. Do not claim to prove an arbitrary nested digest's cryptographic
preimage/purpose from shape alone or add private-body disclosure to do so.

Write paired real-signer/C2 unknown-key regression(s) first and demonstrate genuine
failure to reject in both full verify and authenticated stage-one selection, with
valid known-key positives. Cover unknown nested key in each standalone cohort too.
Existing unequal valid-draft digest regression stays. Unsupported algorithm is
already rejected by the real closed domain/signer; do not mislabel a setup failure
before C2 as its behavioral RED. A focused spy may observe the real compare_digest
call while delegating to the original function, never replace verification with an
always-true mock. Cover MAC use for intention and event owning-request linkage.

## I2 — decisive/elapsed support does not control underlying state

Add valid real-signer/C2 positives for accepted memory.approve/edit_approve/reject
support actions with an independently valid different underlying lifecycle, and
for undecided support observed exactly at/after its own expiry. Give underlying
and support unequal lifetimes where needed so borrowed expiry is observable.
Underlying memory's own approved/rejected/pending state must win; all support
facts still validate before folding. Do not manufacture VerifiedDecisionFacts
to claim these actual authenticated cohorts. Record fixture semantics honestly:
these remain synthetic signed history, not actual mutation-writer integration.

## M1 — finite display vocabulary parity

Add exhaustive regression of current producer-supported action/kind vocabulary
versus the projection's finite partition, with no missing/extra/overlapping cohort.
Source inspection presently confirms exact parity. Tests may inspect the frozen
producer mapping; production projection must not import current policy registry
or infer historical risk from it. Use actual projection for supported action
fixtures where possible. Do not create a new public summary string.

## Gates and handoff

Use TDD for I1 and genuine RED before changing production. I2/M1 may pass against
unchanged production because they strengthen missing witnesses; report that,
not a fictitious bug reproduction. Freeze all four files then run:

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_projection.py tests/unit/actions/test_local_execution.py tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/api/test_owner_approval_history_verifier.py apps/core/src/tuntun_core/api/owner_approval_projection.py tests/unit/api/test_owner_approval_projection.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/api/test_owner_approval_history_verifier.py apps/core/src/tuntun_core/api/owner_approval_projection.py tests/unit/api/test_owner_approval_projection.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-projection-correction-mypy apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py apps/core/src/tuntun_core/api/owner_approval_projection.py
```

Preserve/print complete nested handles and same-handle poll to terminal. Root
and a separate reviewer then examine the before-relative full change; root runs
fresh pure/static and final selector+producer SQL against the final C2 bytes.
No whole GET, event writer, installed/home or Phase1 acceptance follows yet.
