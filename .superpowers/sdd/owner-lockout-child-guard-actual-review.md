# Owner-lockout child fixture and lower-writer guard: actual-source review

## Disposition

Accepted for this bounded actual-source delta; no actionable P1/P2 finding. The fixture implements the authorized relational session amendment, and production adds exactly the two already-required direct SQL retirement predicates. This is an implementation/conformance review, not independent reapproval of this reviewer's authored session amendment. No new cases, runtime, or whole-feature acceptance is claimed. GREEN remains ROOT's separate responsibility.

## Identities inspected

| Artifact | SHA256 |
| --- | --- |
| Frozen `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md` | `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da` |
| Accepted child fixture amendment | `aa1e1cecf323d342454828f8759ae55fe3870c21377d93bb2685b7a3b50de77d` |
| Initially reviewed `tests/owner_lockout_support.py` | `bce77fdb3bdc80322698d3a9ae096a1973a2df9c551edc7abb81840c83b2727c` |
| Formatter-only support successor, accepted below | `a273516aabd9b2cfce27b165ee4624c24551e634d1f0dc6b85efc9f9af2a6e2b` |
| Current `memory_repository.py` | `10306f143074f29050c680281f30f52862cbba593e798c208f4ff0bee497bb1f` |
| Inspected `test_owner_lockout_transaction.py` | `c9ad9b69ff030bf2bdff02bf34db7862f419b6daae55f4f75c80cc96d318daf8` |
| Unchanged shared custody helper | `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956` |
| Saved `owner-lockout-child-red-final.json` | `e79f56fa6be000044f230ec15e2f68214564cf2c23b4a7e33cd70734910ce8f6` |

All inspection was read-only source/text work. Only this Markdown was written.

## Fixture delta and original preservation

The two actual insertion blocks at support lines 1326–1366 and 1388–1403 match the amendment. Deleting exactly those blocks and their one separating blank restores the **entire** support file to the reviewed pre-amendment SHA256 `8b583085cbf59cbdb714d7f2e65fd1d95cfd94a599583674284356731fb3277a`. There is no hidden supporting edit in that file.

- The first block verifies the exact existing owner row, then conditionally changes only `state`, `last_activity_at`, and `closed_at`, using the original id/household/device/owner speaker/state/timestamps. Rowcount must equal one. Full readback proves every other column unchanged.
- Both existing subject/session INSERTs remain byte-identical. The child remains a distinct active child-speaker session, not a relabeled owner row or deliberately closed surrogate.
- The second block checks that the new child row is the household's sole unclosed session and that all its fields match the intended live fixture row.
- All three writes remain inside the existing `existing_child(tx)` callback through `_canonical_sql(..., commit=True)` at line 1405. Same-factory `owner_original` custody and the outer bounded `_canonical_await` are unchanged. An assertion/INSERT failure rolls back the earlier closure; no cleanup or retry repairs it.
- Genuine guardian-consent issuance, authenticated local source/evidence, staged child memory/action, and consumed owner passkey grant remain unchanged. The fixture positive direct-write control still rolls back and asserts full database equality (1579–1584). Phase setup still completes before snapshot/reservation/factors and the clock advance.

As documented in the amendment, this is a relational fixture lifecycle adjustment, not evidence of live-voice admission/closure. It preserves the historical owner speaker/bindings and does not bypass a service liveness check.

## Production delta and guard placement

The frozen main plan at lines 429–433 requires both predicates. Current `memory_repository.py:87,89` adds exactly:

```python
        "AND grants.revoked_at IS NULL "
        "AND actions.authority_retired_at IS NULL "
```

They are separate conjuncts in the existing same-transaction joined proof SELECT, not adjacent lines in the actual file. Deleting only these two source lines restores the **entire** production file to SHA256 `3d4cedaabd7952167068a2e7ad7ade8188f796f9a90a8c7b1aa8c9002aa3c907`.

Either retired marker now excludes the authentic old proof row and enters the existing `child memory mutation requires action-backed approval` denial at lines 103–104. There are no changed parameters, new joins, fabricated authority, fallback reads, or suppressed SQL errors. Existing exact transaction/proof identity, assurance/source, consumption timestamp, canonical binding, parameter commitment, persisted operation/target/version, and child decision/content checks remain intact.

`_insert_memory_record` calls this proof guard before its INSERT (391–405); `_replace_memory_record` calls the same guard before its actual update (455–463, 482+). Thus the two predicates protect the real shared mutation boundary rather than relying on a higher route or prior live loader. This source fact does not claim an additional replace-path runtime case.

## Existing oracle and saved RED

The existing single child selector still verifies the real consumed grant and pending action are unretired, performs an immediate pre-finish lower-write positive control with full rollback equality, finishes the genuine replacement, checks exact grant/action marker-only changes, and checks preserved subject/owner/consent/memory/evidence tables (`test_owner_lockout_transaction.py:1370–1439`). Its post-finish call constructs the genuine proof against that exact transaction, requires the precise denial, and requires full database equality plus empty qualification evidence afterward (1441–1458). No test assertion or case was added/relaxed for this correction.

The saved ROOT terminal result has exit code 1 and **one `DID NOT RAISE PermissionError` failure at the intended post-finish lower-write assertion**, with two warnings in 44.25 seconds. Its position confirms setup, both positive controls, finish, and preceding retirement/preservation assertions were reached successfully in that run. It is genuine pre-predicate behavioral RED, unlike the earlier session uniqueness setup error. The saved JSON file identity is recorded above; this review did not execute it or infer GREEN from it.

Scope remains the already-approved child lower-writer guard and its fixture repair. No Task 4 qualification, new session product API, installed operation, or larger owner-lockout completion is asserted.

## Formatter-only successor

ROOT formatted the support file during this review. The final SHA256 is `a273516aabd9b2cfce27b165ee4624c24551e634d1f0dc6b85efc9f9af2a6e2b`. Read-only exact inverses independently confirm that the only subsequent differences are wrapping the two `exec_driver_sql(...).mappings().one()` chains and parenthesizing/wrapping the `active_sessions` call chain. Reversing only those three formatting changes restores the complete `bce77fdb…2727c` file. Removing the two added blocks directly from the formatted successor also restores the complete `8b583085…3277a` pre-amendment file.

Acceptance therefore includes the formatter-only successor. The fixture blocks now occupy lines 1326–1370 and 1392–1411; prior line anchors above refer to the initially reviewed file. Production remains `10306f14…bb1f`. The saved RED is associated with the preformat semantics, not represented as a run against the later byte-current file; GREEN remains unclaimed.
