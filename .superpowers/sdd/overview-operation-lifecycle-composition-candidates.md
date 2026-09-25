# Overview operation lifecycle: two composition candidates

Status: SOURCE-ONLY CANDIDATES. ROOT has approved the conceptual test-only composition choices and the monotonic expired-grant correction described below; complete corrected code still requires independent review and ROOT execution. Not applied. No Python imports, execution, static checks, native tests, source edits, or runtime success claims. These two complete replacements address the remaining six cases; combined with the separate first-six proposal they retain the complete eight-definition / thirteen-case obligation. Do not run the legacy fixture as a comparison.

## Source pins and change boundary

Target `tests/integration/storage/test_owner_overview_snapshots.py` read at `9959977bb5d341b9a65127fee5d4568e01ebb77fb5ed4831bc7e6f423feb5354`, after ROOT's disjoint operation-corruption changes. Both target definitions remain original. Apply only the explicit import delta, one new test-local scope class, and the two complete decorated definitions below. All other helpers/definitions, including unchanged `_prepared_pair`, `_approval_closures`, `_AdvancingProposals`, `_ChronologyMapper`, and all original legacy support modules, remain untouched. Do not overwrite concurrent migrations.

Dependencies read:

- `tests/integration/actions/test_action_repository.py`: `9748322de0ddfdf49574c33f11e962fc98482adea39ceb85e23ac4d695dacb52`.
- `apps/core/src/tuntun_core/services/transactions/mutation_scope.py`: `48384cb2ceda21f626edd479bb97353b1a66eef024c5eecd37f82acc04a3b838`.
- `apps/core/src/tuntun_core/api/mutations.py`: `74f24e1bc519c2d1cb3e09eca6cf8c4d0a6b68d8341f5f996380bd7834de420d`.
- `apps/core/src/tuntun_core/services/auth/local.py`: `348083f217918871454fc8731c9da6921ba021e820e9a6eb26ca413558235868`.
- `tests/owner_lockout_support.py`: `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8`.
- `tests/integration/storage/test_owner_consent_views.py`: `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`.

## Exact composition decisions and corrected timing

1. External-pending uses the existing `rt.base.services.authentication`, same real factory/clock/key bundle, and actual `_proposal_authority_service`. Actual proposal/receipt/claim descriptors are bound to each explicit owned original instead of registering them on a second factory. The original legacy receipt/claim authenticators come specifically from `repository_support`: both use bytes `(index + 17) % 251` and key ID `action-receipt-test-v1`. Do not use the already imported similarly named external-execution claim helper, which uses different bytes and key ID.
2. A genuine confirmation challenge, verification, and consumption replace only the legacy composition helper. The helper's two explicit failure guards are retained. After genuine consumption, assert its timestamp precedes the actual returned grant expiry and that the grant expires before the preparation; advance the existing clock monotonically to one second after that actual grant expiry, and assert the claim-time clock remains before preparation expiry. Thus claim, mark-sent, and disposal exercise a genuinely expired but previously consumed grant. No persisted grant/claim/receipt is fabricated, no synthetic AuthContext is presented as genuine authentication, and no WebAuthn/family qualification is claimed. This remains real local CONFIRMED assurance; the fixture's owner reader session is explicitly synthetic persisted test authority.
3. The chronology coordinator receives a narrow test-local scope-port adapter. It delegates its entire opening/activation/exit to the real `AtomicMutationScope(rt.factory)`, attaches the actual proposal descriptor to that exact returned original, and yields it. Its active-UOW lookup delegates unchanged. No factory monkeypatch, late registry mutation, alternate factory, owner, engine, or production API is introduced.

### Actual protocol/API evidence

`api/mutations.py::_UowFactoryPort` requires `open() -> AbstractAsyncContextManager[_OwnerMutationUow]`; the real coordinator calls that port in `_prepare_locked` and commits its actual original. It does not require exact AtomicMutationScope class identity. The adapter's `Any` annotations are confined to test wiring, not production authority changes.

`AtomicMutationScope.open` first rejects active/copied scopes, calls its exact factory, activates real `MutationScopeAuthority` keyed by that same factory/current task, yields the original, clears its token in finally, and exits the original's actual context. The adapter performs descriptor binding only after that activation. Exceptions/cancellation propagate through the delegate; it supplies no fake close, rollback, result, or suppression. The coordinator's internally opened original is recorded by existing accepted factory observation in the sole tracked exercise, rather than being replaced by a test-owned context. The original accepted finalizer and settlement checks remain responsible for actual native release.

`action_repository_facades`, `action_receipt_repository_facades`, and `action_claim_repository_facades` return real descriptors whose `bind(uow)` constructs actual repositories on the supplied original. Claim descriptors validate the authenticator type and both real claim/receipt authority methods. The authority uses real proposal decryption/current-profile-generation/binding checks and the real authentication service's persisted consumed-grant verification. Confirmation's start/verify internally open and commit observed same-factory originals; consumption uses an explicit `owner_original`. No action facade is needed on start/verify's internal originals.

`_canonical_sql` is SQL-only within the outer worker (not another canonical worker). Its callbacks below return only tuples/scalars or None; SQLAlchemy rows/cursors never escape. The original read-only raw-connection contexts become explicit rollback originals; the original two tamper UPDATEs remain one committed transaction. Actual coordinator prepare/source receipt and all original explicit commit/rollback boundaries remain separate.

## Before/after timing: intentional, finite difference

Let T = 2026-09-05 12:00:00 UTC, the original metadata clock and accepted metadata clock initial value. The old `_claim_factory` separately created its own clock at U = 2026-09-04 20:00:00 UTC (sixteen hours earlier).

| Observation | Original | Candidate |
|---|---|---|
| Confirmation challenge creation / grant issuance / consumption | U | T |
| Response occurred_at | U, hardcoded by legacy helper | T, sampled from exact accepted clock |
| Challenge / grant expiry | U + 120 seconds | T + 120 seconds |
| First proposal/preparation creation | T | T |
| Claim creation after timely consumption | T (grant already expired) | T + 121 seconds (grant already expired) |
| Prepared expiry / selector observed time | T + 5 minutes / T + 5 minutes + 1 second | unchanged |
| Settled mark-sent / subject disposal | T + 500 ms / T + 1 second | T + 121.5 seconds / T + 122 seconds |
| Executed mark-sent / receipt / mark-succeeded | T + 1 second / T + 2 seconds / T + 3 seconds | T + 122 seconds / T + 123 seconds / T + 124 seconds |
| Second preparation creation / lifetime / expiry | T / 300 seconds / T + 300 seconds | T + 121 seconds / 179 seconds / T + 300 seconds |
| Second executed-branch receipt | T + 3 seconds | T + 124 seconds |

The initial df0e2271 candidate incorrectly removed the expired-at-claim/mark-sent precondition; independent review caught that loss before source application. This successor restores the predicate with real same-clock issuance and consumption at T, followed by the approved monotonic advance to grant.expires_at + one second (T+121). The real claim authority permits previously timely consumption rather than requiring an unexpired grant at claim time. The returned AuthGrant really exposes expires_at (packages/contracts/src/tuntun_contracts/policy.py:99–106); LocalAuthenticationService.verify returns the grant created with expires_at=now+120 seconds (services/auth/local.py:927–936). No guessed timestamp or stored-grant mutation is used.

The subsequent now-relative offsets remain the original expressions, now evaluated at T+121. In the executed branch only, the second preparation explicitly uses expires_delta=prepared.expires_at-rt.clock.now(), and its returned expiry is asserted equal to the first preparation's expiry. This retains the original common deadline and exact expire_stale count of one at observed=T+301. The old sixteen-hour absolute gap is not retained; its expired-but-timely-consumed grant predicate is retained and now explicitly asserted. ROOT approved this bounded monotonic test-only route; no clock replacement, rewind, new clock, forged grant, or production check change is proposed. The chronology block below is unchanged.

Chronology has no timing translation: source issue and coordinator initial sample at T; real `_AdvancingProposals.stage_in_uow` advances the exact shared clock once by one second; proposal creation T+1s; prepared creation T; prepared expiry T+5min; proposal expiry T+10min. Read at T+1s remains pending 1; exact clock advance to T+5min yields pending 0. Both strict original inequalities and all four readback values are retained.

## Import delta

These are the complete import changes. Both removed legacy helper imports are used only by the replaced external-pending definition in the pinned source. Retain the separate existing `_claim_authenticator` import from external-execution because unrelated tests still use it.

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_owner_overview_snapshots.py
@@
 import base64
+from collections.abc import AsyncIterator
+from contextlib import asynccontextmanager
 from dataclasses import replace
@@
 from tuntun_core.adapters.sqlcipher import owner_overview_snapshots as snapshots
+from tuntun_core.adapters.sqlcipher.action_claim_repositories import (
+    action_claim_repository_facades,
+)
 from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
-from tuntun_core.adapters.sqlcipher.action_repositories import action_repository_facades
+from tuntun_core.adapters.sqlcipher.action_repositories import (
+    action_receipt_repository_facades,
+    action_repository_facades,
+)
@@
 from tests.fixtures.owner_lockout_custody import owner_original, owner_sync_connection
+from tests.integration.actions import test_action_repository as repository_support
 from tests.integration.actions import test_external_execution as external_support
 from tests.integration.actions.test_action_repository import (
-    _claim_factory,
-    _confirmed_consumed_grant,
     _persisted,
*** End Patch
```

## Complete new test-local class

Insert before `_ChronologyMapper`; existing helpers are not modified.

```python
class _AcceptedProposalMutationScope:
    """Bind a real proposal facade inside the real atomic scope's own original."""

    def __init__(self, factory: Any) -> None:
        self._delegate = AtomicMutationScope(factory)
        self._proposal_descriptor = action_repository_facades()["action_proposals"]

    @asynccontextmanager
    async def open(self) -> AsyncIterator[Any]:
        async with self._delegate.open() as uow:
            uow.action_proposals = self._proposal_descriptor.bind(uow)
            yield uow

    def require_active_uow(self) -> Any:
        return self._delegate.require_active_uow()
```

## Complete external-pending replacement (five original parameters)

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    "terminal_graph",
    [
        "executed",
        "cancelled_pending",
        "cancelled_expired",
        "settled_pending",
        "settled_expired",
    ],
)
async def test_external_pending_is_retained_after_preparation_expiry(
    persona_metadata_runtime, terminal_graph: str
) -> None:
    rt = persona_metadata_runtime
    authentication = rt.base.services.authentication
    authority = _proposal_authority_service(rt.factory, rt.clock, authentication)
    facades = dict(action_repository_facades())
    facades.update(
        action_receipt_repository_facades(repository_support._receipt_authenticator())
    )
    facades.update(
        action_claim_repository_facades(repository_support._claim_authenticator(), authority)
    )

    def bind_repositories(uow: Any) -> None:
        for name, descriptor in facades.items():
            setattr(uow, name, descriptor.bind(uow))

    async def exercise() -> None:
        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            proposal, prepared = await _prepared_pair(rt, uow, 1)
            await uow.commit()
        if proposal.subject_id is None:
            raise AssertionError("claim tests require a subject-bound proposal")
        binding = proposal.binding_projection()
        challenge = await authentication.start(
            AuthenticationRequest(
                subject_id=proposal.subject_id,
                binding=binding,
                requested_assurance=AssuranceLevel.CONFIRMED,
            )
        )
        grant = await authentication.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response="CONFIRM",
                occurred_at=rt.clock.now(),
            )
        )
        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            context = await authentication.consume_in_uow(
                uow,
                grant.grant_id,
                proposal.binding_projection(),
            )
            await uow.commit()
        if context.grant_id is None:
            raise AssertionError("confirmed grant must be grant-backed")
        grant_id = context.grant_id
        assert context.consumed_at < grant.expires_at < prepared.expires_at
        rt.clock.advance(grant.expires_at - rt.clock.now() + timedelta(seconds=1))
        assert grant.expires_at < rt.clock.now() < prepared.expires_at
        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            claim, created = await uow.action_execution_claims.claim(
                proposal_id=proposal.proposal_id,
                grant_id=grant_id,
                provider_name="overview-test",
                now=rt.clock.now(),
            )
            assert created
            await uow.prepared_mutations.mark_external_pending_in_uow(
                prepared.id,
                grant_id,
                claim.claim_id,
                "overview-test",
                now=rt.clock.now(),
            )
            await uow.commit()
        observed = prepared.expires_at + timedelta(seconds=1)
        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            data = await uow.run_sync(lambda tx: select_owner_overview(tx, rt.household, observed))
            await uow.rollback()
        result = overview_snapshot_from_data(data)
        assert result.pending_operation_count == 1
        assert result.next_operation_change_at is None

        if terminal_graph != "executed":
            async with owner_original(rt.factory) as uow:
                bind_repositories(uow)
                if terminal_graph.startswith("settled"):
                    await uow.action_execution_claims.mark_sent(
                        claim.claim_id, rt.clock.now() + timedelta(milliseconds=500)
                    )
                disposed = await uow.action_execution_claims.dispose_subject_revoked(
                    claim.claim_id, rt.clock.now() + timedelta(seconds=1)
                )
                expected_state = (
                    "settled_subject_revoked"
                    if terminal_graph.startswith("settled")
                    else "cancelled_subject_revoked"
                )
                assert disposed.state == expected_state
                if terminal_graph.endswith("expired"):
                    await uow.run_sync(
                        lambda tx: _close_profile_deletion_inventories(
                            tx,
                            household_id=rt.household,
                            profile_id=rt.owner,
                            actor_id=rt.owner,
                            proposal_id=uuid4(),
                            idempotency_key=uuid4(),
                            now_text=utc_storage(rt.clock.now() + timedelta(seconds=1)),
                            closures=_approval_closures(rt),
                        )
                    )
                await uow.commit()
            if terminal_graph.endswith("expired"):

                def read_expired(connection: Any) -> tuple[Any, ...]:
                    expired_status = connection.exec_driver_sql(
                        "SELECT status FROM action_proposals WHERE id=?",
                        (str(proposal.proposal_id),),
                    ).scalar_one()
                    legacy_event_rows = tuple(
                        tuple(row)
                        for row in connection.exec_driver_sql(
                            "SELECT record_kind,payload,key_id,mac "
                            "FROM action_approval_event_evidence WHERE request_id=?",
                            (str(proposal.proposal_id),),
                        )
                    )
                    return expired_status, legacy_event_rows

                expired_status, legacy_event_rows = await _canonical_sql(
                    rt.factory, read_expired
                )
                assert expired_status == "expired"
                # `_prepared_pair` is intentionally a canonical format-0 fixture. The profile
                # selector still expires its externally claimed action, while closure history
                # must not fabricate a request or backfill an event for it.
                assert legacy_event_rows == ()
            async with owner_original(rt.factory) as uow:
                bind_repositories(uow)
                revoked_data = await uow.run_sync(
                    lambda tx: select_owner_overview(tx, rt.household, observed)
                )
                await uow.rollback()
            revoked = overview_snapshot_from_data(revoked_data)
            assert revoked.pending_operation_count == 1
            assert revoked.next_operation_change_at is None
            return

        sent_at = rt.clock.now() + timedelta(seconds=1)
        receipt = _receipt(proposal, occurred_at=sent_at + timedelta(seconds=1))
        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            await uow.action_execution_claims.mark_sent(claim.claim_id, sent_at)
            await uow.action_receipts.add_or_get_exact(receipt)
            await uow.action_execution_claims.mark_succeeded(
                claim.claim_id,
                receipt.receipt_id,
                sent_at + timedelta(seconds=2),
            )
            await uow.action_proposals.mark_executed(proposal.proposal_id, receipt.receipt_id)
            await uow.commit()
        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            completed_data = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, observed)
            )
            await uow.rollback()
        completed = overview_snapshot_from_data(completed_data)
        assert completed.pending_operation_count == 1
        assert completed.next_operation_change_at is None

        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            other_proposal, other_prepared = await _prepared_pair(
                rt,
                uow,
                2,
                expires_delta=prepared.expires_at - rt.clock.now(),
            )
            assert other_prepared.expires_at == prepared.expires_at
            await uow.commit()
        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            assert await uow.prepared_mutations.expire_stale_in_uow(now=observed, limit=10) == 1
            await uow.commit()
        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            other_receipt = _receipt(other_proposal, occurred_at=sent_at + timedelta(seconds=2))
            await uow.action_receipts.add_or_get_exact(other_receipt)
            await uow.commit()

        def corrupt_completion(connection: Any) -> None:
            connection.exec_driver_sql(
                "UPDATE action_execution_claims SET receipt_id=? WHERE id=?",
                (str(other_receipt.receipt_id), str(claim.claim_id)),
            )
            connection.exec_driver_sql(
                "UPDATE action_proposals SET execution_receipt_id=? WHERE id=?",
                (str(other_receipt.receipt_id), str(proposal.proposal_id)),
            )

        await _canonical_sql(rt.factory, corrupt_completion, commit=True)
        async with owner_original(rt.factory) as uow:
            bind_repositories(uow)
            with pytest.raises(ValueError, match="external_completion_invalid"):
                await uow.run_sync(lambda tx: select_owner_overview(tx, rt.household, observed))
            await uow.rollback()

    await _canonical_await(rt.factory, exercise())
```

## Complete actual-writer chronology replacement (one case)

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_actual_writer_allows_later_proposal_creation_and_longer_expiry(
    persona_metadata_runtime,
) -> None:
    rt = persona_metadata_runtime

    async def exercise() -> None:
        idempotency_key = uuid4()
        persisted = _persisted(
            rt.household,
            rt.owner,
            rt.context.principal.admin_session_id,
            idempotency_key=idempotency_key,
            timer_id=uuid4(),
            created_at=rt.clock.now(),
            expires_at=rt.clock.now() + timedelta(minutes=10),
        )
        crypto = ActionProposalCrypto(
            bytes(range(32)), source_key_id="action-parameters-root-test-v1"
        )
        validated = crypto.open(
            persisted.encrypted_draft,
            household_id=rt.household,
            proposal_id=persisted.proposal_id,
        )
        proposal_context = ProposalContext(
            household_id=rt.household,
            subject_id=rt.owner,
            actor_subject_id=rt.owner,
            session_id=rt.context.principal.admin_session_id,
            turn_id=validated.binding.turn_id,
        )
        claim_authority = _proposal_authority_service(rt.factory, rt.clock, object())
        proposals = claim_authority._proposals
        proposals._audit = _RecordingAudit()
        proposals._audit_mapper = _ProposalAuditMapper()
        source_receipts = AuditActionSourceReceiptService(
            chain_key_id=rt.keys.audit_chain.key_id,
            chain_root=rt.keys.audit_chain.root_key,
            payload_key_id=rt.keys.audit_payload.key_id,
            payload_root=rt.keys.audit_payload.root_key,
            clock=rt.clock,
        )
        proposals._source_evidence = ActionSourceEvidenceService(
            _UnusedProviderSource(), source_receipts
        )
        async with owner_original(rt.factory) as uow:
            source_receipt_id = await source_receipts.issue_in_uow(
                uow, proposal_context, origin="admin"
            )
            await uow.commit()
        proposals._provenance.attach_local(
            validated.draft,
            proposal_context,
            source_receipt_id=source_receipt_id,
            origin="admin",
        )
        commitment = Commitment(
            algorithm="HMAC-SHA-256",
            key_id="overview-writer-intent-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        )
        mapped = MappedOwnerMutation(
            draft=validated.draft,
            context=proposal_context,
            resource_scope=validated.resource_scope,
            intent_commitment=commitment,
            display_text="Create overview chronology timer",
        )
        coordinator = MutationCoordinator(
            proposals=_AdvancingProposals(proposals, rt.clock),
            prepared_display=PreparedMutationDisplayCipher(
                bytes(range(32)),
                source_key_id="overview-writer-display-v1",
                household_id=rt.household,
            ),
            mapper=_ChronologyMapper(mapped),
            authority=rt.service,
            clock=rt.clock,
            ids=_Ids(),
            uow_factory=_AcceptedProposalMutationScope(rt.factory),
            actions=object(),
        )
        await coordinator.prepare(rt.context, object(), idempotency_key)

        def read_chronology(connection: Any) -> tuple[Any, ...]:
            return tuple(
                connection.exec_driver_sql(
                    "SELECT pm.created_at,pm.expires_at,p.created_at,p.expires_at "
                    "FROM prepared_mutations pm JOIN action_proposals p ON p.id=pm.proposal_id"
                ).one()
            )

        row = await _canonical_sql(rt.factory, read_chronology)
        # Parse through production storage helpers without assuming equal writer samples.
        prepared_created = parse_utc_storage(row[0])
        prepared_expires = parse_utc_storage(row[1])
        proposal_created = parse_utc_storage(row[2])
        proposal_expires = parse_utc_storage(row[3])
        assert prepared_created < proposal_created
        assert prepared_expires < proposal_expires
        async with owner_original(rt.factory) as uow:
            live = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            await uow.rollback()
        assert overview_snapshot_from_data(live).pending_operation_count == 1
        rt.clock.advance(prepared_expires - rt.clock.now())
        async with owner_original(rt.factory) as uow:
            elapsed = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            await uow.rollback()
        assert overview_snapshot_from_data(elapsed).pending_operation_count == 0

    await _canonical_await(rt.factory, exercise())
```

## Preservation and verification boundaries

External-pending retains the exact five parameter values/order. Both nonexecuted terminal families retain mark-sent-before-dispose where applicable, exact expected state, original deletion inventory closure with original UUID/time/key inputs, expired proposal status and empty format-0 history assertions, then pending=1/next-change=None. Executed success retains the real receipt write, claim success, proposal execution, and still-visible preparation; the second unrelated actual receipt is committed before the same two mismatched-receipt tamper updates and exact external-completion denial. No earlier denial replaces a positive step.

Chronology retains the original actual source-receipt service and its keyed roots, provenance, mapper/display/commitment, delegated real current-owner authority, recording audit fixture, and unused provider tripwire. The existing `object()` collaborators are unchanged original inputs; none substitutes for current owner authority, real source validation, real proposal stage, or the scope. The real coordinator still constructs and commits its own preparation.

The only new helper is the class above; auth sequence is inlined in its one consumer rather than introducing another shared auth helper/call surface. Both tests have exactly one `_canonical_await` around their complete exercise, no nested canonical workers, no direct engine access or owner-sync context, no local factory close, no deadline changes. Accepted fixture owns all lifetime/finalizer actions. Ordinary direct originals retain explicit original commits/rollbacks; the consumption commit is newly visible here only because it was formerly hidden inside the legacy helper.

ROOT should review the timing decision, adapter correctness, exact assertions/SQL/parameters/commit graph, and source-preservation proof before applying coherently. Do not create an artificial missing-helper RED or run prohibited legacy native composition. Any real failure is retained and diagnosed; this proposal supplies no preemptive cleanup or success claim. This artifact proposes only these two definitions / six cases; the separate six-definition / seven-case proposal still carries the 128/129 and 4096/4097 boundaries unchanged.
