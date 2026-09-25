# Exact proposal: small approval-views tamper cases

Status: source-only proposal, not applied or executed. Base source: `tests/integration/storage/test_owner_approval_views.py` SHA-256 `e5469a59bdfd9e36bda24f158a7c42b41b716bc080183faef95daa6e57253b7c`.

Scope is exactly two definitions / three cases. Replace only the complete decorated definitions below. No imports, helpers, fixture controls or production changes. ROOT may apply nonoverlapping group B work concurrently: re-pin the current module, confirm these two originals and accepted helpers remain unchanged, and preserve all intervening accepted work.

## Preserved behavior and custody

Each definition adds the existing singleton `guest_identity_services_only_inputs` fixture, calls the unchanged accepted owner-memory harness inside one existing canonical exercise, and requires final custody observation. The original two-value `damage` matrix and order are retained; the first test stays a singleton.

The first test stages exactly two genuine budget proposals through existing `_accepted_stage_action`, whose unchanged `_stage_action_in_uow` issues the local source receipt, attaches provenance and stages in the same owned original before committing. Its producer creates the same device/session once through the already-accepted owned sync path. No copied or fabricated success evidence replaces staging. The intentionally corrupted MAC remains only the negative-test mutation.

Each original `engine.begin()` tamper interval becomes a single existing `owner_sync_connection(h.custody, commit=True)` interval. All six direct SQL call expressions, arguments and ordering are unchanged:

- Corruption: select the exact five envelope columns ordered by descending request ID, materialize the one row as a tuple, delete by its ID with `deleted == 1`, then insert the same four preceding fields with MAC `"A" * 43 + "="`. Selection/deletion/insertion remain one committed transaction.
- Detached binding: preserve the original unqualified `UPDATE prepared_mutations SET idempotency_key=?` and fresh UUID; do not add a predicate or change `changed >= 1` to a different oracle.
- Grant time: preserve the same grant's consumed timestamp read and update, exact UTC parsing/storage and one-microsecond increment. Read and mutation remain in the same committed transaction, with `changed >= 1`.

The second test calls unchanged `_decide_child(h)` before tampering: real public preparation, signed WebAuthn assertion verification, real owner mutation execution and authenticated decision evidence remain. Its returned grant selects the genuine consumed record. Nothing replaces that decision with direct SQL.

Both reader calls remain `ApprovalFilter(limit=1)` inside the original narrow `pytest.raises(ValueError)` blocks, after setup and tamper commit. Harness, staging, tamper and canonical settlement are outside the expected-error scope. Native rows/cursors/connections stay inside owned intervals; the envelope tuple, consumed scalar and rowcounts are detached primitive data.

No new factory, authority, enrollment transition, registration, task controller, timeout, cleanup primitive, local factory close or engine/path disposal is introduced. The accepted harness composes its real graph before the first original; these sequential bodies only use it. Fixture custody remains the sole closer.

Despite the first test's existing name, its body is the small envelope-corruption case; this proposal does not add or claim a 4097-candidate check. Both bulk tests (`test_candidate_overflow_at_4097_fails_before_support_loading`, `test_cumulative_support_overflow_at_4097_uses_actual_signed_producers`) and all concurrency group C definitions remain explicitly excluded and untouched. No expansion beyond the specified wrappers is needed from source inspection.

## Exact replacement 1

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_corruption_beyond_first_page_and_candidate_overflow_fail_whole_read(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        for _ in range(2):
            await _accepted_stage_action(h, "budget")
        with owner_sync_connection(h.custody, commit=True) as tx:
            row = tuple(
                tx.exec_driver_sql(
                    "SELECT request_id,request_version,payload,key_id,mac "
                    "FROM action_approval_request_evidence "
                    "ORDER BY request_id DESC LIMIT 1"
                ).one()
            )
            deleted = tx.exec_driver_sql(
                "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                (row[0],),
            ).rowcount
            assert deleted == 1
            tx.exec_driver_sql(
                "INSERT INTO action_approval_request_evidence "
                "(request_id,request_version,payload,key_id,mac) VALUES(?,?,?,?,?)",
                (*row[:-1], "A" * 43 + "="),
            )
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact replacement 2

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("damage", ("detached_prepared_binding", "changed_grant_time"))
async def test_stage_two_dangling_or_tampered_support_fails_whole_read(
    lockout_case: Any,
    damage: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        grant, _receipt = await _decide_child(h)
        with owner_sync_connection(h.custody, commit=True) as tx:
            if damage == "detached_prepared_binding":
                changed = tx.exec_driver_sql(
                    "UPDATE prepared_mutations SET idempotency_key=?",
                    (str(uuid4()),),
                ).rowcount
            else:
                consumed = tx.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant.step_up_grant_id),),
                ).scalar_one()
                changed = tx.exec_driver_sql(
                    "UPDATE authentication_grants SET consumed_at=? WHERE id=?",
                    (
                        utc_storage(parse_utc_storage(consumed) + timedelta(microseconds=1)),
                        str(grant.step_up_grant_id),
                    ),
                ).rowcount
            assert changed >= 1
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## ROOT verification gates (not performed here)

Independently review and apply only these two definitions / three cases. Compare original assertions, expected-error scope, both `damage` values/order, six direct SQL call expressions, real two-budget staging loop and real `_decide_child` call. Require two canonical wrappers, two owned sync tamper intervals in source, no new direct original/helper/import and unchanged all other definitions/helpers. Preserve formatting-only adjustments separately.

ROOT's bounded native selection should exercise all three cases plus appropriate accepted-view/composition controls. Record exact IDs/count, source hash, terminal output and limitations. Preserve the canonical ten-second budget. Setup, custody or timeout errors must not count as the expected reader `ValueError`; stop and diagnose unexpected failures. No collection/static/native success is claimed by this proposal.

Only shell/JavaScript source reads/transcription and this Markdown write were performed. No source/application edit, Python/import/static/native/test/Git execution, installed access or network access.

