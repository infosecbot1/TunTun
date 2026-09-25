# Complete bulk snapshot capacity proposal

Markdown-only exact proposal for **3 definitions / 5 original cases**. ROOT approved the minor existing ownership route. No source edits, Python/imports, statics, collection, native execution or Git operations performed. No additional capability boundary was found; unchanged ten-second runtime feasibility remains to be established by ROOT.

## Dependencies and application boundary

Original snapshot pin: `a3529c1a805e9f6c274146a2a2e27f46dc627dc65e4725a0783c4adddc4c43c6`. Historical helper dependency is the corrected `approval-snapshots-historical-proposal.md`, SHA-256 `79dd6ffcbe150fb82043292bae434efa02b28bde07bfa02ad5292b6a628dcb08`, whose application was pending at this proposal's source capture.

**No new imports or module helpers.** Reuse unchanged existing accepted composition/stage/read and historical accepted external/enroll helpers after their separate approved application. Reuse `_stage_memory`, `_clone_signed_action` and all original storage/signature helpers unchanged. Observer and enabled-FK tests are outside this proposal.

Replace only the following three original definitions and their existing decorators. Matrices remain exactly count=[4096,4097] and extra_receipt=[False,True], plus the singleton duplicate-page case. Existing module async mark/plugin remain unchanged.

## Complete exact replacements

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("count", [4096, 4097])
async def test_stage_one_candidate_limit_probes_overflow_without_prefix_success(lockout_case, count):
    """Bulk source-only fixture: legacy rows must never authenticate successfully.

    Copy opaque fixture ciphertext without decrypting/re-signing a private body.
    This tests stage-one capacity, NOT full format-1 history or producer behavior.
    """
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)

        def seed_capacity(connection):
            source = (
                connection.exec_driver_sql(
                    "SELECT * FROM action_proposals WHERE id=?", (str(action.proposal_id),)
                )
                .mappings()
                .one()
            )
            # Migration0015 computes this column from session_id/admin_session_id.
            columns = tuple(name for name in source if name != "conversation_session_id")
            # Identifiers come exclusively from the actual fixed source schema.
            insert = (
                "INSERT INTO action_proposals ("
                + ",".join(columns)
                + ") VALUES ("
                + ",".join("?" for _ in columns)
                + ")"
            )
            clones = []
            for _ in range(count - 1):
                row = dict(source)
                row.update(
                    id=str(uuid4()),
                    idempotency_key=str(uuid4()),
                    turn_id=str(uuid4()),
                    approval_evidence_format=0,
                )
                clones.append(tuple(row[column] for column in columns))
            connection.exec_driver_sql(insert, clones)

        await lockout_support._canonical_sql(
            production.factory, seed_capacity, commit=True
        )
        async with owner_original(production.factory) as uow:
            try:
                if count == 4097:
                    with pytest.raises(ValueError):
                        await uow.run_sync(
                            lambda tx: load_approval_evidence_data(
                                tx, production.household, production.clock.now()
                            )
                        )
                else:
                    first = await uow.run_sync(
                        lambda tx: load_approval_evidence_data(
                            tx, production.household, production.clock.now()
                        )
                    )
                    assert len(_rows(first, "action")) == 4096
                    snapshot = approval_history_snapshot_from_data(first)
                    with pytest.raises(ValueError):
                        approval_history_support_selection(snapshot, keys=_keys())
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("extra_receipt", [False, True])
async def test_cumulative_support_capacity_counts_unique_rows_and_probes_unseen_overflow(
    lockout_case, extra_receipt
):
    """1023*4 + one memory envelope + three action envelopes = 4096.

    Each accepted action contributes request+event+grant+claim. Claims are reached
    BOTH by candidate proposal and signed claim ID; grants are reached BOTH from
    claims and signed events. No duplicate fetch may consume budget, and one later
    receipt must still be detected after the exact unique capacity is reached.
    """
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        original, original_sealed = await _accepted_snapshot_external(production)
        await _stage_memory(production)

        def seed_capacity(connection):
            source = dict(
                connection.exec_driver_sql(
                    "SELECT * FROM action_proposals WHERE id=?", (str(original.key.request_id),)
                )
                .mappings()
                .one()
            )
            requests = [(original, original_sealed)]
            requests.extend(_clone_signed_action(connection, source, original) for _ in range(1022))
            for request, sealed in requests:
                grant = _grant(connection, production)
                claim = _claim(connection, request, grant)
                _decision(connection, request, sealed, grant=grant, claim=claim)
            for _ in range(3):
                _clone_signed_action(connection, source, original)
            # Irrelevant inventory does not spend the authenticated association budget.
            consent = _consent(connection, production)
            for _ in range(3):
                unrelated_grant = _grant(connection, production)
                _enrollment(connection, production, consent, unrelated_grant)

        await lockout_support._canonical_sql(
            production.factory, seed_capacity, commit=True
        )
        first, _, supports, verified = await _accepted_snapshot_read(production)
        envelope_count = sum(name in {"request_evidence", "event_evidence"} for name, _ in first[2])
        assert envelope_count == 2050
        assert len(supports) == 2046
        assert envelope_count + len(supports) == 4096
        assert (
            len(
                {
                    (name, dict(fields)["claim_id" if name == "claim" else "id"])
                    for name, fields in supports
                }
            )
            == 2046
        )
        assert len(verified.requests) == 1027
        assert len(verified.decisions) == 1023
        if extra_receipt:

            def add_receipt(connection):
                receipt = _receipt(connection, original)
                now = utc_storage(original.created_at)
                connection.exec_driver_sql(
                    "UPDATE action_execution_claims SET state='succeeded',receipt_id=?,"
                    "sent_at=?,finished_at=? WHERE proposal_id=?",
                    (str(receipt), now, now, str(original.key.request_id)),
                )
                connection.exec_driver_sql(
                    "UPDATE action_proposals SET status='executed',execution_receipt_id=? WHERE id=?",
                    (str(receipt), str(original.key.request_id)),
                )

            await lockout_support._canonical_sql(
                production.factory, add_receipt, commit=True
            )
            with pytest.raises(ValueError):
                await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_duplicate_enrollment_page_cannot_hide_unseen_support_at_capacity(lockout_case):
    """Selector capacity ONLY: these 128 shared-grant results are not valid history.

    Authenticate real signed stage1 metadata rather than inventing selection/count.
    Exact result IDs reach 128 rows first. The create-grant route then encounters
    a full duplicate page before a deterministic later 129th row. Even with zero
    remaining unique capacity, it must continue and reject that unseen row.
    """
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        original, original_sealed, consent = await _accepted_snapshot_enroll_action(production)
        results = tuple(UUID(int=index) for index in range(1, 129))

        def seed_capacity(connection):
            source = dict(
                connection.exec_driver_sql(
                    "SELECT * FROM action_proposals WHERE id=?", (str(original.key.request_id),)
                )
                .mappings()
                .one()
            )
            requests = [(original, original_sealed)]
            requests.extend(_clone_signed_action(connection, source, original) for _ in range(127))
            grant = _grant(connection, production)
            for (request, sealed), result in zip(requests, results, strict=True):
                _enrollment(connection, production, consent, grant, identifier=result)
                receipt = _receipt(connection, request)
                _decision(connection, request, sealed, grant=grant, receipt=receipt, enrollment=result)
            # 3839 envelopes + 128 receipts + 1 grant + 128 enrollments = 4096.
            # Original source was captured pending, so these remain request-only.
            for _ in range(3583):
                _clone_signed_action(connection, source, original)
            return grant

        grant = await lockout_support._canonical_sql(
            production.factory, seed_capacity, commit=True
        )

        async def select_support():
            async with owner_original(production.factory) as uow:
                try:
                    first = await uow.run_sync(
                        lambda tx: load_approval_evidence_data(
                            tx, production.household, production.clock.now()
                        )
                    )
                    selection = approval_history_support_selection(
                        approval_history_snapshot_from_data(first), keys=_keys()
                    )
                    assert selection[2] == 3839
                    assert len(selection[3]) == 3711
                    assert selection[7:] == (results, (grant,))
                    # Do not call the full verifier: duplicate create-grant sessions
                    # intentionally test reachable SQL cardinality, not valid history.
                    selected = await uow.run_sync(
                        lambda tx: load_approval_support_data(tx, selection)
                    )
                finally:
                    await uow.rollback()
            outcome = uow.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and uow.terminal_release_complete
            return selected

        support = await select_support()
        assert len(support) == 257
        assert {dict(fields)["id"] for name, fields in support if name == "enrollment"} == set(results)

        def add_unseen_enrollment(connection):
            _enrollment(connection, production, consent, grant, identifier=UUID(int=129))

        await lockout_support._canonical_sql(
            production.factory, add_unseen_enrollment, commit=True
        )
        with pytest.raises(ValueError, match="owner_approval_snapshot_support_overflow"):
            await select_support()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)

```

## Exact source preservation

### Stage-one limit — two cases

The copied bulk callback preserves the original SELECT *, RowMapping read, schema-derived columns and only generated-column exclusion, placeholder SQL construction, count−1 clone loop, UUID order id/idempotency/turn, marker0, tuple construction and original single executemany. No source mapping, list or Row escapes; callback returns None after the same entire successful transaction.

Initial actual stage and successful full read remain. The later owned original preserves both original branches: actual loader raises ValueError at4097; at4096 it produces exactly4096 action rows and actual authenticated support selection raises ValueError on marker0. The original finally rollback remains; two added terminal outcome assertions follow actual owned exit. It is not replaced by a generic final full verifier.

### Cumulative support capacity — two cases

The callback copies the full original bulk transaction, including source snapshot, initial request plus1022 signed clones, per-request grant/claim/decision order, three request-only clones, then the deliberately irrelevant consent and three grant/enrollment pairs. All model/dict/list intermediates remain inside the native callback and it returns None. The original real external diagnostic and real memory stages precede it.

All six original assertions remain: envelopes2050, supports2046, combined4096, exact unique support count2046, verified requests1027, decisions1023. No count, population, helper call, metadata fixture or signature operation is reduced/reordered.

For True, the second separate committed callback copies receipt creation and exact claim-update/action-update SQL and bindings, in order; only after successful commit does the unchanged real full-reader ValueError scope begin. False never adds the extra receipt. The observer/FK facilities are not involved.

### Duplicate enrollment page — one case

Deterministic results UUID1..128 remain on the async exercise. The full original successful bulk transaction stays atomic: source snapshot, original+127 cloned requests, one grant, strict zip128 enrollment/receipt/decision sequence,3583 request-only clones. The callback returns only its grant UUID. It does not return requests, sealed values, models, source rows or mappings.

The nested async selector keeps one owned original, actual evidence loader, authenticated selection, all three exact assertions (3839/3711/results+grant) and actual support loader. Original finally rollback is retained. Only successful return moves after owned exit and terminal proof; the returned object is already-detached production support scalar data. **No final full-history verification is added**, because the original is intentionally a selector/cardinality fixture with invalid duplicate create-grant history.

Original supports257 and exact128 enrollment set assertions remain. The unseen enrollment uses exact UUID129 in a second separate committed callback returning None. Only then does the original ValueError with exact `owner_approval_snapshot_support_overflow` match surround the real selector call again. It must not succeed on a duplicate-only prefix.

## Transactions, truth and timeout

The three definitions retain five definition-local committed transaction sites (stage-one1, cumulative2 conditional, duplicate2). Historical consent/source/seed operations remain in their existing separate accepted helper transactions. No transaction is split, merged, retried after uncertain commit or moved outside tracked ownership.

Every case has exactly one `_canonical_await(case.factory, exercise())`, with unchanged ten-second cap, and end observation only after worker settlement. Nested `select_support` is an ordinary coroutine running on that same canonical worker, not another task. All native callbacks return None except the duplicate bulk grant UUID, while existing snapshot callbacks return production scalar tuples.

Original twelve assert statements and four ValueError scopes remain; four added outcome assertions prove the two explicitly owned read paths' rollback/exit/release. All original docstrings, limits, positive controls and SQL/helper order are retained. Signed clone metadata is not claimed as reloadable/decryptable/executable private action content; historical support remains its original schema-valid fixture boundary.

Large callbacks and genuine signing/selection remain bounded by original counts, but source review cannot establish wall-clock completion within10 seconds. Do not change the cap, lower counts, remove assertions, subdivide canonical workers, add fake loaders/signers, or reinterpret timeout as success. A genuine timeout requires existing settlement/release proof and ROOT's decision before further expansion.

## Additional pins and required review

Producer/support/custody pins:
- `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
- `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

Final-eight design read: `54be82e2cd845409b15d8bfd17e175af6aecf952b166608224b514421c3e4dc6`. This artifact implements only its bulk group in proposed Markdown code. Independent exact review, ROOT application/static checks and genuine5-case native evidence remain pending.

