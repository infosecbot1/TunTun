# Independent record, scope and capacity appendix review

2026-09-24. Complete bounded source-only review. No Python/imports, runtime, tests, collection, lint, Git, network, native operations or production edits. Only this review artifact is authored. ROOT retains staging, reconciliation and runtime authority.

## Disposition

**One P2 test-oracle correction required; no P1 found.** The pure expiry variant is masked by an earlier stale candidate commitment. The remaining proposed cases and the narrow Task 5 preflight match the concrete main-plan APIs and existing requirements at source level. This is not broad feature acceptance or native release: the pinned custody `06a06380` is knowingly held and its successor requires separate acceptance.

## Reviewed scope and identities

Read the entire 685-line appendix, SHA-256 `fefae7a1016eefa95e51b4fc23d492cb87e9c95594f51a936a192e55b826e857`, against frozen main plan `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`. Checked its model helpers, strict parser/authenticator/phase links, snapshot/receipt linkage, SQL selectors/member commitments/capacity, final writer and exact fixture insertion targets. Also inspected the real commitment key constructor, accepted proof scope, canonical credential/challenge repositories, schema constraints/trigger and whole-database snapshot helper.

Supporting actual-source hashes:

- `services/identity/runtime.py`: `6f25300bcbc40aa83e9fab84151aa5287c967d2a37437524880a2e83c75cc296`.
- `services/auth/owner_lockout_proof.py`: `47e68933620829a4d0629b26ac0130261c1a94d86fa506f4cdae8d88a5093ff9`.
- `adapters/sqlcipher/owner_auth_repositories.py`: `6f26a6cec1f1d8193e1dbfa081ebe73a37403ce6587f92b02f757a8f1a675a97`.
- `0010_production_webauthn.py`: `79f96d2226ef7abd26b33b27ebf1f3c2ab4b9391eeee86237f9ee5ca2fbd5934`.
- `0015_owner_action_sessions.py`: `ae2b16c3c6bab561f4fce10ce5f44705e8528192f59563092b40797989fc3ee4`.

## P2 — Expiry negative rejects an unchanged commitment before reaching the deadline relation

At appendix lines 272–277, the `expiry` branch changes the canonical reservation's `expires_at` and matching scalar row column, then re-seals the row. It leaves `candidate.reservation_commitment` bound to the old reservation. Main `_require_phase_links` checks that commitment at lines 1858–1860 before checking `candidate.verified_at < candidate.expires_at <= reservation.expires_at` at 1865. Both failures use `owner_lockout_candidate_link_mismatch`.

Consequently this parametrization remains green if the actual candidate/reservation expiry relation is removed: the stale commitment still supplies the expected error. A valid row MAC and the earlier positive baseline do not remove that masking. This is a test-coverage defect, not a production defect or reason to add a new case.

### Exact narrow correction

Keep the same `expiry` parametrization and expected error. After updating `row["reservation_json"]` and `row["expires_at"]`, add:

```python
        candidate = json.loads(row["candidate_json"])
        candidate["reservation_commitment"] = case.auth.commitment(
            "auth.owner-lockout.reservation.v1", row["reservation_json"],
        )
        row["candidate_json"] = canonical_mapping_bytes(candidate)
        assert candidate["reservation_commitment"] == case.auth.commitment(
            "auth.owner-lockout.reservation.v1", row["reservation_json"],
        )
        assert candidate["verified_at"] < row["expires_at"] < candidate["expires_at"]
```

The enclosing row is already re-sealed by the existing common tail. No new imports or selectors are needed. The reservation remains valid, the candidate commitment now matches, and the intended expiry relation is the first failing candidate predicate. If that predicate is removed, the later stale binding parameter commitment has a different error (`owner_lockout_candidate_parameter_mismatch`) and cannot satisfy the expected candidate-link error. There is no need to reauthenticate downstream binding/factors/replacement for a negative whose intended first rejection is earlier.

## Pure-model and row-linkage checks that pass

- `_record_proof_scope` uses the actual three-field `OwnerLockoutProofScope` with a real derived P-256 public point, canonical JWK, nonzero UUID and exact 32-byte commitment. The deterministic test key is public fixture data, not native credential material or a proof-verifier replacement. Its use removes the old helper dependency without copying obsolete proof cases.
- `Task1IdentityKeyMaterial(bytes(range(32)), "record-links-test-key")` matches the real dataclass argument order and the constructor's root/key-id requirements. `PrivateCommitmentService` and `OwnerLockoutRecordAuthenticator` compute real domain-separated commitments; the tests do not supply a fake allow-all authenticator.
- `_case` is phase-valid: matching run/reservation/candidate/binding/factor/replacement links, valid original deadlines, exact candidate handle, one frozen prior credential and six distinct run-owned locators. Sorted receipt membership, credential version 1→2, immutable commitments and per-kind retirement lifecycles agree with the actual pure reader. Every corruption starts from `_positive(case)`.
- The nine row cases distinguish invalid MAC/key from a valid-MAC scalar/JSON projection disagreement. The remaining phase variants hit candidate run linkage, binding resource linkage, phase revision or canonical byte parsing at their stated checks. Snapshot variants provide independently authenticated rows and correctly target scope/generation/run/member/count/commitment, sorted uniqueness or exact column inventory. The count/commitment cases explicitly do not claim that their deliberately altered expected outer run passes its own authenticated loader.
- Receipt variants update the expected receipt commitment and prove the enclosing run parses before testing the actual receipt relation. Their intended first failures are exact run linkage, six-member ownership set, frozen prior-member equality, immutable projection, incremented version, lifecycle or sorted member order. Detached evidence tampering does not disable immutable SQL triggers.
- Collection arithmetic is source-consistent: 1 positive + 9 row + 5 phase + 8 snapshot + 7 receipt = 30 new pure cases. The five existing strict-model selectors expand to ten cases and remain unchanged apart from their data-helper dependency. The separately accepted 53 proof cases/source are not copied, changed or counted as new work.

## Native probes, fixture compatibility and effect ordering

- The three real run-loader tamper cases mutate only the mutable run row, compute genuine replacement MACs for the scalar projection case, and finish through the actual committer. `load_in_uow` parses/authenticates before factor validation; unchanged whole-database state, zero replacement/receipt, epoch 1 and zero factor/insertion callbacks match that ordering.
- The `snapshot_probe` early yield occurs after genuine installation/factory/prior-authority setup but before run IDs, frozen reservation/candidate/factors. It remains inside the existing guarded fixture finalizer. Each probe first demonstrates a real successful snapshot, then stages SQL modifications in the same actual original, compares all SQL bytes before/after denial, explicitly rolls back, requires full release and compares durable state. It does not pretend to exercise the absent Task 4 reservation producer or its factor callback.
- `_seed_total_members` expands the actual SQL-linked selector count, not a caller-provided tuple. Deterministic clone IDs/hashes are distinct; the schema permits the labeled public-key/history clones. Totals 4097, 4091 and 2048 respectively exercise the selector's no-truncation ceiling, six reserved artifact slots and receipt-size capacity while the 2048 snapshot itself stays below its own size limit. No selection is committed.
- Epoch values at canonical maximum and SQL signed-int64 maximum are storable in the proposed SQL epoch column, then rejected by the snapshot API before a record is serialized or incremented. This keeps the SQL range distinct from canonical JSON's smaller bound. The cross-household credential mutation satisfies independent SQL FKs while the actual owner-subject-first selector rejects its household mismatch; it is not hidden by an early FK error.
- Both version-overflow fixture mutations occur before snapshot freeze and factor production. Canonical versions at `MAX_GENERATION` are admitted by the main member parser and current schema, while incrementing is forbidden. The second legacy session's version can be changed without violating `admin_sessions_action_binding_immutable`, which guards household/subject changes; it is the intentionally old-generation session unused by later current-owner contexts. Normalizing these opt-ins to the existing pending-action phase preserves real setup and consumer behavior. The second canonical credential inherits the first's overflow version; this does not invalidate the test's stated family-level overflow oracle.
- Native calls use `_canonical_await`, `owner_original` and `_canonical_sql` with the genuine same factory. No helper manufactures transaction results or moves original close ownership. The passive observers forward actual grant/challenge/retirement operations. Whole-database equality and canonical counts are checked after release, before fixture teardown. These are compatibility checks against the declared custody interfaces, not acceptance of the held custody implementation.

## Task 5 and final boundary

The preflight is a narrow reconciliation of main line 639's existing requirement to validate overflow before updates. It examines `RetirementSelection.before` returned by `require_exact_prior_authority_in_uow`, not caller JSON or a substitute snapshot. Its placement retains the first real factor/challenge validation and the selector's repeated factor validation, authenticated snapshot, exact frozen-versus-current membership, six genuine run-owned links and preserved-state check. It precedes final grant/challenge consume and retirement, while all lower `_retirement_updates` checks remain. Neither selection nor final factor verification is bypassed.

The two version cases are expected to fail the zero-call oracle against the current draft even when all SQL rolls back; weakening them to rollback-only would lose the required ordering. The other nine native cases retain their own exact error/positive/non-effect controls. Total new native collection remains 3 + 3 + 2 + 1 + 2 = 11, with 51 combined model/row/native cases when the ten existing model cases are included.

After the single P2 correction, this appendix is source-coherent for narrow ROOT staging/reconciliation, still conditional on the separately accepted custody successor and complete migration/records/repository/writer dependencies. Missing modules/schema are prerequisite failures, not the intended behavioral RED. This review adds no matrix, runtime result, public producer, qualification writer, installed action or full-goal completion claim.

## Successor recheck — P2 closed

Reviewed successor SHA-256 `149507aa2f013cd09cb7586816b73f3ae7dcf9388d6263332887a375fde5e9a5`. **Accept the corrected bounded source plan; the single P2 above is closed and no additional finding arises from this delta.** This supersedes the earlier P2 hold, not the implementation/runtime prerequisites.

Independently proved the entire delta with a read-only text inverse: restore the prior custody-reference line and remove only successor lines 277–285; the resulting complete byte stream hashes to the exact prior `fefae7a1016eefa95e51b4fc23d492cb87e9c95594f51a936a192e55b826e857`. Therefore no other case, selector, fixture, Task 5 preflight or oracle changed.

The expiry branch now recomputes the candidate's reservation commitment from the modified canonical reservation, writes it into `candidate_json`, verifies the serialized value against the actual commitment service, and requires `candidate.verified_at < reservation.expires_at < candidate.expires_at`. With the earlier candidate predicates satisfied, the existing exact candidate-link error now tests the intended expiry relation. Removing that relation reaches the later, differently named parameter-commitment failure and no longer satisfies this case. The row is still re-sealed by the unchanged common tail; no downstream authority is fabricated.

The sole documentation change pins custody source plan `4854c23dd7a330d90b5ecdb72e4d11c29053003828aa7306dbf2dd49063f0e45` and its separate successor review `0cc934e4917258a9642a066569859062dcf4b0117b79485f088dba6d53c317e1`. Both hashes were independently checked and the complete successor review read. Its scope is correctly described as source-plan acceptance, not staged-code or runtime acceptance. This recheck relies on that separate custody disposition; it does not re-review or overstate the helper's implementation status.

The original 30 new pure cases, 11 new native cases, ten existing model cases and unchanged separate 53-proof dependency remain intact. No Python/import/runtime/Git actions occurred in this recheck. Narrow ROOT staging/reconciliation remains subject to complete coherent dependencies and actual-source/native release; no broader matrix or completion claim is added.
