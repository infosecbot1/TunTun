# Actual connected test assembly review

2026-09-24. **Accepted as bounded source assembly after the endpoint custody correction; no remaining concrete P1/P2 assembly finding.** This is not collection, native execution, production correctness, or connected recovery acceptance. ROOT owns those separate gates. Only this Markdown was written; no Python, imports, tests, static tools, native operations, Git, network, or other file edits were performed by this reviewer.

## Reviewed source identities

Compared the staged files with the frozen main `a7e728f0`, accepted canonical `74133a85`, remaining-consumer `19dd9ea5`, preservation `1e4b293f`, record-boundary `149507aa`, custody `4854c23d`, and the assembly map `514b8bb9`. Used ROOT's exact preformat packet `.superpowers/sdd/owner-lockout-connected-preformat-source.md`, independently hashed `cc2b436b0d15e660ff2018ca33962c83e18c279c1b4ade8fc70ea71e5b183bf7`, plus the actual formatted sources and explicit endpoint correction.

| Actual file | SHA256 at final source check |
| --- | --- |
| `tests/owner_lockout_support.py` | `833400d9196b71faa7ebc95e2e190d3849d0e5cc437ba731563a4609fea960b2` |
| `tests/integration/storage/test_owner_lockout_transaction.py` | `2d2c1de87a73e8d0ec6c335f5b97510b174aa68db27e31d57db76c4e1156f73d` |
| `tests/integration/storage/test_owner_lockout_record_boundaries.py` | `954586e3684f8fac7fc8eaf12afb912725aa6986d641344836585563f3fce0a2` |
| Unchanged shared `tests/fixtures/owner_lockout_custody.py` | `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956` |

## Block and assertion preservation

Read-only direct comparisons of the preformat packet establish the following, independently of any ROOT test result:

- Main transaction/prepared bodies match their complete frozen blocks after the authorized substitution of explicit factory contexts with `owner_original`; remaining differences are separating blank lines. Both earlier reconciliation functions are included: successful real commit/lost response/expiry, and factory-versus-bind readback setup failure. The latter has the exact accepted same-task close amendment, retaining primary identity, diagnostic note, committed first-original outcome, exact allocation counts, and genuine release with `None` outcome for the never-entered second original.
- Canonical helpers/tests, both remaining-consumer test bodies, preservation helpers/tests, and the lost-response body compare exactly with their corresponding accepted block interiors, subject only to the prescribed canonical helper amendment and original-wrapper substitution. Canonical helper differences are exactly the next-proof fields, construction from actual returned nonce, and matching constructor arguments. No assertion was removed to accommodate composition.
- The record-boundary preformat module differs from its accepted full block only by an import blank line. Current formatted source retains all eleven cases, exact reason strings, SQL-state comparisons before and after rollback, zero run/factor effects, and zero final-consumption/challenge/retirement callback assertions on version overflow.
- Reviewed current formatted code preserves complete cases and oracles: real old crypto/step-up positives, exact single admission increment for the two public WebAuthn negatives, no nonce/replay exception for old DPoP, genuine rolled-back child-memory lower-writer positives, eleven nonempty retirement families, forwarded real writes before fault injection, whole-DB rollback and same-run retry. Scope/identity/PIN/code preservation and empty new-login/qualification evidence assertions remain intact.

Imports and helper composition include `_old_child_write`, `_preservation_rows_in_tx`, `_canonical_await`, `_canonical_sql`, `owner_original`, the independent canonical consumers, `MAX_GENERATION`, actual repository fault hooks, and the real crypto helpers. There is one definition each of the shared canonical wrappers and fixture. Both new integration modules retain their fixture plugin and async markers. This is source name/block inspection, not a claim that imports or collection were executed here. ROOT's newly staged production graph is outside this test-assembly approval.

## Custody finding and closure

The first staged support checkpoint still used `async with self.factory()` inside `_SyntheticActionEndpoint.execute`, unlike its other explicit helper-owned originals. This omitted the accepted same-task, primary-preserving wrapper at that independent observer. The narrow finding was sent immediately to ROOT. ROOT replaced only that context expression with `async with owner_original(self.factory) as original:`; it is present at current support line 493. The genuine claim/receipt observations and post-exit release assertion remain unchanged. Finding closed; no new test or production requirement was added.

The final support contains no old direct factory/engine cleanup or unlink implementation, no native/original terminal-flag assignments, and no remaining bare `async with ...factory()` helper contexts. `_FIXTURE_CUSTODY` aliases the actual shared roots; `_settle_worker` proves worker-owned originals released before removal; `_close_fixture` records retained-worker error and delegates to shared custody. `new_owner_custody(path)` precedes prepare/dispatch, retains installation/dispatch, captures actual engine/factory, and uses the guarded synchronous seed helper. Factory identity is asserted rather than assigned. Shared helper `830098bf` is unchanged, including its corrected SQLAlchemy receiver and strict native/guard/registry release rules.

`_canonical_sql` returns only after explicit outcome/full-exit/release checks; `LockoutCase.snapshot` and `canonical_counts` use that exact wrapper. All new optional setup uses tracked bounded work. The readback bind-negative closes allocated originals on their actual allocating finish task before release assertions and observation. No observer/finalizer repairs database state or manufactures a transaction outcome. The existing cooperative-close/process-bound limitation and pytest setup-primary versus test-call-primary distinction remain; this review does not turn them into hard native-deadline or production guarantees.

## Insertion order and finite scope

Current fixture placement matches the accepted composition: one early eight-value phase assertion, three raw record probes normalized to the default phase, canonical old-key replacement before insertion, old-generation session overflow before commit, preservation routed only through real prepared-open setup, and canonical/child/preservation setup completed before clock advancement, retirement snapshot, reservation and factors. Snapshot probe yields before any run/challenge/candidate/factor production and inside shared-custody finalization. Defaulted fields/yield keywords preserve original positional fields through counters. Actual RecoveryService consumption, signed factor/audit projection, same-factory facade registration, canonical insertion and forwarding counters are unchanged.

Source inventory is **33 transaction selectors / 53 authored cases** (main 34 + canonical 4 + remaining 2 + preservation 13), plus **5 record-boundary selectors / 11 authored cases**: **38 selectors / 64 authored cases** total. Counts derive from the actual functions/parameter lists, not pytest collection. No prior pure-record/local/no-claim/migration/retention result or separately staged terminal four/closed-scope fifteen is added to this subtotal. No Task 4 producer, replacement normal-login qualification, installed readiness or full-goal completion is claimed.

## Narrow genuine profile-label seed correction

Source-only successor review: accepted current support `cb9e2c49b29f6c6b6f25d38485c69f07fa28d1b60371b0db3fb0b1b420e5340d`. `_seed_lockout_owner(custody, now, keys)` now uses actual `ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id).seal_display_label(HOUSEHOLD_ID, OWNER_ID, 1, "Synthetic recovery owner")`, inserts that ciphertext in the same parameter position, and receives the already-created fixture key bundle from its sole call site. The imported real adapter was already present. No synthetic cipher, padded plaintext, profile validation bypass, alternate key, or authority producer is introduced.

The real `Profile` field at `domain/profile.py:196` requires at least 28 bytes; `_profile_from_row` constructs that model. `ProfileCrypto.seal_display_label` binds the exact household, subject, version 1 and display-label purpose to its authenticated encryption envelope. This matches the unchanged seeded identity/version and the key bundle used by the real container. Household bytes, consent list, all identity/owner generations, SQL statement/transaction, same shared synchronous custody, and subsequent setup ordering are unchanged.

A read-only narrow inverse (remove the three-line real encryption expression; restore the helper signature, one SQL argument literal and sole call argument) reproduces the previously reviewed **whole-file** hash `833400d9196b71faa7ebc95e2e190d3849d0e5cc437ba731563a4609fea960b2`. Both test-module hashes and shared helper `830098bf` remain unchanged. Therefore no other support logic or test assertion changed in this correction.

Read ROOT's saved initial terminal record `owner-lockout-connected-positive-initial-final.json`, SHA256 `b740da1058ea4daa62a966c19b6ef87cd5e47c30092d4f0c04069faf26a80305`: its setup error is the genuine Profile minimum-length failure on the original 21-byte literal, reached during real old-action staging, not retirement behavioral RED. This correction is accepted solely as fixture source repair; no successful retry or native/connected acceptance is inferred here.
