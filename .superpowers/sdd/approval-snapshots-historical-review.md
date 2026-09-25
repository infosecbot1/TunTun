# Historical-support snapshot proposal — independent SPEC+QUALITY review

## Verdict

**APPROVE. No blocking or advisory findings.** The corrected proposal is an exact, bounded migration of the six requested historical-support definitions. This is a source-only verdict; it does not claim application or runtime success.

The first review pass found that the proposed import example did not match the pinned source's combined producer import block. The proposal author corrected only that section. The reviewed version now says to insert `_accepted_action_sealed` after `_accepted_action_memory_production` while preserving all nine existing entries, and shows the complete resulting combined block.

## Exact review pins

- Corrected proposal: `approval-snapshots-historical-proposal.md` SHA-256 `79dd6ffcbe150fb82043292bae434efa02b28bde07bfa02ad5292b6a628dcb08`.
- Design: `approval-snapshots-historical-design.md` SHA-256 `a4d8e056e26a4eb518f2112f733cdcbac8047834029bd25a5c73af5ccd07941e`.
- Current snapshot source: `tests/integration/storage/test_owner_approval_snapshots.py` SHA-256 `a3529c1a805e9f6c274146a2a2e27f46dc627dc65e4725a0783c4adddc4c43c6`.
- Exact before-image: `/private/tmp/tuntun-snapshot-isolation.NUh9or/historical-before.txt` SHA-256 `a3529c1a805e9f6c274146a2a2e27f46dc627dc65e4725a0783c4adddc4c43c6`.
- Accepted producer: `tests/integration/storage/test_owner_approval_evidence_producers.py` SHA-256 `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Lockout support: `tests/owner_lockout_support.py` SHA-256 `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
- Owner custody: `tests/fixtures/owner_lockout_custody.py` SHA-256 `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

## Specification preservation

Bounded JavaScript source-text comparison verified **6 definitions / 10 cases**: four singleton definitions plus the unchanged three-value `grant_household`, `grant_subject`, `claim_proposal` matrix and unchanged three-value `detached_grant`, `duplicate_grant_match`, `wrong_subject` matrix. Every definition adds exactly the one-value accepted fixture axis, so cardinality does not expand.

The proposed bodies preserve all **25 original assertions** textually after whitespace normalization, distributed `7, 2, 3, 3, 5, 5`. They preserve all **3** `pytest.raises(ValueError)` scopes, each still enclosing only `verify_approval_history(snapshot, keys=_keys())` after the `verify=False` read and support-presence checks. The **11** snapshot reads match the original per-definition distribution `2, 2, 2, 2, 2, 1`, including order and verification mode.

The original **11 separate test transaction regions** become 11 separate committed `_canonical_sql` callbacks with distribution `2, 2, 2, 2, 2, 1`. A lexical call-order comparison found the same per-definition sequence of external/enrollment/staging helpers, foreign seed, `_grant`, `_claim`, `_decision`, `_receipt`, `_prepared`, `_enrollment`, `_consent`, sealed read and snapshot read. A balanced-call comparison found every direct `exec_driver_sql` expression and bound-value tuple textually identical to the corresponding original, preserving in particular:

- receipt/claim state update before proposal receipt update;
- claim deletion before grant deletion;
- prepared `claim_id` then `grant_id` binding order;
- detached grant insertion before enrollment rewiring;
- the real duplicate enrollment branch and genuine foreign-subject branch; and
- exact cancellation target, unrelated inventory and signed-decision order.

The already accepted `_accepted_snapshot_seed_other_household` is reused in both full matrix families. Its pinned implementation retains `initial_time = production.initial_time`, the original five-row authority seed order, one committed owned callback and the detached `(household_id, subject_id, session_id)` return. No duplicate seed or timestamp policy is proposed.

## Helper and authority quality

Balanced constructor comparison found the proposed `DiagnosticActionDraft` and `IdentityActionDraft` calls textually identical to the legacy helpers. The external draft retains `reachy.gesture_test`, `reachy`, a fresh resource UUID, `fixture-wave-v1`, and the original proposal, commitment, expiry and idempotency fields. The enrollment draft retains `identity.enroll`, actor resource/subject, `face`, profile version 1, exact separately committed consent UUID, reenrollment 90, and the original commitment, expiry and idempotency fields.

Both accepted helpers retain the required order: construct the exact draft, issue/attach real local provenance through `_accepted_action_attach`, call the public stage API, reload persisted sealed evidence through `_accepted_action_sealed`, then authenticate it with `_open`. The enrollment consent is committed in its own `_canonical_sql` callback before draft construction. The cancellation case uses the existing accepted stage helper and accepted sealed loader without inventing a new request path.

Callback boundaries are safe and explicit. The six seed callbacks return detached UUID tuples; update callbacks return a detached receipt UUID, detached `(other_grant, other_claim)`, nullable detached `extra` UUID, or implicit `None`; the consent callback returns one detached UUID. No callback returns a row, result, connection, runtime, UoW, model or owned original.

The proposal does not alter `_grant`, `_claim`, `_receipt`, `_consent`, `_prepared`, `_enrollment`, `_decision` or their original byte/metadata literals. Those remain deliberately schema-valid historical support only: `synthetic-support-only`, `b"g" * 32`, `b"c" * 32`, `b"r" * 32`, `b"s" * 32`, and the prepared mutation's original commitment/ciphertext/nonce/wrapped-key bytes remain sourced unchanged. Authenticity continues to come from the real public-staged signed request and `_signer().seal_decision` bound to it. Nothing in the proposed executable code claims consumed authentication, real provider dispatch, receipt-MAC verification, authenticated consent, or executed enrollment/cancellation.

## Scope and quality boundary

The proposal changes only one import entry, adds two accepted-local helpers, and replaces the six named definitions. It introduces no new owner/factory/authority/policy behavior, no second composition, no nested canonical worker, no FK relaxation, no observer, no expected failed write, no cleanup path and no production change. Each case retains one canonical exercise, one accepted full composition, terminal worker settlement and final custody observation. Neighboring tests and all legacy helpers remain available to deferred consumers.

Review method was limited to ordinary source reads, SHA-256 reads and JavaScript text comparison. No Python, imports, statics, collection, runtime/native execution, Git operation or production-source edit was performed.

## Applied-source review

**APPROVE. No blocking or advisory findings in the applied source.** The final snapshot source is SHA-256 `205f234e11361bf340e09518b07425d279fb2d98ae149b917b3bd386828618d5`; the exact historical before-image remains `a3529c1a805e9f6c274146a2a2e27f46dc627dc65e4725a0783c4adddc4c43c6`.

Independent formatter-normalized source comparison found both added helpers and all six applied test definitions exact to corrected proposal `79dd6ffcbe150fb82043292bae434efa02b28bde07bfa02ad5292b6a628dcb08`. The normalization ignored whitespace and formatter-added trailing commas only; identifiers, calls, strings, values, operators and ordering remained exact. The six decorator sets are also exact, preserving the two three-case matrices and four singleton cases.

A raw-text exclusion comparison removed only the two intended migration regions, the new `_accepted_action_sealed` import entry and the obsolete `_seed_owner_authority` import entry. The complete remaining source matched the exact before-image byte for byte. This independently confirms that neighboring code was untouched. The narrow cleanup is correct: after both direct foreign seeds migrated to `_accepted_snapshot_seed_other_household`, `_seed_owner_authority` had no remaining reference in this module. Its defining module remains unchanged, and repository search still finds its external consumers; only this newly unused import was removed here.

The saved static artifact `approval-snapshots-historical-static.json` (SHA-256 `d1341e4652317acc548791469e410591b6786dd96255fadf774eacdb554db656`) records final successful checks at target SHA `205f234e…`: exact normalized original bodies and helper drafts/staging, callback counts `2,2,2,2,2,1`, assertion counts `7,2,3,3,5,5`, read counts `2,2,2,2,2,1`, 10 cases and 38 unchanged non-import nodes. Its two final records both have exit code 0; the second reports `All checks passed!` and `1 file already formatted`.

## Saved execution and manifest audit

The saved native artifact `approval-snapshots-historical-final26.json` (SHA-256 `80d3abbb169abd6f0812e7b1372cf2c773d91850170338461a5e7e6630662c36`) contains 18 unique named selectors: 15 snapshot definitions plus the direct-memory composition control and two composition regressions. Source-text inspection gives 23 snapshot cases—11 singleton definitions and four three-value matrices—plus the three non-snapshot controls, for 26 executed cases. This includes the prior accepted snapshot slice as well as all 10 new historical cases.

The artifact's terminal record is chunk `96e4ac`, session `31538`, exit code 0: **26 passed, 2 warnings in 15.51s**. Both warnings are recorded dependency/plugin warnings (`LangChainPendingDeprecationWarning` and the existing `PytestAssertRewriteWarning` for `tests.owner_lockout_support`); no failure, error, skip or xfail is reported. This review read the completed artifact and did not rerun native execution.

The fresh manifest artifact `approval-snapshots-historical-final88.json` (SHA-256 `02717791480df596de0c957c7341bda7c459ccfe7f56e77854b5dada8f736e23`) contains 88 before/after paths. Independent JavaScript hashing of every current path matched every recorded post-state exactly. Recomputing the manifest delta found exactly one changed path, `tests/integration/storage/test_owner_approval_snapshots.py`, and 87 unchanged paths, matching the artifact's declared delta and count.

This applied/execution audit used only ordinary source and artifact reads, SHA-256 reads and JavaScript comparison. It performed no Python/import, static command, collection, runtime/native execution, Git operation or production-source write.
