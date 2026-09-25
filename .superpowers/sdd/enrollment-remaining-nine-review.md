# Remaining nine enrollment definitions: independent source review

## Verdict and reviewed boundary

**Spec: accept. Quality: accept, no actionable source defect found.** This is a review of the complete proposed nine replacements, not applied-source verification or runtime acceptance. ROOT alone applies and verifies. The closed child/receipt helper design was not reopened.

Reviewed proposal SHA-256: `9f87d1463e0427062bff2639d5a5b8f272bce205c5ec583ddc6bcb2f548da9ef`.

Reviewed current `tests/integration/identity/test_enrollment_sql.py`: `88471b45b94d38ace58c882754cb206a5e8fef8b28841ce22d226015acd57fbf`, matching the proposal baseline. All nine complete Python blocks and the surrounding constraints/selection guidance were read.

Scope is exactly nine existing definitions / ten cases: requested/capturing remains the sole two-case parameterization. The already-migrated roundtrip, actual factory-reopen test, helpers, imports, plugin and production/fixture definitions are outside this patch. The final test's two enrollment requests share one factory; its name does not make it an actual reopen test.

## Oracle and transaction preservation

Independent text comparison of each original against its replacement found all **18 original explicit assertion lines**, all nine `pytest.raises` clauses, each ordered explicit `await uow.commit()/rollback()` sequence, and every `connection.exec_driver_sql` argument sequence preserved (SQL comparison ignores indentation/whitespace). Manual review additionally checked calls, argument identities, statement placement and timing offsets; this was source text inspection, not Python parsing or execution.

| Definition suffix | Original tested scope outcome and preserved predicate |
| --- | --- |
| `approve_requires_calibrating_state` | Raw repository original, rollback; requested/capturing values and exact ownership error unchanged. Only capturing commits its preceding state UPDATE. |
| `rejects_non_staged_expired_template` | Service scope, rollback; expected ID and creation `now−1 minute` / expiry `now−1 second` unchanged; same scope-mismatch denial. |
| `null_expected_template_id_cannot_begin_capture` | Committed NULL update precedes service scope; exact required-template error, rollback, persisted requested. |
| `null_expected_template_id_cannot_mark_calibrating` | Committed capturing+NULL update precedes service scope; exact required-template error, rollback, persisted capturing. |
| `same_session_substituted_template_uuid_cannot_approve` | Same-session distinct wrong UUID; service denial followed deliberately by commit; persisted calibrating and wrong-template expiry None. |
| `approve_rejects_same_session_wrong_template_uuid` | Same preparation through raw repository calls; exact ownership error followed deliberately by commit; both durable predicates retained. |
| `approval_missing_template_is_atomic` | No template insert; raw repository broad RuntimeError remains broad, followed deliberately by commit; persisted calibrating. |
| `legacy_null_expected_template_id_fails_closed` | Committed calibrating+NULL update, but original returned template ID inserted/passed; same service scope-mismatch denial and rollback. |
| `template_from_prior_session_cannot_approve_reopened_enrollment` | First capture/calibration/template insertion commits before second request; second scope passes the first ID, gets the same scope-mismatch denial and rolls back. |

No tested commit is changed to rollback; no requested denial is replaced by an earlier authorization failure assertion. Request and command construction remain real and outside any caller-opened original. The existing request method therefore owns and commits its installation mutation transaction before each tested transition scope. Raw engine writes become committed canonical originals at the same logical boundary; durable reads remain after the tested scope exits. Additional read-only canonical transactions are custody adapters, not an enclosing transaction that changes the tested atomicity.

## Current APIs, authority and worker boundary

- Actual `EnrollmentService.request(command, auth)`, `begin_capture_in_uow(uow, id)`, `mark_calibrating_in_uow(uow, id)` and `complete_in_uow(uow, id, template_ids, consent, now)` signatures match every proposal call. Service transitions retain the exact `services.enrollment_mutations.mutation_scope`; repository-only tests use `owner_original(case.factory)` instead of pretending to enter that service scope.
- Actual repository `begin_capture(id, now)`, `mark_calibrating(id, now)` and five-argument `approve` signatures match. Current state/expected-ID/linkable-template checks produce the intended tested paths: null expected IDs fail in transition validation; missing/wrong repository templates fail before approval mutation; service expiry/scope checks remain the original checks. No stale-search-style API replacement or missing required argument was found.
- Every block calls genuine `family_support.qualified_family(case, monkeypatch)` exactly once, before defining/running its one subsequent canonical exercise. Qualification's own tracked workers are not nested inside that exercise. Function-local family import preserves the existing cycle-avoidance pattern.
- All subsequent work uses the existing reservation-input view's `case.factory`, `case.services` and exact `case.clock`. The explicit custody/authentication/mutation-scope identity checks match actual available APIs. Deterministic `task1_test_identity_keys()` is the existing accepted key source, not a guessed `case.keys` field.
- The existing qualified seed helper is invoked once per exercise, without modifications. Genuine recovery qualification is separate from the unchanged synthetic direct-service `_owner_passkey_auth` input; these tests do not acquire or claim a fresh consumed enrollment grant. Child and staged-template metadata remain synthetic test inputs.
- SQL write callbacks return None; SQL read callbacks materialize `scalar_one()` results, returning only string/None or a builtin tuple thereof. No SQLAlchemy Row, Result, iterator or deferred value escapes. The exercise returns None. Each canonical SQL original commits/rolls back and releases through the established helper before the next scope.
- No new factory/engine/owner/lease, local factory closer, late registration, qualification-row edit, fallback authority or parallel native lifetime appears. Fixture cleanup remains sole owner. The same-factory two-request test qualifies once, seeds once and issues both real requests with their own original command/binding and synthetic auth input.

## Quality and verification limits

The patch repeats short per-test accepted setup but does not duplicate child SQL/signing logic, change shared helpers, or hide varied commit/rollback behavior behind a new generic executor. Existing assertions are not broadened or relaxed. Keeping the excluded reopen caller's imports/helper intact is correct.

ROOT should apply only these nine complete definitions, preserve all other spans, and verify the specified ten cases using separate bounded supervised partitions. In particular, runtime must show the negative cases actually reach their preserved service/repository predicates; source review is not evidence that they have executed successfully. The actual reopen test remains unresolved and must not be swept into a whole-module native run.

Supporting source pins: `tests/owner_lockout_support.py` `36a20b9eafd9ed23ba1d3be7624cd6ed7e742bf94ee843c08ed39c405cbb9d6f`; `tests/fixtures/owner_lockout_family.py` `45577301289682653239a2ffb2aa8c3c938420ad6f66bc2c39546488309b4a14`; enrollment service `1b61e847fb5224ea465281bdf7842b6f79ed14cae5e9051d8b38d2aa38926104`; identity repositories `e9bc99be0288b532cc5d96931cd2ba6584e60140db9cd1a58c8f8d3195ca3251`.

No Python/import/test/static/native runtime, Git write or source application was performed for this review. Only this Markdown review was written.
