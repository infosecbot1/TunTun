# Pure history snapshot test preparation

Authoring-only, not RED/GREEN or acceptance. Created only `tests/unit/api/test_owner_approval_history_snapshot.py` and this note. No Python import, collection, execution, statics, SQL, source/old-test edits or live activity occurred. Task2C stays frozen. The future production import in the authored file is intentionally unexecuted; missing-module failure must not count as behavioral RED.

Final test SHA256: `51c1dae1a9a15b779ee73490476fa5f78c4aeacd6d64e6eecabf2bc88bd44175` (1efa2f). Authoring is frozen for root review/release; formatting and executable verification remain pending authorization. Root's bounded correction makes the positive memory row actor equal its target, consistent with actual staging, without introducing a new equality test or normalization rule. Separately corrected the memory preflight's grant-nullability wording after reading AuthContext's validator: legitimate elevated grant-backed contexts require grant/subject; the real direct-path gap is absent consumed-grant authenticity lookup and distinct deciding-action proof. No imports/statics/tests accompanied either correction.

## Authored scope

- All nine exact closed row types, typed primitive preservation, frozen slots snapshot/rows, no dictionary escape, empty and mixed snapshots.
- Duplicate/missing/extra fields, unknown table, malformed tuple/pair grammar, required non-null identities, typed UUID (including zero) and UTC datetime grammar, invalid scalars/enums/bool-as-int, request version1 and evidence markers0/1.
- Actor/generation pairing with large valid `2**53` and `2**63-1` integers; no new public/domain generation range; exact source-local action receipt/time shape.
- All six actual claim state/timestamp/receipt shapes and invalid counterexamples; original memory target version separate from request version.
- Duplicate and conflicting identities for every row; evidence identity includes namespace and event kind. Evidence bytes are preserved, bounded by existing1..8192 storage contract, never falsely authenticated.
- Independent inclusive4096 candidate/support limits, mixed action+memory count, +1 over each and support total across tables. Fixtures are compact synthetic rows, not a duplicate SQL harness.

No final history verification, signing success, lineage, grant authenticity, state precedence, guardian admission, decryption, dedup or projected DTO assertions were added. Format0 normalization acceptance explicitly does not claim legacy verification. Test snapshots can contain unpaired support because relational integrity belongs to the later verifier, not these tests.

## Source checks and resolved grammar

Read binding plan36–64 and complete frozen history683–781, both root event notes, actual `ActionExecutionClaim` dataclass (`services/actions/claims.py:59–109`), action source fields/invariants (`services/actions/proposals.py:213–301`), memory fields (`contracts/memory.py:107–161`, migration0005:97–150), prepared source states/nulls (migration0008:30–89), grant nullability (migration0004:105–123), enrollment auth receipt nonnull (migration0002:223–229), and evidence version/envelope constraints (migration0022:32–59). No private body source was inspected for test content.

The apparent str-versus-UUID/time ambiguity was raised to root. Root explicitly adopted exact typed UUID/datetime transfer and output; Task5 must perform strict SQL canonical round-trip parsing before transfer. Tests reject string UUID/time here, and permit only exact aware zero-offset datetime values. No dual coercion grammar invented.

Remaining interface detail: plan does not fix exception class for malformed normalization. Tests currently accept `(TypeError, ValueError)` to avoid freezing a message or distinction; if root chooses one documented error type this can be narrowed after release. Tests do not require field-order canonicalization or row ordering because those are not specified; they do require exact tuple shape and immutable contents. No unresolved product/evidence semantics were guessed. Direct non-child decision proof remains outside this normalization-only task and open under root note.
