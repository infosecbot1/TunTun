# Atomic owner recovery factor recorder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. ROOT alone edits Python and executes runtime; agents perform parallel source review.

**Goal:** Genuine dedicated recovery consumes its factors and records candidate_verified/2 -> factors_consumed/3 in the same original writer, with closed-scope custody and no partial durable outcome.
**Architecture:** Reuse RecoveryService, current strict V1 evidence and existing bound SQL repository. Add optional closed authority to construction and required dedicated run UUID to consumption. Preserve ordinary recovery. Retain actual draft event IDs and authenticate real rows before exact old-MAC CAS; sample final time after recorder/audit awaits.
**Tech Stack:** Existing Python/pytest/SQLCipher venv.

## Execution checkpoint — 2026-09-24

This bounded recorder plan is implemented; Phase1 and the project are not complete.
Authoritative final source is the eight-file list and hashes in
`.superpowers/sdd/factor-recorder-final-pins.json`; embedded proposal/test blocks
below preserve the pre-implementation plan and are not the final source copy.
Full commands, outcomes, failed attempts and remaining scope are recorded in
`.superpowers/sdd/factor-recorder-root-verification.md`.

The initial two genuine current-API regressions failed as expected (25ec17).
18 unique new native cases and 11 inherited controls subsequently passed across
bounded groups; 139 affected unit/contract checks passed (d380df). Strict typing,
Ruff and formatting passed. Source reviews accepted the production and fixture
changes; the final lost-response test now additionally verifies the accepted
custody allocation delta is exactly two, matching both bound originals (b2b05f).

Recorded small implementation adjustments: the annotation-only ActionExecutionClaim
import moved behind TYPE_CHECKING to fix observed import-cycle failures; both
missing-scope paths use the agreed single denial; genuine presence-denial audit
uses a lease-owned original; tests use exact exception text separately from
PEP678 diagnostic notes. Additional cases cover denial-audit custody, post-KDF
authority insertion, recorded-update time, absent authority, original deadlines
with freshly issued factors, and commit-response uncertainty. None changes the
adopted policy or authorizes installed/public exposure. Reservation/attestation
still uses fixture seeding; subsequent qualification/family/public work remains.

## Global Constraints

- Existing linked worktree feat/live-cloud-production-composition; no Git writes, no installs/network/installed credentials/DB/native authentication/listeners/VPN/robot/manual cleanup.
- ROOT-only Python/runtime.180second process-group bound,512MiB prelaunch guard,max2 concurrent runtime groups,unique/private/tmp scratch,no bytecode/pytest cache.
- Existing adopted internal design and minor preapproval apply. No new schema or weakened evidence; separate public owner/Edge exposure remains unresolved.
- Actual reservation/candidate construction still fixture-only and remains separately unfinished.
- Preserve real factor verification, genuine audit append, exact original outcome/terminal release and installed scope lease through complete closure.
- No repeated approval/commit pauses for these already authorized small internal changes.

## Design

Chosen: recorder inside genuine final factor writer. A post-commit update can strand consumed codes without run evidence; a second producer duplicates factor validation. Neither alternative is acceptable.
Use the fully read owner-lockout-factor-recorder-source-proposal.md for lifecycle invariants and the full concrete repository code below. No visual decision or new policy question arises.

### Task1: Genuine missing-transition and missing-scope RED

- [x] Create tests/integration/storage/test_owner_lockout_factor_recorder.py with this initial current-API regression:
```python
from __future__ import annotations

import pytest

from tests.fixtures.owner_lockout_custody import owner_original
from tests.integration.storage.test_owner_recovery_runtime import RECOVERY_CODE
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["factor_inputs"], indirect=True),
]


async def _consume(case):
    return await _canonical_await(
        case.factory,
        case.services.recovery.consume(
            case.pin_grant.grant_id, RECOVERY_CODE, case.presence, case.run.binding
        ),
    )


async def _read_run(case):
    async def read():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(case.run.run_id)
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return run

    return await _canonical_await(case.factory, read())


async def test_real_factor_producer_records_its_run_transition(lockout_case):
    case = lockout_case
    grant = await _consume(case)
    run = await _read_run(case)
    assert run.state == "factors_consumed"
    assert run.revision == 3
    assert run.reservation == case.run.reservation
    assert run.candidate == case.run.candidate
    assert run.binding == case.run.binding
    assert run.factors.pin_grant_id == str(case.pin_grant.grant_id)
    assert run.factors.presence_receipt_id == str(case.presence.receipt_id)
    assert run.factors.recovery_grant_id == str(grant.grant_id)


async def test_dedicated_factors_without_run_scope_do_not_consume(lockout_case):
    case = lockout_case
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_factor_scope_required$"):
        await _canonical_await(
            case.factory,
            case.services.recovery.consume(
                case.pin_grant.grant_id, RECOVERY_CODE, case.presence, case.run.binding
            ),
        )
    assert await case.snapshot() == before

```
- [x] Run these two tests under boundedBase with a unique mktemp pytest basetemp.
  Expected real current behavior: success test sees candidate_verified instead of factors_consumed;
  missing-scope test DID NOT RAISE after real factors. Setup errors are not behavioral RED.
- [x] When the explicit scoped API is implemented, amend only _consume to pass
  owner_lockout_run_id=case.run.run_id and compose the fixture recovery with actual offline authority.
  The omission test stays unchanged. This required API adaptation is recorded, not hidden.

### Task2: Bound repository/port

- [x] Apply exact imports/methods in the following fully specified source proposal.
- [x] Retain all existing factor/challenge readers and frozen prior checks.
- [x] Root-review actual diff and run strict mypy before final behavioral claims.

# Factor recorder: concrete repository/port proposal

Source-only proposal, 2026-09-24, for ROOT implementation. Only the repository/port half is specified here. No Python file was changed, imported, compiled or executed. This follows `owner-lockout-factor-recorder-source-proposal.md`; RecoveryService lifecycle, private time helpers and installed/public composition remain outside this document.

Current source supports this without a factual contract blocker. In particular, `OwnerLockoutChallengeVerifier.require_pending` (`services/auth/owner_lockout_challenge.py:43`) requires a candidate and exact binding, but does not require factor evidence or `factors_consumed`. Therefore its existing implementation can be reused before factors. `require_pending_finish_time` (`owner_lockout_records.py:740`) does require `factors_consumed`; do not call it against the candidate-only target or synthesize factor evidence to satisfy it.

The exact durable transition remains `candidate_verified` revision 2 → `factors_consumed` revision 3. No record/schema/migration changes, second verifier, transaction creation, commit, lease acquisition, or reverse adapter import are proposed. Line anchors refer to the source read for this proposal and may move when ROOT edits preceding code.

## Imports and port signatures

In `apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py`, extend the existing contracts import to:

```python
from tuntun_contracts.actions import ActionBinding, ActionReceipt
```

Add these methods immediately after `load_in_uow` in `OwnerLockoutRepositoryPort`:

```python
    async def require_factor_target_in_uow(
        self,
        run_id: UUID,
        binding: ActionBinding,
        *,
        now: datetime,
    ) -> OwnerLockoutRun: ...

    async def record_factors_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        pin_grant_id: UUID,
        presence_receipt_id: UUID,
        recovery_grant_id: UUID,
        code_consumed_audit_event_id: UUID,
        grant_issued_audit_event_id: UUID,
        consumed_at: datetime,
        now: datetime,
    ) -> OwnerLockoutRun: ...
```

In `apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py`, add only:

```python
from tuntun_contracts.actions import ActionBinding
```

The repository already imports every other name used below: `UUID`, `datetime`, `base64`, `canonical_bytes`, `OwnerLockoutRun`, `OwnerLockoutFactorEvidenceV1`, `parse_run_columns`, `run_columns`, `utc_storage`, `require_pending_finish_time` and `WebAuthnChallengeRecord`. The port imports no adapter. The adapter retains its existing import of `_recovery_audit_draft`; nothing creates an import in the opposite direction.

## Exact reusable candidate/challenge split

Replace the existing `require_factors_and_challenge_in_uow` body at `owner_lockout_repositories.py:979` with the following two methods. The original factor/readback checks remain in the public finish method. The private helper consists of the existing candidate, challenge and collision logic, so both callers execute precisely that logic.

```python
    async def _require_candidate_and_challenge_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        candidate = run.candidate
        if candidate is None or run.binding is None:
            raise PermissionError("owner_lockout_candidate_required")
        challenge = await self._uow.webauthn_challenges.find_open_by_challenge_hash_in_uow(
            "owner_recovery",
            bytes.fromhex(candidate.registration_challenge_sha256),
            now=now,
        )
        self._challenges.require_pending(challenge, run, self._authenticator, now=now)
        collisions = await self._uow.run_sync(
            lambda tx: tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT id FROM webauthn_credentials WHERE id=? OR credential_id_sha256=? "
                    "OR credential_id_bytes=? OR public_key_cose=? LIMIT 2",
                    (
                        run.reservation.reserved_credential_id,
                        bytes.fromhex(candidate.credential_id_sha256),
                        base64.b64decode(candidate.credential_id_bytes_b64),
                        base64.b64decode(candidate.public_key_cose_b64),
                    ),
                ).fetchall()
            )
        )
        if collisions:
            raise PermissionError("owner_lockout_replacement_credential_collision")
        return challenge

    async def require_factors_and_challenge_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        require_pending_finish_time(run, now)
        rows = await self._factor_rows(run)
        if (
            rows["pin"]["revoked_at"] is not None
            or rows["recovery"]["revoked_at"] is not None
            or rows["recovery"]["consumed_at"] is not None
        ):
            raise PermissionError("owner_lockout_factor_authority_retired")
        return await self._require_candidate_and_challenge_in_uow(run, now=now)
```

`require_pending_finish_time` already rejects a missing candidate with `owner_lockout_factors_required`, so removing that public method's redundant candidate check preserves its actual missing-factor behavior. The helper's candidate-specific error is reachable from the new candidate path if incorrectly called internally. Do not weaken the global credential ID/public-key collision query to household-only or active-only scope.

## Candidate-only target method

Add this method to the same bound repository. Its `load_in_uow` authenticates the complete run, snapshot and phase links, including the dedicated action, parameter commitment, installation identifiers, candidate/reservation link, and absence of inconsistent replacement/qualification evidence. The explicit binding comparison then checks the entire supplied `ActionBinding`, not a selected subset.

```python
    async def require_factor_target_in_uow(
        self,
        run_id: UUID,
        binding: ActionBinding,
        *,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(binding) is not ActionBinding:
            raise TypeError("owner_lockout_exact_factor_binding_required")
        timestamp = utc_storage(now)
        run = await self.load_in_uow(run_id)
        candidate = run.candidate
        if (
            run.state != "candidate_verified"
            or run.revision != 2
            or candidate is None
            or run.binding is None
            or run.factors is not None
            or run.replacement is not None
            or run.closed_at is not None
            or run.close_reason is not None
        ):
            raise PermissionError("owner_lockout_factor_target_required")
        if run.binding != binding:
            raise PermissionError("owner_lockout_factor_binding_mismatch")
        if (
            not run.reservation.created_at <= timestamp < run.reservation.expires_at
            or not candidate.verified_at <= timestamp < candidate.expires_at
            or timestamp < run.updated_at
        ):
            raise PermissionError("owner_lockout_original_deadline_elapsed")
        await self.require_current_scope_in_uow(run, committed=False)
        await self._require_candidate_and_challenge_in_uow(run, now=now)
        return run
```

`load_in_uow` itself validates an exact nonzero UUID run ID. `utc_storage` validates an exact timezone-aware `datetime`; canonical UTC strings can then be compared lexicographically. The `run.updated_at` guard also refuses a clock moving behind the authenticated candidate-phase record. `require_current_scope_in_uow` rechecks actual owner/profile/subject authority and the exact frozen recovery generation, including missing-epoch/overflow denial (`owner_lockout_repositories.py:1210`).

This repository method validates the database scope. The already-specified enclosing service must separately validate the current signed installation/enrollment scope through its retained lease. No repository method acquires or releases that lease.

## Same-writer factor recorder

Add the following complete method to the repository. The service passes only the actual PIN/presence/new recovery grant identifiers, actual two appended draft IDs, common lockout consumption time, and its fresh recorder observation time. Record fields derived from SQL are not caller arguments.

```python
    async def record_factors_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        pin_grant_id: UUID,
        presence_receipt_id: UUID,
        recovery_grant_id: UUID,
        code_consumed_audit_event_id: UUID,
        grant_issued_audit_event_id: UUID,
        consumed_at: datetime,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(run) is not OwnerLockoutRun or run.binding is None:
            raise TypeError("owner_lockout_exact_factor_run_required")
        identifiers = (
            pin_grant_id,
            presence_receipt_id,
            recovery_grant_id,
            code_consumed_audit_event_id,
            grant_issued_audit_event_id,
        )
        if any(type(value) is not UUID or value.int == 0 for value in identifiers):
            raise TypeError("owner_lockout_exact_factor_identifiers_required")
        consumed_timestamp = utc_storage(consumed_at)
        timestamp = utc_storage(now)
        if not run.updated_at <= consumed_timestamp <= timestamp:
            raise PermissionError("owner_lockout_factor_time_invalid")

        current = await self.require_factor_target_in_uow(run.run_id, run.binding, now=now)
        if current != run:
            raise PermissionError("owner_lockout_run_changed")
        old = await self._row("owner_lockout_runs", "id", str(run.run_id))
        if parse_run_columns(old, self._authenticator) != run:
            raise PermissionError("owner_lockout_run_changed")

        pin = await self._authority_row("authentication_grants", str(pin_grant_id))
        pin_challenge = await self._authority_row(
            "authentication_challenges", _canonical_uuid(pin["challenge_id"])
        )
        pin_credential = await self._authority_row(
            "auth_credentials", _canonical_uuid(pin_challenge["credential_id"])
        )
        presence = await self._authority_row("local_presence_receipts", str(presence_receipt_id))
        recovery = await self._authority_row("authentication_grants", str(recovery_grant_id))
        recovery_challenge = await self._authority_row(
            "authentication_challenges", _canonical_uuid(recovery["challenge_id"])
        )
        code = await self._authority_row(
            "auth_credentials", _canonical_uuid(recovery_challenge["credential_id"])
        )

        evidence = OwnerLockoutFactorEvidenceV1.model_validate(
            {
                "schema_version": "tuntun.owner-lockout.factors.v1",
                "run_id": str(run.run_id),
                "binding_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.binding.v1", canonical_bytes(run.binding)
                ),
                "pin_grant_id": str(pin_grant_id),
                "pin_credential_id": _canonical_uuid(pin_credential["id"]),
                "pin_credential_version": pin_credential["version"],
                "presence_receipt_id": str(presence_receipt_id),
                "recovery_code_credential_id": _canonical_uuid(code["id"]),
                "recovery_code_credential_version": code["version"],
                "recovery_challenge_id": _canonical_uuid(recovery_challenge["id"]),
                "recovery_grant_id": str(recovery_grant_id),
                "code_consumed_audit_event_id": str(code_consumed_audit_event_id),
                "grant_issued_audit_event_id": str(grant_issued_audit_event_id),
                "consumed_at": consumed_timestamp,
                "recovery_grant_expires_at": recovery["expires_at"],
            },
            strict=True,
        )
        updated = OwnerLockoutRun.model_validate(
            {
                **run.model_dump(mode="python"),
                "factors": evidence,
                "state": "factors_consumed",
                "revision": 3,
                "updated_at": timestamp,
            },
            strict=True,
        )
        values = run_columns(updated)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        # Authenticate the complete new phase, projection and binding links.
        parse_run_columns(values, self._authenticator)

        # This independently verifies the actual factors/audit rows, challenge,
        # exact six run-owned artifacts, frozen prior set and preserved state.
        # It does not retire anything or advance the recovery generation.
        await self.require_exact_prior_authority_in_uow(updated, now=now)

        # The source rows have now passed the strict durable factor verifier.
        # Do not record a factor completion already expired at this observation.
        if any(
            not timestamp < _text_value(row["expires_at"])
            for row in (pin, presence, recovery)
        ):
            raise PermissionError("owner_lockout_factor_deadline_elapsed")

        names = tuple(sorted(name for name in values if name != "id"))
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_lockout_runs SET "
                    + ",".join(f"{name}=?" for name in names)
                    + (
                        " WHERE id=? AND revision=? AND state=? "
                        "AND integrity_key_id=? AND integrity_hmac=?"
                    ),
                    tuple(values[name] for name in names)
                    + (
                        str(run.run_id),
                        run.revision,
                        run.state,
                        old["integrity_key_id"],
                        old["integrity_hmac"],
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")
        return updated
```

The extra raw old-row load is intentional and small: the complete public loader checks linked evidence, while the raw authenticated row supplies the exact MAC/key pair for CAS, matching existing `record_replacement_in_uow:1297`. No caller may pass a fake old integrity value. There is one actual SQL writer, so the row comparisons and subsequent CAS are not separated by another SQL transaction.

`OwnerLockoutFactorEvidenceV1.model_validate(..., strict=True)` rejects non-integer/bool/out-of-range credential versions and malformed stored expiry. `_canonical_uuid` rejects malformed SQL identifiers. The subsequent existing factor reader checks every actual scope and link, verifies recovery binding MAC material, presence payload/signature, exact consumed/issued timestamps, actual audit row canonical body and HMAC, and candidate-era issuance windows. Therefore constructing typed evidence here is not itself treated as proof.

The deadline guard after `require_exact_prior_authority_in_uow` uses already-verified original row values and the supplied observation time; it does not pretend that `now` advanced while awaiting. The service remains responsible for sampling a fresh time after this method returns and immediately before commit, then checking all original deadlines. No repository clock or service lifecycle is introduced.

## Evidence provenance and preserved checks

The method resolves the PIN credential through actual PIN grant → actual challenge → actual credential. It resolves the recovery code through the newly issued actual recovery grant → actual recovery challenge → actual code row. Supplied audit UUIDs are the drafts actually appended by `RecoveryService`, not the newest row found by correlation. `_factor_rows(updated)` finds exactly those two audit rows and the existing verifier recreates each expected canonical draft using its exact retained event ID. A different genuine event ID is insufficient unless the full event semantics and actual record link match.

`require_exact_prior_authority_in_uow` (`owner_lockout_repositories.py:1087`) begins with `require_factors_and_challenge_in_uow`; it then loads the frozen snapshot, derives exactly six run-owned locators, rejects collisions with the frozen set, compares the full current prior projection without those six against the exact frozen members, compares preserved owner state with only the actually consumed code normalized, and validates every run-owned row linkage. Keep this implementation unchanged. Calling it for the proposed in-memory `factors_consumed` run is valid: it loads the persisted snapshot, but does not require the persisted run to have already transitioned. The CAS follows it.

The helper split retains all actual challenge checks: purpose-separated `owner_recovery`, challenge hash, snapshot HMAC, complete prepare binding derived from the replacement binding, RP/origin/capability/reserved ID/owner generation/profile version/idempotency, no session/ordinary-preparation promotion, original deadlines, and credential/public-key collision checks. Strict run parsing separately authenticates the candidate's user handle, attestation commitment and immutable reservation links. This does not claim that the still-missing real reservation/attestation producer has been implemented.

The recorder is an internal trusted producer API, not remote authorization. SQL row IDs cannot independently prove that their creation occurred in the same native transaction; same-writer provenance comes from the single real `RecoveryService` call path and the bound UoW. The durable reader independently authenticates what happened. Do not expose `record_factors_in_uow` or an evidence DTO as a route, and do not replace its actual-row reader with acceptance of caller-provided fields.

## Focused verification boundary

No tests were executed here. ROOT can verify this half with the accepted `factor_inputs` fixture and actual temporary SQLCipher custody: complete real factors/audits in one original, record before commit, load afterward, and pass the existing replacement factor reader. Negative cases should target wrong complete binding/phase/epoch, exact row or event cross-link, changed frozen prior, same-timestamp mismatch, expiry at recorder observation, and run CAS failure with all factor/audit effects rolled back. Existing finish tests verify the extracted helper preserves their behavior. The service's advancing-time/final-expiry and terminal custody cases remain in its separate implementation slice.

Self-review: complete method bodies with current names/imports, no placeholder verifier or adapter cycle, no record/migration change, actual-row provenance, exact MAC CAS, frozen snapshot preserved, existing challenge/candidate consumers retained, no lifecycle replanning, and no runtime/project-completion claim.


## Execution boundary

This document currently authorizes only the written RED and repository task.
The whole recorder requires the genuine RecoveryService integration, scoped denial
audit custody and fixture replacement; those complete deltas are being reviewed
in parallel and will be appended before their implementation. This boundary does
not redefine the goal or establish a completed recorder. The complete scoped
implementation instructions below now supersede that temporary boundary.


## Task3: Genuine scoped producer, presence denial custody and fixture integration

- [x] Apply the complete service/fixture deltas below, preserving ordinary recovery.
- [x] Amend both omission errors to owner_lockout_factor_scope_required (one missing-scope denial for absent/invalid run or absent authority).
- [x] Apply explicit run keyword only to dedicated successful callers in the actual tests below.
- [x] Run new cases in groups of at most3native cases, temporal6 in two groups, connected positive/history controls, affected pure units/contracts, strictmypy/Ruff/format.
- [x] Independent review and exact outcome/custody evidence; no full project/installed completion claim.

# Factor recorder: concrete RecoveryService delta

2026-09-24; source-only proposal for ROOT. Only this Markdown is authored. No Python changes/imports/runtime/tests, Git, installation, network, installed data/native authentication or cleanup. Apply with `owner-lockout-factor-recorder-repository-proposal.md`; its two repository methods are prerequisites. This preserves the current temporal implementation in `recovery.py`, including ordinary recovery's post-presence issuance time and final three-factor expiry check.

One additional actual-source issue must be covered: public `LocalPresenceService.verify` calls `_record_denial` on failure, and that method opens its own implicit original (`local_presence.py:814`). The scoped caller cannot invoke that unbound denial writer while holding the installation lease. The narrow extraction below preserves the real signature verifier and denial event, but lets RecoveryService own this one denial original. ROOT explicitly accepted this extraction; no generic lifecycle framework or second verifier is introduced.

## Recovery imports and constructor

Add to `apps/core/src/tuntun_core/services/auth/recovery.py`:

```python
from contextlib import suppress
from typing import Literal

from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority,
    ClosedEnrollmentLease,
    OwnerLockoutRepositoryPort,
    OwnerLockoutUnitOfWork,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRun,
    require_pending_finish_time,
)
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
```

Merge imports normally with the existing `typing` and `identity_uow` imports. Add keyword-only `owner_lockout_authority: ClosedEnrollmentAuthority | None = None` after `audit_key_id`. After existing dependency validation and before assigning fields, add:

```python
        if owner_lockout_authority is not None:
            owner_lockout_authority.require_uow_factory(uow_factory)
            authentication.require_uow_factory(uow_factory)
            presence.require_uow_factory(uow_factory)
```

Assign `self._owner_lockout_authority = owner_lockout_authority` with the existing fields. These extra identity checks apply to opted-in composition; existing ordinary constructors remain valid. Do not import the SQL repository or deploy adapter: the repository already imports recovery audit helpers.

## Replace consume and preflight; add the scoped orchestration

The code below replaces only existing `consume` and `_preflight` and adds the named private methods. Keep `_verify_recovery_code` and all existing module-level factor/SQL/audit helpers unchanged. The shared `_produce_in_uow` is the existing production body moved once; it neither creates an original nor commits.

```python
    async def consume(
        self,
        pin_grant_id: UUID,
        recovery_code: str,
        presence_receipt: LocalPresenceReceipt,
        binding: ActionBinding,
        *,
        owner_lockout_run_id: UUID | None = None,
    ) -> AuthGrant:
        if type(pin_grant_id) is not UUID:
            raise TypeError("PIN grant id must be an exact UUID")
        binding = _require_recovery_binding(binding)
        if type(recovery_code) is not str:
            raise ValueError("recovery code must be text")
        if binding.action_name == "credential.owner_lockout.replace":
            if type(owner_lockout_run_id) is not UUID or owner_lockout_run_id.int == 0:
                raise PermissionError("owner_lockout_run_required")
            authority = self._owner_lockout_authority
            if authority is None:
                raise PermissionError("owner_lockout_authority_required")
            return await self._consume_lockout(
                authority, owner_lockout_run_id, pin_grant_id,
                recovery_code, presence_receipt, binding,
            )
        if owner_lockout_run_id is not None:
            raise PermissionError("owner_lockout_factor_binding_required")

        candidates = await self._preflight(pin_grant_id, binding)
        match = await self._verify_recovery_code(candidates, recovery_code)
        verified_presence = await self._presence.verify(presence_receipt, binding)
        async with self._uow_factory() as uow:
            grant = await self._produce_in_uow(
                uow, pin_grant_id, match, verified_presence, binding,
            )
            await uow.commit()
            return grant
        raise RuntimeError("recovery_transaction_incomplete")

    async def _preflight_in_uow(
        self,
        uow: IdentityUnitOfWork,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        context = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
        _require_pin_context(context)
        return await uow.run_sync(
            lambda tx: _active_recovery_candidates(
                self._authentication, tx, binding=binding, now=self._clock.now(),
            )
        )

    async def _preflight(
        self,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        async with self._uow_factory() as uow:
            try:
                candidates = await self._preflight_in_uow(uow, pin_grant_id, binding)
            finally:
                await uow.rollback()
        if not candidates:
            raise PermissionError("recovery_code_consumed_or_invalid")
        return candidates

    async def _require_lockout_target(
        self,
        original: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
        run_id: UUID,
        binding: ActionBinding,
    ) -> OwnerLockoutRun:
        repository = getattr(original, "owner_lockout", None)
        if any(
            not callable(getattr(repository, name, None))
            for name in (
                "load_in_uow", "require_factor_target_in_uow", "record_factors_in_uow",
            )
        ):
            raise PermissionError("owner_lockout_recorder_required")
        repository = cast(OwnerLockoutRepositoryPort, repository)
        observed = await repository.load_in_uow(run_id)
        await lease.require_scope_in_uow(original, observed.scope)
        target = await repository.require_factor_target_in_uow(
            run_id, binding, now=self._clock.now(),
        )
        if target != observed:
            raise PermissionError("owner_lockout_run_changed")
        return target

    async def _close_lockout_original(
        self,
        lease: ClosedEnrollmentLease,
        original: OwnerLockoutUnitOfWork,
        primary: BaseException | None,
        *,
        expected: Literal["committed", "rolled_back"],
    ) -> None:
        # Only this recovery path's exact originals use this small terminal check.
        # The existing lease performs bounded close/retention/quarantine.
        primary = await lease.close_original(original, primary)
        outcome = original.transaction_outcome
        if (
            not original.terminal_release_complete
            or outcome is None
            or not outcome.exit_complete
        ):
            if primary is None:
                primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
        elif primary is None and outcome.state != expected:
            primary = RuntimeError("owner_lockout_terminal_outcome_unresolved")
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

    async def _lockout_preflight(
        self,
        lease: ClosedEnrollmentLease,
        run_id: UUID,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        original = cast(OwnerLockoutUnitOfWork, self._uow_factory())
        lease.bind_original(original)  # Retain before the first native await.
        primary: BaseException | None = None
        candidates: tuple[_RecoveryCandidate, ...] | None = None
        try:
            await original.__aenter__()
            await self._require_lockout_target(original, lease, run_id, binding)
            candidates = await self._preflight_in_uow(original, pin_grant_id, binding)
            await original.rollback()
        except BaseException as error:
            primary = error
        await self._close_lockout_original(
            lease, original, primary, expected="rolled_back",
        )
        if candidates is None:
            raise RuntimeError("recovery_transaction_incomplete")
        if not candidates:
            raise PermissionError("recovery_code_consumed_or_invalid")
        return candidates

    async def _record_lockout_presence_denial(
        self,
        lease: ClosedEnrollmentLease,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
        denial: PermissionError,
    ) -> None:
        # A denial audit is the existing required event, not a factor mutation.
        # Preserve the verification denial if allocation, append, commit or close fails.
        try:
            original = cast(OwnerLockoutUnitOfWork, self._uow_factory())
            lease.bind_original(original)
        except BaseException as audit_error:
            with suppress(BaseException):
                BaseException.add_note(
                    denial,
                    "local presence denial audit failed: " + type(audit_error).__name__,
                )
            raise denial.with_traceback(denial.__traceback__) from audit_error
        primary: BaseException | None = None
        try:
            await original.__aenter__()
            await self._presence._append_verification_denial_in_uow(
                original, receipt, binding, str(denial),
            )
            await original.commit()
        except BaseException as audit_error:
            primary = audit_error
        try:
            await self._close_lockout_original(
                lease, original, primary, expected="committed",
            )
        except BaseException as audit_error:
            with suppress(BaseException):
                BaseException.add_note(
                    denial,
                    "local presence denial audit failed: " + type(audit_error).__name__,
                )
            raise denial.with_traceback(denial.__traceback__) from audit_error

    async def _consume_lockout(
        self,
        authority: ClosedEnrollmentAuthority,
        run_id: UUID,
        pin_grant_id: UUID,
        recovery_code: str,
        presence_receipt: LocalPresenceReceipt,
        binding: ActionBinding,
    ) -> AuthGrant:
        with authority.acquire() as lease:
            candidates = await self._lockout_preflight(
                lease, run_id, pin_grant_id, binding,
            )
            # The preflight original is fully rolled back/released before KDF/signature work.
            match = await self._verify_recovery_code(candidates, recovery_code)
            try:
                verified_presence = self._presence._verify_receipt_without_denial_audit(
                    presence_receipt, binding,
                )
            except PermissionError as denial:
                await self._record_lockout_presence_denial(
                    lease, presence_receipt, binding, denial,
                )
                raise

            original = cast(OwnerLockoutUnitOfWork, self._uow_factory())
            lease.bind_original(original)
            primary: BaseException | None = None
            grant: AuthGrant | None = None
            try:
                await original.__aenter__()
                run = await self._require_lockout_target(original, lease, run_id, binding)
                grant = await self._produce_in_uow(
                    original, pin_grant_id, match, verified_presence, binding,
                    lockout_run=run,
                )
                await original.commit()
            except BaseException as error:
                primary = error
            await self._close_lockout_original(
                lease, original, primary, expected="committed",
            )
            if grant is None:
                raise RuntimeError("recovery_transaction_incomplete")
            return grant

    async def _produce_in_uow(
        self,
        uow: IdentityUnitOfWork,
        pin_grant_id: UUID,
        match: _RecoveryMatch,
        verified_presence: LocalPresenceReceipt,
        binding: ActionBinding,
        *,
        lockout_run: OwnerLockoutRun | None = None,
    ) -> AuthGrant:
        if lockout_run is not None:
            # Current signed scope and target were checked after this writer entered.
            now = self._clock.now()
            context = await self._authentication._consume_in_uow_at(
                uow, pin_grant_id, binding, now=now,
            )
            _require_pin_context(context)
            await self._presence._consume_verified_in_uow_at(uow, verified_presence, now=now)
        else:
            context = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
            _require_pin_context(context)
            await self._presence.consume_verified_in_uow(uow, verified_presence)
            # Preserve ordinary recovery's actual post-presence issuance time.
            now = self._clock.now()
        final = await uow.run_sync(
            lambda tx: _require_exact_active_recovery_candidate(
                self._authentication, tx, candidate=match.candidate, binding=binding, now=now,
            )
        )
        if final != match.candidate:
            raise PermissionError("recovery_code_consumed_or_invalid")
        challenge_binding_hmac_key_id, challenge_binding_hmac = (
            self._authentication.binding_hmac_material(binding)
        )
        issued = await uow.run_sync(
            lambda tx: _consume_code_and_issue_recovery_grant(
                tx,
                authentication=self._authentication,
                candidate=match.candidate,
                binding=binding,
                challenge_binding_hmac_key_id=challenge_binding_hmac_key_id,
                challenge_binding_hmac=challenge_binding_hmac,
                now=now,
            )
        )
        code_audit = _recovery_audit_draft(
            "auth.recovery.code_consumed",
            "recovery_code_consumed",
            binding,
            now,
            audit_root=self._audit_root,
            audit_key_id=self._audit_key_id,
            correlation_id=match.candidate.credential.credential_id,
            binding_hmac_key_id=challenge_binding_hmac_key_id,
            binding_hmac=challenge_binding_hmac,
            payload={
                "credential_id": str(match.candidate.credential.credential_id),
                "credential_version": match.candidate.version,
                "owner_generation": match.candidate.owner_generation,
                "profile_version": match.candidate.profile_version,
            },
        )
        await self._audit.append(uow, code_audit)
        grant_audit = _recovery_audit_draft(
            "auth.recovery.grant_issued",
            "recovery_grant_issued",
            binding,
            now,
            audit_root=self._audit_root,
            audit_key_id=self._audit_key_id,
            correlation_id=issued.grant.grant_id,
            binding_hmac_key_id=challenge_binding_hmac_key_id,
            binding_hmac=challenge_binding_hmac,
            payload={
                "challenge_id": str(issued.challenge_id),
                "expires_at": utc_storage(issued.grant.expires_at),
                "grant_id": str(issued.grant.grant_id),
            },
        )
        await self._audit.append(uow, grant_audit)
        pin_expires_at = await uow.run_sync(
            lambda tx: _consumed_pin_expiry_in_tx(tx, pin_grant_id, context.consumed_at)
        )
        # Preserve existing post-audit denial precedence before invoking the recorder.
        observed_at = self._clock.now()
        _require_recovery_factor_time(
            observed_at,
            consumed_at=now,
            pin_expires_at=pin_expires_at,
            presence_expires_at=verified_presence.expires_at,
            grant_expires_at=issued.grant.expires_at,
        )
        if lockout_run is not None:
            recorded = await cast(OwnerLockoutUnitOfWork, uow).owner_lockout.record_factors_in_uow(
                lockout_run,
                pin_grant_id=pin_grant_id,
                presence_receipt_id=verified_presence.receipt_id,
                recovery_grant_id=issued.grant.grant_id,
                code_consumed_audit_event_id=code_audit.event_id,
                grant_issued_audit_event_id=grant_audit.event_id,
                consumed_at=now,
                now=observed_at,
            )
            # Recorder awaits may cross any deadline. No redundant SQL expiry read.
            final_now = self._clock.now()
            _require_recovery_factor_time(
                final_now,
                consumed_at=now,
                pin_expires_at=pin_expires_at,
                presence_expires_at=verified_presence.expires_at,
                grant_expires_at=issued.grant.expires_at,
            )
            if utc_storage(final_now) < recorded.updated_at:
                raise PermissionError("recovery_transaction_clock_regressed")
            require_pending_finish_time(recorded, final_now, consumed_at=now)
        # No further awaited operation here; the caller's next await is its commit.
        return issued.grant
```

Add this pure module-level helper immediately before the unchanged `_consumed_pin_expiry_in_tx`. It is the current four checks extracted without changing order or error strings:

```python
def _require_recovery_factor_time(
    now: datetime,
    *,
    consumed_at: datetime,
    pin_expires_at: datetime,
    presence_expires_at: datetime,
    grant_expires_at: datetime,
) -> None:
    if now < consumed_at:
        raise PermissionError("recovery_transaction_clock_regressed")
    if now >= pin_expires_at:
        raise PermissionError("auth_grant_expired")
    if now >= presence_expires_at:
        raise PermissionError("local_presence_receipt_expired")
    if now >= grant_expires_at:
        raise PermissionError("recovery_grant_expired")
```

The exact existing PIN expiry query remains unchanged and is read once after actual audits. The fresh pre-recorder check preserves the existing +61/+121/−1 audit-shift denial precedence instead of allowing the recorder to replace it with its own deadline error. Ordinary recovery performs its original one post-audit time sample and guard. Scoped recovery checks again after recorder awaits using the same authenticated writer's expiry, then runs `require_pending_finish_time` against the real returned `factors_consumed` run. That helper is deliberately not used for candidate-only preflight. It checks original run/candidate/grant deadlines and consumption lower bounds. No deadline or V1 field is widened. The extra comparison against `recorded.updated_at` catches regression behind the recorder observation, not just behind common consumption time.

## Minimal LocalPresenceService extraction

In `apps/core/src/tuntun_core/services/auth/local_presence.py`, add this factory check beside `uow_factory`; it opens no original:

```python
    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._uow_factory:
            raise TypeError("owner_lockout_presence_factory_mismatch")
```

Replace only `verify` and add the two helpers below. Keep `_record_denial`, `_consume_verified_in_uow_at`, `_audit_draft`, signing and issuer code unchanged. The helper contains the existing real verification body verbatim in meaning; valid verification never opens a UoW.

```python
    def _verify_receipt_without_denial_audit(
        self,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
    ) -> LocalPresenceReceipt:
        receipt = _require_presence_receipt(receipt)
        binding = _require_presence_binding(binding)
        try:
            self._bindings.require_exact(receipt.binding, binding)
        except PermissionError as error:
            raise PermissionError("local_presence_binding_mismatch") from error
        if (
            receipt.household_id != binding.household_id
            or receipt.subject_id != binding.subject_id
            or receipt.purpose_id != LOCAL_PRESENCE_PURPOSE_ID
            or receipt.issued_at >= receipt.expires_at
        ):
            raise PermissionError("local_presence_binding_mismatch")
        now = _require_aware_time(self._clock.now(), "local presence verify clock")
        if receipt.expires_at <= now:
            raise PermissionError("local_presence_receipt_expired")
        payload_json = _payload_for_receipt(receipt)
        if not self._authority.verify(
            key_id=receipt.key_id,
            purpose_id=receipt.purpose_id,
            payload_json=payload_json,
            signature=receipt.signature,
        ):
            raise PermissionError("local_presence_signature_invalid")
        return receipt

    async def verify(
        self,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
    ) -> LocalPresenceReceipt:
        # Keep malformed input validation outside the audited-denial try, as today.
        receipt = _require_presence_receipt(receipt)
        binding = _require_presence_binding(binding)
        try:
            return self._verify_receipt_without_denial_audit(receipt, binding)
        except PermissionError as error:
            await self._record_denial(
                "auth.local_presence.verify_denied",
                str(error),
                receipt.binding,
                correlation_id=receipt.receipt_id,
                payload={
                    "receipt_id": str(receipt.receipt_id),
                    "supplied_action_name": binding.action_name,
                },
            )
            raise

    async def _append_verification_denial_in_uow(
        self,
        uow: IdentityUnitOfWork,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
        reason_code: str,
    ) -> None:
        await self._audit.append(
            uow,
            self._audit_draft(
                "auth.local_presence.verify_denied",
                "deny",
                reason_code,
                receipt.binding,
                correlation_id=receipt.receipt_id,
                payload={
                    "receipt_id": str(receipt.receipt_id),
                    "supplied_action_name": binding.action_name,
                },
            ),
        )
```

The scoped denial path retains the original verification error and reports an audit/close error as its cause plus a scalar diagnostic note, matching ordinary denial's semantic outcome without surrendering exact-original custody. `_close_lockout_original` preserves audit cancellation/error during actual closure; the enclosing denial path then retains that failure as the original verification denial's cause. Ordinary `verify` retains its existing `_record_denial` behavior and no new input/authority mode.

## Review and finite seam notes

- Preflight and final target checks occur before their PIN consumption; run/authority/action omission and other-action run IDs deny before crypto. Missing facade is checked after exact original entry but before PIN consumption/KDF/signature verification. Full binding equality comes from the repository target reader, not the action-name dispatch alone.
- Allocation/bind precede every scoped native entry, including the denial audit; `lease.close_original` owns retries/quarantine. Preflight terminal success is required before KDF or another original. Final grant returns only after committed outcome and complete original release. A commit/cancellation error is propagated after closure; this proposal performs no automatic retry, second code consumption or invented readback authorization.
- Retain the existing fixed/advancing-time ordinary recovery regressions. For the new path, the exact late-time seam is `record_factors_in_uow` returning after its final CAS await: advance the clock there and prove the final check rolls back producer/audit/run effects. The new denial-custody seam is `_append_verification_denial_in_uow` after genuine signature rejection: inject append failure or cancellation, and separately hold/fail the exact original's close using existing accepted custody machinery; verify no unbound original/observer, preserved denial and audit cause, correct terminal release or quarantine, and no factor writer allocation. These are concrete seams for the already-planned bounded cases, not an expanded matrix.
- Only one producer body, one KDF path and one actual signature-verifier body exist. The small recovery-only close check invokes the existing lease protocol; it does not introduce a generic callback runner, resource registry, cleanup subsystem or native adapter dependency.
- The repository counterpart must remain strict about frozen prior authority, actual audit rows and the common time. Existing fixture calls for the dedicated action must opt into the authority/run keyword and remove their post-commit factor SQL repair; ordinary fixture calls remain unchanged. No installed/public exposure or Task4 completion is claimed.


# Real factor recorder fixture integration — source advice

2026-09-24. Source-only review. No Python edits/imports/execution, Git operations,
installed/native operations, network access or cleanup. Constructor argument spelling
below is proposed `owner_lockout_authority`; ROOT should align it with the actual
new RecoveryService constructor. The requested consume argument is
`owner_lockout_run_id`.

## Minimal composition

`Task1IdentityMutationServices` is a frozen slotted dataclass
(`services/identity/runtime.py:164`). Replace its `recovery` field with a real newly
constructed `RecoveryService`; retain every other existing service by identity.
The fixture already imports `dataclasses.replace`.

Construct one actual
`ClosedEnrollmentAuthority(issued_install.layout, factory,
execution_provenance="offline_fixture")` immediately after
`InstallationOwnershipReconciler(...).reconcile()` and the authenticated enrolled
fence assertion, currently `tests/owner_lockout_support.py:2055`.
At that point the fixture has the exact real factory, layout, clock, source installation
records, current owner, canonical enrolled passkey and complete key bundle. The
authority constructor itself only validates/stores these dependencies; scope is
actually checked by its acquired lease later inside the factor writer.

Keep this authority in a local `scope_authority` variable, pass it to the new recovery
service and reuse it in the replacement committer. Do not acquire its lease during
fixture setup, share a live lease across tasks, or derive authority from the fixture's
in-memory `scope` object alone.

The existing `services.authentication` and `services.local_presence` already refer to
the same real factory and key material. Reuse `services.recovery._audit`, preserving
the exact existing real `AsyncAuditLedger` instance used by recovery. The suite already
patches that audit dependency for post-audit time and rollback cases. This is fixture
composition, not a production private-state mutation.

```diff
--- tests/owner_lockout_support.py
+++ tests/owner_lockout_support.py
@@
 from tuntun_core.services.auth.persistence import (
@@
 )
+from tuntun_core.services.auth.recovery import RecoveryService
@@
         fence = require_installation_fenced(issued_install.layout.database)
         assert fence.reason == "enrolled" and fence.first_operation_id == str(old.id)
+        scope_authority = ClosedEnrollmentAuthority(
+            issued_install.layout, factory, execution_provenance="offline_fixture"
+        )
+        services = replace(
+            services,
+            recovery=RecoveryService(
+                factory,
+                clock,
+                services.authentication,
+                services.local_presence,
+                services.recovery._audit,
+                audit_root=keys.audit_payload.root_key,
+                audit_key_id=keys.audit_payload.key_id,
+                owner_lockout_authority=scope_authority,
+            ),
+        )
         bootstrap = LocalCredentialBootstrapService(services.authentication)
```

Using `AsyncAuditLedger(audit_chain)` is also authentic, with identical configured
chain and payload keys, but preserving the old recovery audit object is smaller and
retains the existing audit injection seam. Do not replace the audit with a recorder
test double.

## Replace manual factor staging with actual consumption and readback

Keep the seed up through `candidate_verified` unchanged for this bounded integration.
This fixture still does not prove reservation or real attestation production.
Keep real PIN challenge/verification and real signed local-presence production.
The new composition must be in place before the `factor_inputs` early yield, so both
early and normal branches expose the same service instance.

Replace the entire block from current `recovery = await services.recovery.consume`
through the later manual factor UoW's `await original.commit()` with:

```python
        recovery = await _canonical_await(
            factory,
            services.recovery.consume(
                pin_grant.grant_id,
                RECOVERY_CODE,
                presence,
                binding,
                owner_lockout_run_id=run_id,
            ),
        )

        async def read_recorded_factors():
            async with owner_original(factory) as original:
                recorded = await original.owner_lockout.load_in_uow(run_id)
                assert recorded.state == "factors_consumed" and recorded.revision == 3
                assert recorded.reservation == run.reservation
                assert recorded.candidate == run.candidate
                assert recorded.binding == binding
                assert recorded.replacement is None
                assert recorded.factors is not None
                assert recorded.factors.pin_grant_id == str(pin_grant.grant_id)
                assert recorded.factors.pin_credential_id == str(pin_id)
                assert recorded.factors.presence_receipt_id == str(presence.receipt_id)
                assert recorded.factors.recovery_code_credential_id == str(code_id)
                assert recorded.factors.recovery_grant_id == str(recovery.grant_id)
                assert recorded.factors.consumed_at == utc_storage(recovery.issued_at)
                assert recorded.factors.recovery_grant_expires_at == utc_storage(
                    recovery.expires_at
                )
                # This existing reader authenticates the actual factor rows,
                # canonical challenge and both real recovery audit receipts.
                await original.owner_lockout.require_factors_and_challenge_in_uow(
                    recorded, now=clock.now()
                )
                await original.rollback()
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and original.terminal_release_complete
            return recorded

        run = await _canonical_await(factory, read_recorded_factors())
```

This readback is not a second factor writer: it authenticates what the real factor
transaction committed and deliberately rolls back its own read-only transaction.
The callback closes over the revision-2 `run`; assignment to the revision-3 `run`
occurs only after the awaited callback returns.

Reuse the already-composed authority in the existing committer constructor:

```diff
@@
         committer = OwnerLockoutReplacementCommitter(
             factory,
             clock,
-            ClosedEnrollmentAuthority(
-                issued_install.layout, factory, execution_provenance="offline_fixture"
-            ),
+            scope_authority,
             services.authentication,
```

Delete the now-unreferenced `_fixture_factor_update` and `_factor_projection` helpers,
currently lines 293–337, and the fixture-only `OwnerLockoutFactorEvidenceV1` import.
Keep `_sealed_run` and `_fixture_insert`: they still seed the bounded revision-2
candidate/run snapshot. Do not remove unrelated helpers or fabricate production
registration evidence as part of this factor integration.

## Update the early-input caller only

`tests/integration/storage/test_recovery_factor_writer_time.py::_consume` is the
shared dedicated caller for the moving-clock positive and three post-audit negatives.
Pass the actual run UUID there:

```diff
@@
         case.services.recovery.consume(
-            case.pin_grant.grant_id, RECOVERY_CODE, case.presence, case.run.binding
+            case.pin_grant.grant_id,
+            RECOVERY_CODE,
+            case.presence,
+            case.run.binding,
+            owner_lockout_run_id=case.run.run_id,
         ),
```

The `access.change` ordinary-control call near line 170 intentionally omits the new
argument. Passing the lockout run UUID there would make its binding mismatch correct
and would destroy its purpose as an ordinary public-delegate compatibility control.
The direct public presence not-yet-valid test does not call recovery and needs no
change.

An optional extension to `factor_inputs` is yielding `scope_authority`, solely if new
tests need to inspect real acquisition/release or factory mismatch. It is unnecessary
for consumption because the service already owns the composed authority. Never pass
the yielded expected `scope` as a replacement for actual lease validation.

## Custody details

- `new_owner_custody` installs `AsyncUnitOfWorkFactory.__call__` observation before
  first creation. Therefore internal originals allocated by RecoveryService are
  retained in fixture custody even when not explicitly opened with `owner_original`.
- `_canonical_await` runs the whole service call in one tracked task. The service's
  lease acquisition, original allocation, entry, commit/readback and close must stay
  on that task. Do not wrap the call in `owner_original`; that would create a nested
  writer around a service that owns its own transaction.
- `_settle_worker` checks every original allocated by the worker and requires actual
  terminal release, including cancelled/failing calls. Use it for normal consumption
  and readback as in the sketch; `factor_inputs` tests already use it.
- Keep the outer fixture's existing `try/except BaseException/finally _close_fixture`.
  The early-yield `return` still executes that same final cleanup. No new raw task,
  independent factory or manual native connection is needed.
- ClosedEnrollmentAuthority acquires its own filesystem lease per call. Release it
  only after its exact original UoW has reached terminal release, per the production
  implementation; fixture `scope_authority` reuse does not mean lease reuse.

## Finite affected inherited controls

1. `test_recovery_factor_writer_time.py` has six cases after the latest addition:
   moving-clock positive; presence expiry (+61), PIN expiry (+121), clock regression
   (−1) after real audits; ordinary post-presence +9-second issuance; direct public
   presence before-issuance denial. All are `factor_inputs`. Dedicated calls need the
   run UUID; ordinary/public-presence calls do not. Once the recorder runs, the ±clock
   tests may encounter a truthful candidate/run-deadline denial before the former
   final temporal denial. ROOT should preserve their stated temporal target (for
   example by testing the final fence before recorder validation) or revise only the
   expected truthful denial when the test explicitly targets the combined flow;
   never bypass the recorder to retain a historical error string.
2. `tests/security/test_recovery.py::test_recovery_issuance_time_is_sampled_after_presence_consumption`
   at 494 patches the **public** presence consumer. It uses ordinary `_binding()` and
   must continue through the ordinary branch. No run ID/authority is needed there.
3. That file's `test_presence_expiry_race_after_precheck_rolls_back_final_uow` at 731
   patches `presence.verify` to advance 61 seconds. Ordinary recovery must still
   perform verification outside the final writer and then reject in the consumer.
4. `test_owner_lockout_transaction.py:263,283` patches public local-auth consumption
   only during **finish**, after fixture setup. Those hooks still observe the actual
   recovery grant consumption in the committer. Do not switch finish to the private
   shared-time factor helper.
5. `test_owner_lockout_record_boundaries.py:300` modes `overflow_canonical` and
   `overflow_session` stage valid factors and then require final replacement to deny
   before consuming its recovery grant. The recorder should not add finish-only
   credential/session-version increment checks; if it deliberately adds them later,
   these tests need explicit fixture redesign, not silent bypass.
6. Mode `snapshot_probe` returns before candidate/PIN/presence/recovery staging. Its
   new service composition is inert; its capacity/cross-scope tests stay unchanged.
7. Existing complete factor fixtures use `pending_action`, `completed_action`,
   `prepared_open`, `prepared_pending`, `prepared_completed`, `canonical_consumers`,
   `child_memory_consumer`, and `preservation`. Preserve their earlier setup and the
   clock advance before reservation. The recorder receives the exact later run-owned
   PIN challenge/grant and presence receipt; it cannot treat these permitted artifacts
   as unrelated additions to the frozen retirement snapshot.
8. The fixture installs `count_pending` and `count_insert` monkeypatches only **after**
   factor production/readback. Keep that ordering so their existing counters continue
   measuring the committer under test rather than fixture recorder activity.

Once connected, positive replacement tests prove real factors plus the same-writer
recorder. They still do not prove a real reservation/attestation producer or ordinary
replacement-login qualification; those retain their separate task boundaries.


## Complete first finite test selection

```python
from __future__ import annotations

import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository

from tests.fixtures.owner_lockout_custody import owner_original
from tests.integration.storage.test_owner_recovery_runtime import RECOVERY_CODE
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["factor_inputs"], indirect=True),
]


async def _consume(case):
    return await _canonical_await(
        case.factory,
        case.services.recovery.consume(
            case.pin_grant.grant_id, RECOVERY_CODE, case.presence, case.run.binding
        ),
    )


async def _read_run(case):
    async def read():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(case.run.run_id)
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return run

    return await _canonical_await(case.factory, read())


async def test_real_factor_producer_records_its_run_transition(lockout_case, monkeypatch):
    case = lockout_case
    real_append = case.services.recovery._audit.append
    real_record = SqlOwnerLockoutRepository.record_factors_in_uow
    events, originals = {}, []

    async def append(uow, draft, **kwargs):
        result = await real_append(uow, draft, **kwargs)
        if draft.action_code in {"auth.recovery.code_consumed", "auth.recovery.grant_issued"}:
            events[draft.action_code] = (uow, draft.event_id)
        return result

    async def record(repository, run, **kwargs):
        for action, field in (
            ("auth.recovery.code_consumed", "code_consumed_audit_event_id"),
            ("auth.recovery.grant_issued", "grant_issued_audit_event_id"),
        ):
            assert events[action] == (repository._uow, kwargs[field])
        result = await real_record(repository, run, **kwargs)
        assert await repository.load_in_uow(run.run_id) == result
        originals.append(repository._uow)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.services.recovery._audit, "append", append)
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        grant = await _consume(case)
    assert len(originals) == 1
    assert originals[0].transaction_outcome.state == "committed"
    assert originals[0].transaction_outcome.exit_complete
    assert originals[0].terminal_release_complete
    run = await _read_run(case)
    assert run.state == "factors_consumed"
    assert run.revision == 3
    assert run.reservation == case.run.reservation
    assert run.candidate == case.run.candidate
    assert run.binding == case.run.binding
    assert run.factors.pin_grant_id == str(case.pin_grant.grant_id)
    assert run.factors.presence_receipt_id == str(case.presence.receipt_id)
    assert run.factors.recovery_grant_id == str(grant.grant_id)


async def test_dedicated_factors_without_run_scope_do_not_consume(lockout_case):
    case = lockout_case
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_factor_scope_required$"):
        await _canonical_await(
            case.factory,
            case.services.recovery.consume(
                case.pin_grant.grant_id, RECOVERY_CODE, case.presence, case.run.binding
            ),
        )
    assert await case.snapshot() == before


async def test_repeated_factor_producer_keeps_first_committed_evidence(lockout_case):
    case = lockout_case
    await _consume(case)
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_factor_target_required$"):
        await _consume(case)
    assert await case.snapshot() == before


async def test_factor_target_requires_the_complete_binding(lockout_case):
    case = lockout_case
    before = await case.snapshot()
    binding = case.run.binding.model_copy(update={"turn_id": uuid4()})
    with pytest.raises(PermissionError, match="^owner_lockout_factor_binding_mismatch$"):
        await _canonical_await(
            case.factory,
            case.services.recovery.consume(
                case.pin_grant.grant_id, RECOVERY_CODE, case.presence, binding,
                owner_lockout_run_id=case.run.run_id,
            ),
        )
    assert await case.snapshot() == before


@pytest.mark.parametrize("boundary", ["swapped_audits", "after_cas", "after_audit"])
async def test_factor_recording_failure_rolls_back_all_genuine_effects(
    lockout_case, monkeypatch, boundary
):
    case = lockout_case
    before = await case.snapshot()
    real_record = SqlOwnerLockoutRepository.record_factors_in_uow
    real_append = case.services.recovery._audit.append
    reached = []

    async def record(repository, run, **kwargs):
        if boundary == "swapped_audits":
            reached.append(boundary)
            kwargs["code_consumed_audit_event_id"], kwargs["grant_issued_audit_event_id"] = (
                kwargs["grant_issued_audit_event_id"], kwargs["code_consumed_audit_event_id"]
            )
        result = await real_record(repository, run, **kwargs)
        if boundary == "after_cas":
            reached.append(boundary)
            raise RuntimeError("synthetic_after_factor_cas")
        return result

    async def append(uow, draft, **kwargs):
        result = await real_append(uow, draft, **kwargs)
        if boundary == "after_audit" and draft.action_code == "auth.recovery.grant_issued":
            reached.append(boundary)
            raise RuntimeError("synthetic_after_factor_audit")
        return result

    denial = (
        "owner_lockout_audit_link_mismatch" if boundary == "swapped_audits"
        else "synthetic_after_factor_cas" if boundary == "after_cas"
        else "synthetic_after_factor_audit"
    )
    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        patch.setattr(case.services.recovery._audit, "append", append)
        with pytest.raises((PermissionError, RuntimeError), match=f"^{denial}$"):
            await _consume(case)
    assert reached == [boundary]
    assert await case.snapshot() == before


@pytest.mark.parametrize(
    ("seconds", "denial"),
    [(61, "local_presence_receipt_expired"), (-1, "recovery_transaction_clock_regressed")],
)
async def test_final_freshness_is_checked_after_actual_run_cas(
    lockout_case, monkeypatch, seconds, denial
):
    case = lockout_case
    before = await case.snapshot()
    real_record, real_now = SqlOwnerLockoutRepository.record_factors_in_uow, case.clock.now
    offset, reached = timedelta(), []

    async def record(repository, run, **kwargs):
        nonlocal offset
        result = await real_record(repository, run, **kwargs)
        reached.append(result.revision)
        offset = timedelta(seconds=seconds)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        with pytest.raises(PermissionError, match=f"^{denial}$"):
            await _consume(case)
    assert reached == [3]
    assert await case.snapshot() == before


async def test_cancellation_after_run_cas_closes_the_actual_original(lockout_case, monkeypatch):
    case = lockout_case
    before = await case.snapshot()
    real_record = SqlOwnerLockoutRepository.record_factors_in_uow
    originals = []

    async def record(repository, run, **kwargs):
        await real_record(repository, run, **kwargs)
        originals.append(repository._uow)
        asyncio.current_task().cancel()
        await asyncio.Event().wait()

    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        with pytest.raises(asyncio.CancelledError):
            await _consume(case)
    assert len(originals) == 1
    assert originals[0].transaction_outcome.state == "rolled_back"
    assert originals[0].transaction_outcome.exit_complete
    assert originals[0].terminal_release_complete
    assert await case.snapshot() == before

```
