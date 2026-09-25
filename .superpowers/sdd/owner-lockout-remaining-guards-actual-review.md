# Applied owner-lockout remaining guards: independent source review

## Verdict and scope

Accept the inspected Task 1 marker transport and Task 2 guards in the seven requested files at the pins below. No actionable P1/P2 defect found against frozen main `a7e728f0`, remaining-guards checklist `007667f9`, and marker-transfer correction `27264755`.

This is a source verdict, not GREEN or complete Task 2 acceptance. The direct child-memory SQL guard remains intentionally unapplied and outside this accepted subset. Connected Tasks 1–3, native custody qualification and the rest of the graph are not accepted by this review. No new test matrix is requested.

## Verified applied behavior

| Actual source boundary | Independent source check |
| --- | --- |
| `services/auth/owner_passkeys.py` | `_CredentialStepUpGrant.revoked_at` is required nullable, with no default. Its SELECT includes the column; its sole parser explicitly calls the strict retirement helper. Integrity precedes retirement denial, which precedes consumed/expiry checks. Consumption CAS includes `revoked_at IS NULL` without altering parameter order or consumed time. Existing assurance/source/current-owner/resource validation remains present. |
| `adapters/sqlcipher/owner_auth_repositories.py` | Prepared parsing explicitly supplies the strict marker. `_require_prepared_active` checks started→retired→expiry. Open→external_pending CAS requires a null marker. Execution CAS permits retired external_pending but not retired open; exact grant/receipt/order checks remain. Executed replay and receipted historical external_pending use started-only validation and preserve the marker. No update clears the marker or replaces expiry/DEKs. |
| `services/actions/proposals.py` | Both public records append defaulted nullable markers. Existing persisted `__post_init__` applies strict UTC validation to non-null markers while preserving timestamp ordering. The only `authority_retired_at=row.authority_retired_at` propagation is `_to_staged`; fresh pending construction remains unretired by default. Existing-row staging denies retired pending only after authenticated retry/evidence checks. `require_pending_current_in_uow` denies after authenticated open and exact binding. Raw authenticated history remains readable. |
| `adapters/sqlcipher/action_repositories.py` | `_proposal_from_row` explicitly parses the marker. Packed row transport still enumerates and encodes all TEXT/NULL scalars; `lock` reconstructs the public record after the worker boundary. `mark_executed` retains exact receipt matching and historical reconciliation without a blanket null-marker predicate or marker assignment. |
| `services/actions/claims.py` | The exact consumed-grant temporal SELECT now excludes revoked rows. Stored consumption equality and consumption-before-expiry remain the temporal contract, without current-clock substitution. |
| `adapters/sqlcipher/action_claim_repositories.py` | `mark_sent` preserves the earlier sent-idempotent return and rejects other non-pending states. Before mutation it invokes its existing required authority service with the same `self._uow`, exact current proposal/grant and `now`; it checks exact authority type/IDs before `_replace_exact`. No nested UoW or provider invocation appears. |
| `services/actions/executor.py` | Completed exact-claim/same-grant replay now invokes actual `require_durable_acceptance_in_uow` with exact claim/provider/receipt. Different-grant live consumption remains. Unreceipted existing claims retain all conflict/terminal/history checks, then require exact consumed context and pending-current authority before returning prepared execution. |

The worker-transfer distinction is preserved: the private credential grant crosses `run_sync` as a record and has no default; prepared/persisted public records are constructed after scalar/packed results cross, and staged records on the caller loop. The generic repository facade file still matches its prior `dee0e2a7` hash; no transfer-validator weakening was used.

## Preserved already-completed behavior

- `persistence.py` retains the strict helper: absent marker columns and malformed timestamps fail; SQL NULL alone becomes `None`. Its prepared marker default and `owner_recovery` purpose are present, matching the prepared reader dependency. The repository purpose set also includes that value. Purpose membership is not treated here as sufficient recovery authority.
- Current local `_GrantState.revoked_at` remains required without default. Its SELECT/parser, post-integrity liveness rejection and null-marker consumption CAS remain present. The separately added factory identity method is not a rewrite of those guards.
- The no-claim executor branch still receives the authenticated history original UUID. Only exact same grant takes durable acceptance; different grant or legacy `None` takes ordinary live consumption. The history implementation's hash remains `d5cfde78`; its UUID return follows request/decision/commitment/workflow checks, and corrupt history raises without fallback. No broad exception catch was added around that discriminator.
- `require_durable_acceptance_in_uow` still independently reloads exact proposal/receipt and, for claimed execution, the succeeded exact claim before accepted history validation. The new completed-claim call does not substitute a stub or mere receipt existence for this chain.
- `complete_post_commit` retains both live checks and disposes for only exact `current_subject_authority_required`. Retirement failures therefore propagate without inventing subject revocation. No blanket liveness rule was inserted into historical proposal opening.

## RED evidence and explicit remaining boundary

Read ROOT's saved `.superpowers/sdd/owner-lockout-guards-red-final.json`, SHA-256 `badad55651f00ed23be1fdccb71b5eb68bf95192efe13207fd69f322186169b4`. It records seven failures at the intended absent-guard/historical-replay assertions: pending proposal/claim, coordinator retry, completed claimed replay, prepared open/pending, and canonical unused/consumed grant consumers. It also records **one separate setup error** for child memory (`UNIQUE constraint failed: sessions.household_id`), 45 deselections, and two warnings. That setup error is not evidence that the child mutation guard was reached.

The actual `memory_repository.py` still matches original `3d4cedaa`; its joined proof SQL lacks both planned retirement predicates. This is the declared pending item, not an accidental omission silently accepted here. ROOT must finish its existing child setup/RED/guard workflow before claiming that lower boundary or complete Task 2. No tests or runtime were run by this reviewer, and pending GREEN is not inferred from the source verdict.

## Source pins and method limits

Production paths below are relative to `apps/core/src/tuntun_core/`.

| File | SHA-256 |
| --- | --- |
| `services/auth/owner_passkeys.py` | `af96b9b2b4374edecfcf356bd9fe74368eb238c0694fd5fa59d058cad2f5e06e` |
| `adapters/sqlcipher/owner_auth_repositories.py` | `b7492a8f19e3e1ea837c310d3ea031b5a30ff2465055af74e851655cbf5b4173` |
| `services/actions/proposals.py` | `a43d8a524513230fbd9b2c44abec9e2369a489fc705ebaa3ddb61cb1916ca96f` |
| `services/actions/claims.py` | `8b3d6d789c3b31fbe74c56919b1965c7cc69b9e1120f9f8ced6d376279e1f2dd` |
| `adapters/sqlcipher/action_claim_repositories.py` | `c431b9d4090b7c4b14a2240a2637247ac6684f8d7cc15c8ebf9c72b0a331da14` |
| `services/actions/executor.py` | `08f226823c9840dd2bfcb100d557b63c0c9f604343f89d8aa59705e7e8a3a12c` |
| `adapters/sqlcipher/action_repositories.py` | `98da6f4fecd5c25bc11723557228127bcd1aeeff06e08357d0859ec29fe58ff8` |
| `services/auth/persistence.py` | `6d7b2c6e390ed4be80b949bf79a9677d393493e2a84c59e222128316c95ae961` |
| `services/auth/local.py` | `3f7b3e1f7c4faccb2d8e3a1a80abd728bfced5136fa1afc8582c90afe49996d3` |
| `services/actions/approval_history.py` | `d5cfde7849a778e54c6d380cacbb1debf236e88a19e53536825d660821971ca6` |
| `adapters/sqlcipher/memory_repository.py` | `3d4cedaabd7952167068a2e7ad7ade8188f796f9a90a8c7b1aa8c9002aa3c907` |

This review compares actual relevant functions, SQL, imports, data paths and recorded prior inspection with the approved checklist. It does not claim an exhaustive byte-inverse proof for every unrelated concurrent edit in these files. Only this Markdown artifact is authored; no Python/source/test edits, imports, runtime, Git or network operations occurred.
