# Complete historical-support snapshot proposal

Markdown-only exact proposal: **6 definitions / 10 original cases**. ROOT approved the existing owned SQL/public staging/read route and explicit storage-only historical boundary. No source edits, Python/imports, statics, collection, native execution or Git operations performed.

Design read in full: `approval-snapshots-historical-design.md` SHA-256 `a4d8e056e26a4eb518f2112f733cdcbac8047834029bd25a5c73af5ccd07941e`.

**ROOT resolution of design step 4:** reuse already applied `_accepted_snapshot_seed_other_household` unchanged. Its `production.initial_time` matches the accepted graph clock in this batch, which does not advance. Do not add another foreign seed or change its timestamps.

## Source pins

- Snapshot: `a3529c1a805e9f6c274146a2a2e27f46dc627dc65e4725a0783c4adddc4c43c6`.
- Producer: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Support: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
- Custody: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

## Exact import addition

Add `_accepted_action_sealed` immediately after `_accepted_action_memory_production` in the existing combined producer import block. Preserve every legacy entry; the complete resulting combined block is:

```python
from tests.integration.storage.test_owner_approval_evidence_producers import (
    _accepted_action_attach,
    _accepted_action_memory_production,
    _accepted_action_sealed,
    _action,
    _attach,
    _context_for,
    _memory,
    _open,
    _sealed,
    _signer,
)
```

All other imports/plugin/module marks remain unchanged. Keep legacy `_sealed` and all shared helpers for remaining consumers.

## Complete accepted-local helper additions

Insert these two helpers before the selected definitions. Do not edit their legacy counterparts or the pure storage helpers. External helper copies the exact real diagnostic draft and enrollment helper copies the exact real identity-enroll draft. The enrollment consent INSERT commits separately before draft creation, as originally.

```python
async def _accepted_snapshot_external(runtime):
    context = _context_for(runtime)
    base = _action(runtime, "sensitive_change")
    draft = DiagnosticActionDraft(
        proposal_id=base.proposal_id,
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=uuid4(),
        parameters_commitment=base.parameters_commitment,
        uncertainty_micros=0,
        expires_at=base.expires_at,
        idempotency_key=base.idempotency_key,
        registered_asset_id="fixture-wave-v1",
    )
    await _accepted_action_attach(runtime, draft, context)
    await runtime.runtime.action_proposals.stage(draft, context)
    sealed = await _accepted_action_sealed(runtime, "action", draft.proposal_id)
    return _open(sealed), sealed


async def _accepted_snapshot_enroll_action(runtime):
    consent = await lockout_support._canonical_sql(
        runtime.factory, lambda connection: _consent(connection, runtime), commit=True
    )
    base = _action(runtime, "identity_enrollment")
    draft = IdentityActionDraft(
        proposal_id=base.proposal_id,
        schema_version="1.0",
        action_name="identity.enroll",
        resource_type="identity",
        resource_id=runtime.actor,
        subject_id=runtime.actor,
        modality="face",
        expected_profile_version=1,
        expected_consent_receipt_id=consent,
        reenrollment_days=90,
        parameters_commitment=base.parameters_commitment,
        uncertainty_micros=0,
        expires_at=base.expires_at,
        idempotency_key=base.idempotency_key,
    )
    context = _context_for(runtime)
    await _accepted_action_attach(runtime, draft, context)
    await runtime.runtime.action_proposals.stage(draft, context)
    sealed = await _accepted_action_sealed(runtime, "action", draft.proposal_id)
    return _open(sealed), sealed, consent
```

## Complete six replacements

Replace only the following six original decorated definitions. Preserve the original matrix value order exactly. The one-value accepted fixture axis changes no case cardinality.

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_original_external_claim_and_later_receipt_are_both_reached(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed = await _accepted_snapshot_external(production)

        def seed_history(connection):
            grant = _grant(connection, production)
            claim = _claim(connection, request, grant)
            _decision(connection, request, sealed, grant=grant, claim=claim)
            return grant, claim

        grant, claim = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        _, selection, supports, verified = await _accepted_snapshot_read(production)
        assert selection[4] == (grant,)
        assert selection[5] == (claim,)
        assert {name for name, _ in supports} == {"grant", "claim"}
        assert verified.decisions[0].decision == "approved"

        def update_history(connection):
            receipt = _receipt(connection, request)
            now = utc_storage(request.created_at)
            connection.exec_driver_sql(
                "UPDATE action_execution_claims SET state='succeeded',receipt_id=?,"
                "sent_at=?,finished_at=? WHERE id=?",
                (str(receipt), now, now, str(claim)),
            )
            connection.exec_driver_sql(
                "UPDATE action_proposals SET status='executed',execution_receipt_id=? WHERE id=?",
                (str(receipt), str(request.key.request_id)),
            )
            return receipt

        receipt = await lockout_support._canonical_sql(
            production.factory, update_history, commit=True
        )
        _, _, supports, verified = await _accepted_snapshot_read(production)
        assert {dict(row)["id"] for name, row in supports if name == "receipt"} == {receipt}
        assert len([1 for name, _ in supports if name == "claim"]) == 1
        assert verified.decisions[0].decision == "approved"

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("corruption", ["grant_household", "grant_subject", "claim_proposal"])
async def test_reached_contradiction_is_selected_before_final_denial(lockout_case, corruption):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed = await _accepted_snapshot_external(production)
        other_request, _ = await _accepted_snapshot_external(production)
        foreign_household, foreign_actor, _ = await _accepted_snapshot_seed_other_household(
            production
        )

        def seed_history(connection):
            grant = _grant(connection, production)
            claim = _claim(connection, request, grant)
            _decision(connection, request, sealed, grant=grant, claim=claim)
            return grant, claim

        grant, claim = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        await _accepted_snapshot_read(production)

        def update_history(connection):
            if corruption == "claim_proposal":
                connection.exec_driver_sql(
                    "UPDATE action_execution_claims SET proposal_id=? WHERE id=?",
                    (str(other_request.key.request_id), str(claim)),
                )
            else:
                column = "household_id" if corruption == "grant_household" else "subject_id"
                value = foreign_household if corruption == "grant_household" else foreign_actor
                connection.exec_driver_sql(
                    f"UPDATE authentication_grants SET {column}=? WHERE id=?",
                    (str(value), str(grant)),
                )

        await lockout_support._canonical_sql(
            production.factory, update_history, commit=True
        )
        _, _, supports, snapshot = await _accepted_snapshot_read(production, verify=False)
        assert any(name == "grant" and dict(row)["id"] == grant for name, row in supports)
        assert any(name == "claim" and dict(row)["claim_id"] == claim for name, row in supports)
        with pytest.raises(ValueError):
            verify_approval_history(snapshot, keys=_keys())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_absent_independently_retained_claim_and_grant_are_not_reconstructed(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed = await _accepted_snapshot_external(production)

        def seed_history(connection):
            grant = _grant(connection, production)
            claim = _claim(connection, request, grant)
            _decision(connection, request, sealed, grant=grant, claim=claim)
            return grant, claim

        grant, claim = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        await _accepted_snapshot_read(production)

        def update_history(connection):
            connection.exec_driver_sql("DELETE FROM action_execution_claims WHERE id=?", (str(claim),))
            connection.exec_driver_sql("DELETE FROM authentication_grants WHERE id=?", (str(grant),))

        await lockout_support._canonical_sql(
            production.factory, update_history, commit=True
        )
        _, selection, supports, verified = await _accepted_snapshot_read(production)
        assert selection[4:6] == ((grant,), (claim,))
        assert supports == ()
        assert verified.decisions[0].decision == "approved"

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_prepared_references_expand_union_instead_of_filtering_bad_association(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed = await _accepted_snapshot_external(production)
        other, _ = await _accepted_snapshot_external(production)

        def seed_history(connection):
            grant = _grant(connection, production)
            claim = _claim(connection, request, grant)
            _decision(connection, request, sealed, grant=grant, claim=claim)
            prepared = _prepared(connection, production, request, grant, claim)
            return grant, claim, prepared

        grant, claim, prepared = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        await _accepted_snapshot_read(production)

        def update_history(connection):
            other_grant = _grant(connection, production)
            other_claim = _claim(connection, other, other_grant)
            connection.exec_driver_sql(
                "UPDATE prepared_mutations SET claim_id=?,grant_id=? WHERE id=?",
                (str(other_claim), str(other_grant), str(prepared)),
            )
            return other_grant, other_claim

        other_grant, other_claim = await lockout_support._canonical_sql(
            production.factory, update_history, commit=True
        )
        _, _, supports, snapshot = await _accepted_snapshot_read(production, verify=False)
        assert {dict(row)["id"] for name, row in supports if name == "grant"} == {grant, other_grant}
        assert {dict(row)["claim_id"] for name, row in supports if name == "claim"} == {
            claim,
            other_claim,
        }
        assert any(name == "prepared" and dict(row)["id"] == prepared for name, row in supports)
        with pytest.raises(ValueError):
            verify_approval_history(snapshot, keys=_keys())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("corruption", ["detached_grant", "duplicate_grant_match", "wrong_subject"])
async def test_enrollment_result_and_all_original_grant_matches_are_retained(
    lockout_case, corruption
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed, consent = await _accepted_snapshot_enroll_action(production)
        foreign_household, foreign_actor, _ = await _accepted_snapshot_seed_other_household(
            production
        )

        def seed_history(connection):
            grant = _grant(connection, production)
            result = _enrollment(connection, production, consent, grant)
            receipt = _receipt(connection, request)
            _decision(connection, request, sealed, grant=grant, receipt=receipt, enrollment=result)
            return grant, result

        grant, result = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        _, selection, supports, _ = await _accepted_snapshot_read(production)
        assert selection[7:] == ((result,), (grant,))
        assert {dict(row)["id"] for name, row in supports if name == "enrollment"} == {result}

        def update_history(connection):
            extra = None
            if corruption == "detached_grant":
                different_grant = _grant(connection, production)
                connection.exec_driver_sql(
                    "UPDATE enrollment_sessions SET auth_receipt_id=? WHERE id=?",
                    (str(different_grant), str(result)),
                )
            elif corruption == "duplicate_grant_match":
                extra = _enrollment(connection, production, consent, grant)
            else:
                connection.exec_driver_sql(
                    "UPDATE enrollment_sessions SET subject_id=? WHERE id=?",
                    (str(foreign_actor), str(result)),
                )
            return extra

        extra = await lockout_support._canonical_sql(
            production.factory, update_history, commit=True
        )
        _, _, supports, snapshot = await _accepted_snapshot_read(production, verify=False)
        rows = [dict(row) for name, row in supports if name == "enrollment"]
        assert result in {row["id"] for row in rows}
        if extra is not None:
            assert extra in {row["id"] for row in rows}
        if corruption == "wrong_subject":
            assert rows[0]["household_id"] == foreign_household
        with pytest.raises(ValueError):
            verify_approval_history(snapshot, keys=_keys())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_cancel_targets_exact_enrollment_not_same_subject_inventory(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production, "identity_enrollment")
        sealed = await _accepted_action_sealed(production, "action", action.proposal_id)
        request = _open(sealed)

        def seed_history(connection):
            consent = _consent(connection, production)
            original_grant = _grant(connection, production)
            cancellation_grant = _grant(connection, production)
            target = _enrollment(
                connection, production, consent, original_grant, identifier=request.resource_id
            )
            unrelated = _enrollment(connection, production, consent, original_grant)
            receipt = _receipt(connection, request)
            _decision(connection, request, sealed, grant=cancellation_grant, receipt=receipt)
            return original_grant, target, unrelated

        original_grant, target, unrelated = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        _, selection, supports, verified = await _accepted_snapshot_read(production)
        assert selection[7:] == ((target,), ())
        rows = [dict(row) for name, row in supports if name == "enrollment"]
        assert {row["id"] for row in rows} == {target}
        assert unrelated not in {row["id"] for row in rows}
        assert rows[0]["auth_receipt_id"] == original_grant
        assert verified.decisions[0].decision == "approved"

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)

```

## Exact preservation inventory

Bounded JavaScript source-text inventory of the proposed six bodies found **25 assert statements, 3 final-verifier ValueError scopes, 11 accepted snapshot read calls and 11 explicit committed test callbacks**. This is textual inventory only, not a Python/static/runtime claim. The accepted enrollment helper separately commits its original consent transaction. Existing primary seed, foreign seed, local source receipt and sealed evidence-read transactions remain delegated unchanged to already accepted helpers.

| Definition | Cases | Original committed test regions → callbacks | Callback return values |
|---|---:|---|---|
| Original external claim/later receipt | 1 | grant/claim/decision; receipt/claim update/action update | (grant, claim); receipt |
| Reached contradiction | 3 | grant/claim/decision; exact original corruption branch | (grant, claim); None |
| Absent claim/grant | 1 | grant/claim/decision; claim DELETE then grant DELETE | (grant, claim); None |
| Prepared-reference union | 1 | grant/claim/decision/prepared; other grant/claim/prepared update | (grant, claim, prepared); (other_grant, other_claim) |
| Enrollment support contradictions | 3 | grant/enrollment/receipt/decision; exact original corruption branch | (grant, result); extra UUID or None |
| Exact cancellation target | 1 | consent/original grant/cancellation grant/target/unrelated/receipt/decision | (original_grant, target, unrelated) |

Returns are detached UUIDs, UUID tuples or None; no Row, Result, original, connection, runtime or model is returned from native callbacks. Helper-local receipt/consent/grant variables still feed the same signed decision and SQL bindings; values needed by original subsequent assertions are returned explicitly.

### Historical semantics remain exact

- Both original matrices remain unchanged: grant_household/grant_subject/claim_proposal; detached_grant/duplicate_grant_match/wrong_subject.
- All 25 original assertions remain textually unchanged aside from indentation. Each of the three original `pytest.raises(ValueError)` scopes still surrounds only `verify_approval_history(snapshot, keys=_keys())`, after the real `verify=False` read and all support-presence assertions. All writes commit outside those denial scopes.
- All 11 original snapshot reads retain original order and verification mode. Positive reads remain before mutations. No selected support or contradictory row is filtered out to manufacture success.
- Test callback bodies copy original helper-call/SQL order and literal parameters. External execution-state update still sets receipt/sent/finished before action receipt. Absence still deletes claim before grant. Prepared update still writes claim_id then grant_id. Enrollment detached grant is inserted before rewiring, extra enrollment is real, and wrong-subject points to the genuine foreign actor.
- Foreign seed is called in both full original matrix families, even cases not consuming its IDs, via the already applied unchanged helper. No duplicate seed implementation or timestamp policy is introduced.
- Real external diagnostic action remains reachy.gesture_test / reachy / fixture-wave-v1 with original fresh resource UUID and inherited proposal/commitment/expiry/idempotency fields.
- Real enrollment request remains identity.enroll, face, profile version1, exact stored consent UUID and reenrollment90. Cancellation case remains the original identity.enrollment.cancel request produced by the unchanged kind helper, with exact target resource UUID. Neither request invokes an enrollment/cancellation executor.
- The consent helper's UUID is returned from its committed native callback; only then is the original identity draft constructed. Real local provenance issuance/attachment, public stage, persisted sealed read and authenticated `_open` remain in order.

### Authority and storage boundary

`_grant`, `_claim`, `_receipt`, `_consent`, `_prepared`, `_enrollment`, `_decision`, `_insert`, `_keys`, `_open` and all shared/accepted helpers remain unchanged. Their original synthetic binding/receipt/claim/consent/prepared bytes and metadata remain exactly as sourced.

Authentic historical evidence is the real public-staged signed request and the real `_signer().seal_decision` payload bound to its request commitment. Grant/challenge/claim/receipt/consent/prepared/enrollment rows remain deliberate schema-valid historical support, not claims of real consumed authentication, provider dispatch, production receipt MAC verification, authenticated consent or executed enrollment/cancellation.

Each case has one tracked canonical exercise and one real full-True identity/action-memory composition. All 11 test transactions and the consent helper transaction remain separate committed owned originals on that worker. No nested canonical worker, second graph/factory, engine proxy, FK relaxation, orphan window, observer, expected failed write, production authority/policy change, registry phase, finalizer change or manual cleanup occurs. Worker settlement precedes end observation.

## Application boundary

Only the import addition, two accepted-local helper additions and six original replacements are proposed. All neighboring accepted/deferred definitions and legacy helpers remain untouched. Independent spec/quality review, ROOT application/static verification and genuine 10-case execution remain pending; this proposal alone proves no runtime outcome.
