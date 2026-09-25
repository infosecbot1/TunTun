# First actual DPoP qualification: audit delta

2026-09-24. Source-only proposal; no Python source, tests, runtime, Git, installed state, or native fixture was changed or executed for this note. Names below are coordinated with the repository and native-test proposals. ROOT owns implementation and runtime verification.

## Durable contract

The new qualification event is `auth.owner_lockout.replacement_login_verified`, outcome `allow`, reason `owner_lockout_recovery`, actor `subject:{owner_subject_id}`, correlation the recovery run UUID. Both the event's `occurred_at` and the canonical payload's `login_proof_verified_at` are the retained observation time of the actual successful ordinary DPoP proof. They must equal the receipt's `login_proof_verified_at`, `qualified_at`, and terminal run's `updated_at`. Later clock observations must reject regression or lost proof/session freshness, not move this retained timestamp.

The private payload binds the authenticated run, exact normal-login session and challenge, fresh session-key hash, actual consumed JTI hash, post-replacement recovery generation, and authenticated replacement-evidence commitment. There is no raw token, public proof object, signature, or private key. It deliberately has no qualification receipt UUID: the repository allocates that UUID only after audit append. The event UUID is carried by the audit draft and subsequently stored as the receipt's existing `login_audit_event_id`.

Use the distinct private-commitment purpose `auth.owner-lockout.qualification-audit.v1` and payload schema `tuntun.owner-lockout.qualification-audit.v1`. The existing replacement event purpose and schema stay unchanged.

The payload formatter is not an authentication boundary. Its arguments must come from authenticated run/login evidence and a successful actual DPoP verifier. The repository remains responsible for exact current SQL session/credential/proof/nonce/replay links, current installation/owner/recovery scope, and historical retirement effects. The pure helper checks shape and obvious cross-links so a producer/reader disagreement fails closed.

## Proposed complete pure module

Create `apps/core/src/tuntun_core/services/auth/owner_lockout_qualification_audit.py` with the following complete content. Its only project dependencies are audit/base contracts, owner-lockout records, and the existing pure UTC formatter. In particular it imports no owner-passkey service, SQL adapter, challenge coordinator, or writer lifecycle code. The commitment callable lets the producer use its existing private-commitment collaborator and the reader use its existing audit key material without adding an import cycle.

```python
"""Pure canonical audit mapping for first actual ordinary DPoP qualification."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutLoginEvidenceV1,
    OwnerLockoutRun,
)
from tuntun_core.services.storage_time import utc_storage

QUALIFICATION_AUDIT_PURPOSE = "auth.owner-lockout.qualification-audit.v1"


def qualification_audit_payload(
    run: OwnerLockoutRun,
    login: OwnerLockoutLoginEvidenceV1,
    *,
    login_proof_jti_sha256: bytes,
    verified_at: datetime,
) -> bytes:
    if type(run) is not OwnerLockoutRun or type(login) is not OwnerLockoutLoginEvidenceV1:
        raise TypeError("owner_lockout_exact_qualification_audit_records_required")
    if type(login_proof_jti_sha256) is not bytes or len(login_proof_jti_sha256) != 32:
        raise TypeError("owner_lockout_qualification_audit_jti_invalid")
    proof_time = utc_storage(verified_at)
    replacement = run.replacement
    if (
        run.state not in {"replacement_committed", "replacement_login_verified"}
        or replacement is None
        or run.factors is None
    ):
        raise PermissionError("owner_lockout_qualification_audit_state_mismatch")
    if (
        login.run_id != str(run.run_id)
        or login.replacement_credential_id != replacement.replacement_credential_id
        or login.replacement_credential_id_sha256 != replacement.replacement_credential_id_sha256
        or login.replacement_credential_version != replacement.replacement_credential_version
        or login.recovery_generation != replacement.recovery_generation_after
        or login.authenticated_at < replacement.committed_at
        or proof_time < max(run.updated_at, login.authenticated_at)
        or (run.state == "replacement_login_verified" and proof_time != run.updated_at)
    ):
        raise PermissionError("owner_lockout_qualification_audit_link_mismatch")
    return canonical_mapping_bytes(
        {
            "schema_version": "tuntun.owner-lockout.qualification-audit.v1",
            "run_id": str(run.run_id),
            "login_admin_session_id": login.admin_session_id,
            "login_challenge_id": login.login_challenge_id,
            "login_proof_key_sha256": login.session_proof_key_sha256,
            "login_proof_jti_sha256": login_proof_jti_sha256.hex(),
            "recovery_generation": login.recovery_generation,
            "replacement_evidence_commitment": login.run_replacement_evidence_commitment,
            "login_proof_verified_at": proof_time,
        }
    )


def qualification_audit_draft(
    run: OwnerLockoutRun,
    login: OwnerLockoutLoginEvidenceV1,
    *,
    login_proof_jti_sha256: bytes,
    verified_at: datetime,
    event_id: UUID,
    commit_payload: Callable[[str, bytes], Commitment],
) -> AuditDraft:
    if type(event_id) is not UUID or event_id.int == 0:
        raise TypeError("owner_lockout_exact_qualification_audit_id_required")
    if not callable(commit_payload):
        raise TypeError("owner_lockout_audit_commitments_required")
    body = qualification_audit_payload(
        run,
        login,
        login_proof_jti_sha256=login_proof_jti_sha256,
        verified_at=verified_at,
    )
    return AuditDraft(
        event_id=event_id,
        occurred_at=verified_at,
        actor_pseudonym=f"subject:{run.scope.owner_subject_id}",
        action_code="auth.owner_lockout.replacement_login_verified",
        outcome="allow",
        reason_code="owner_lockout_recovery",
        correlation_id=run.run_id,
        payload_commitment=commit_payload(QUALIFICATION_AUDIT_PURPOSE, body),
    )
```

The bounded login model already validates canonical UUIDs, hashes, generation and UTC fields. `utc_storage` rejects non-datetime or naive timestamps; the extra exact-byte check bounds the actual JTI hash. No second JTI representation or normalization is invented. `login.run_replacement_evidence_commitment` is trusted only after `parse_login_evidence_columns` or the repository's equivalent authenticated writer readback has recomputed it from the run's replacement evidence.

## Borrowed writer call sequence

The qualifier uses the actual `LoopbackDpopVerification` returned by the ordinary verifier and retains `verified_at` from that transaction owner. Once `require_verified_session_in_uow` has returned authenticated login evidence and historical/current authority checks passed, use this sequence in the same borrowed original:

```python
draft = qualification_audit_draft(
    run,
    login,
    login_proof_jti_sha256=verification.jti_sha256,
    verified_at=verified_at,
    event_id=uuid4(),
    commit_payload=self._audit_commitments.commit_private,
)
await self._audit.append(tx, draft)
qualification = await tx.owner_lockout.record_qualification_in_uow(
    run,
    principal=principal,
    verification=verification,
    proof_public_key_p256_jwk_json=proof_public_key_p256_jwk_json,
    next_nonce_sha256=next_nonce_sha256,
    verified_at=verified_at,
    audit_event_id=draft.event_id,
    now=now,
)
```

This is a call sequence inside the coordinator, not a standalone implementation of its clock/scope/lifecycle policy. The transaction owner still samples and retains time after these awaits, rejects regression, and rechecks the actual proof's unchanged integer-second freshness rule and live session expiry before commit. If any final check, audit append, receipt insert, CAS, or readback fails, the audit, qualification, run, replay insertion, and nonce rotation all roll back together. The coordinator does not allocate, enter, commit, close, or switch to a nested writer.

The terminal branch authenticates the already committed receipt/event via `load_in_uow` and returns that receipt. It appends no second qualification event and does not overwrite the first successful session/key/JTI. A valid newer ordinary login may have no login evidence once already qualified; that does not change how the original winner's durable audit is read.

The real audit collaborator's method is `AsyncAuditLedger.append`, **not** `append_in_uow`. Its returned `AuditReceipt.receipt_id` is the ledger row UUID and must not replace `draft.event_id` in `login_audit_event_id`.

## Complete durable reader addition

In `apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py`, import:

```python
from tuntun_core.services.auth.owner_lockout_qualification_audit import (
    qualification_audit_draft,
)
```

`partial`, `commit_private`, `UUID`, `parse_utc_storage`, both record models, and `parse_login_evidence_columns` already exist in this module. Add this complete method next to `_require_replacement_audit`:

```python
async def _require_qualification_audit(
    self,
    run: OwnerLockoutRun,
    qualification: OwnerLockoutQualificationV1,
    login: OwnerLockoutLoginEvidenceV1,
) -> None:
    # The caller has authenticated the complete SQL projections and all
    # run/qualification/login links with parse_qualification_columns.
    expected = qualification_audit_draft(
        run,
        login,
        login_proof_jti_sha256=bytes.fromhex(qualification.login_proof_jti_sha256),
        verified_at=parse_utc_storage(qualification.login_proof_verified_at),
        event_id=UUID(qualification.login_audit_event_id),
        commit_payload=partial(
            commit_private,
            self._factors.audit_root,
            self._factors.audit_key_id,
        ),
    )
    row = dict(
        await self._uow.run_sync(lambda tx: _audit_row_in_tx(tx, str(expected.event_id)))
    )
    self._factors.require_audit(row, expected)
```

In `load_in_uow`, replace only the existing terminal qualification branch with the following. Keep the preceding actual run/snapshot/retirement-row reads and subsequent return unchanged:

```python
if run.state == "replacement_login_verified":
    if qualified_row is None:
        raise PermissionError("owner_lockout_qualification_missing")
    self._authenticator.require("auth.owner-lockout.qualification.v1", qualified_row)
    qualified = parse_record(
        OwnerLockoutQualificationV1, qualified_row["receipt_json"], 32768
    )
    login_row = await self._row(
        "owner_lockout_login_evidence", "admin_session_id", qualified.login_admin_session_id
    )
    qualification = parse_qualification_columns(
        qualified_row, login_row, run, self._authenticator
    )
    login = parse_login_evidence_columns(login_row, run, self._authenticator)
    await self._require_qualification_audit(run, qualification, login)
elif qualified_row is not None:
    raise PermissionError("owner_lockout_qualification_state_mismatch")
```

This consciously repeats the small login parser once to obtain its authenticated return value; it does not broaden or change the existing pure parser's return type. The first qualification parse is still required to authenticate the locator before selecting its login row. All historical terminal reads, replacement/status readback, the qualification writer's immediate SQL readback, and later ordinary logins consequently authenticate the actual event before accepting the terminal state. A qualification writer must append first, because its post-CAS `load_in_uow` now requires that event already to exist in the original transaction.

`_audit_row_in_tx` requires exactly one actual SQL audit row for the event UUID. `OwnerLockoutFactorVerifier.require_audit` then requires strict canonical `AuditDraft` JSON equal to the reconstructed expected draft, recomputes the audit public hash and chain HMAC against the stored previous hash and configured audit key, and checks the SQL `occurred_at` projection. An event ID in an authenticated receipt alone is insufficient. This deliberately reuses the existing replacement/factor audit verification contract; it adds no separate full-ledger traversal or new key policy.

Keep `parse_qualification_columns` pure. It continues to authenticate the qualification/login rows and exact scope/run/replacement/factor/time links, including `qualified_at == login_proof_verified_at` from the receipt model. It cannot fetch or verify an audit row and must never be described as doing so. Authenticated *durable qualification* is established by the repository path including `_require_qualification_audit`.

## Existing fixtures and focused verification implications

- `tests/owner_lockout_support.py:1957–1965` already composes a genuine `AuditLedger`, the same audit-payload key material, and the concrete `OwnerLockoutFactorVerifier`; `:2194–2195` and `:2451–2452` show the existing `AsyncAuditLedger` plus `PrivateCommitmentService(keys.audit_payload)` pattern. The new native qualifier should receive that same ledger/key pairing. No fabricated `AuditDraft` return or placeholder UUID can count as a successful event.
- `tests/owner_lockout_support.py:2160–2180` constructs the real normal-login service. New qualification-enabled native composition must inject the qualifier there or through an equivalent concrete service constructor. Tests that stop after ordinary WebAuthn login still expect no qualification/event and keep their existing assertions.
- `tests/integration/storage/test_owner_lockout_login.py:338` and its `_only_normal_login_changes` helper intentionally prove login evidence without proof possession. Their no-qualification assertion remains valid because those scenarios do not call the successful actual DPoP path. The same applies to existing login negative/unmatched/retention tests.
- `tests/integration/storage/test_owner_lockout_transaction.py:454` deliberately seeds only an HMAC-valid revision-5 run and expects `owner_lockout_qualification_missing`. Keep that negative fixture. Do not "repair" it by adding a synthetic positive audit.
- `tests/unit/auth/test_owner_lockout_login_evidence.py:38` uses a synthetic terminal model to test only pure login-evidence parsing. It does not call durable `load_in_uow` and does not need native audit rows. `tests/unit/auth/test_owner_lockout_record_links.py` currently has pure run/retirement fixtures, not a positive durable qualification fixture.
- `tests/integration/storage/test_owner_lockout_migration.py:574–580,747–758` uses intentionally schema-only placeholders to check DDL state/uniqueness constraints. They do not claim authenticated qualification and should remain schema-only. Do not use those rows as a positive durable-reader fixture.
- Source search found no current positive `OwnerLockoutQualificationV1` test constructor or `parse_qualification_columns` test invocation. Any new native positive qualified-state fixture must be produced by the real ordinary login, real signed DPoP verification, actual replay/nonce transition, real audit append, immutable receipt insert and run CAS. A manually resealed receipt with a random `login_audit_event_id` must deny at the new SQL audit lookup.

The initial real-native qualification probe should compare the stored SQL event to this helper's expected draft and prove it authenticates through terminal `load_in_uow`; count exactly one new qualification audit alongside one qualification and one run transition. At the real audit-append spy, the receipt has not yet been inserted, by design; verify complete qualification readback at the post-`record_qualification_in_uow` boundary or the qualifier return boundary before outer commit. Failure injected after the genuine append must leave the entire pre-proof SQL image unchanged, including `audit_receipts`, qualification, run, replay and nonce. A focused durable-reader negative should use an absent/substituted audit-event link or an actual audit-row tamper under the established negative-fixture custody and observe fail-closed readback; invoking only the pure parser would not exercise this missing boundary.
