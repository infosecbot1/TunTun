# Bounded current-qualification tests and deferred family-writer delta

2026-09-24. Source-only proposal. No Python file, runtime, import, test, lint,
Git, network or installed/native operation was performed by this agent. ROOT
alone owns implementation and execution. The ready three-case module below
tests the authenticated repository reader; it does **not** claim completed
production family eligibility or attended onboarding provenance.

## Ready repository module

Target: `tests/integration/storage/test_owner_lockout_current_qualification.py`.
Agreed repository API:
`await original.owner_lockout.require_current_qualification_in_uow(case.scope,
now=case.clock.now()) -> OwnerLockoutQualificationV1`.
The repository agent confirmed `owner_lockout_current_qualification_required`
for both no qualification at phase 4 and no qualification for the current
recovery generation. Current-scope ambiguity and authenticated scope mismatch
have separate errors; those are outside this bounded three-case addition.

Each case starts from `lockout_case=reservation_inputs` and real reservation,
candidate, factor, replacement and normal-login producers. Positive cases also
invoke actual DPoP verification and qualification. No run, login evidence or
qualification is inserted by the new module. The first expected RED is an
`AttributeError` at the missing reader method after `_prepared_login` completes;
`pytest.raises(PermissionError)` deliberately cannot swallow that failure.

The helper checks all user SQL tables **inside the same original before and
after the call**, so rollback cannot hide an attempted write. It also checks
the caller remains active, exactly one original was allocated, explicit caller
rollback, terminal release, and an unchanged committed database snapshot. It
uses the existing custody and bounded worker helpers without new raw opens.

```python
from __future__ import annotations

from datetime import timedelta

import pytest
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutQualificationV1

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.integration.storage.test_owner_lockout_dpop import _prepared_login, _prove
from tests.integration.storage.test_owner_lockout_login import _released_since
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]

_REQUIRED = "^owner_lockout_current_qualification_required$"


async def _read_current_readonly(case, *, denied=False):
    before = await _canonical_await(case.factory, case.snapshot())
    custody = owner_custody_for(case.factory)

    async def read():
        receipt = None
        async with owner_original(case.factory) as original:
            assert original.transaction_outcome.state == "active"
            assert not original.transaction_outcome.exit_complete
            assert not original.terminal_release_complete
            in_writer_before = await original.run_sync(_snapshot_in_uow)
            assert in_writer_before == before
            if denied:
                with pytest.raises(PermissionError, match=_REQUIRED):
                    await original.owner_lockout.require_current_qualification_in_uow(
                        case.scope, now=case.clock.now()
                    )
            else:
                receipt = (
                    await original.owner_lockout.require_current_qualification_in_uow(
                        case.scope, now=case.clock.now()
                    )
                )
                assert type(receipt) is OwnerLockoutQualificationV1
            # The reader must neither write nor finish its caller's original.
            assert original.transaction_outcome.state == "active"
            assert not original.transaction_outcome.exit_complete
            assert not original.terminal_release_complete
            assert await original.run_sync(_snapshot_in_uow) == in_writer_before
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
        return receipt, original

    start = len(custody["originals"])
    receipt, original = await _canonical_await(case.factory, read())
    assert _released_since(custody, start) == [original]
    assert await _canonical_await(case.factory, case.snapshot()) == before
    return receipt


async def test_current_qualification_reader_denies_genuine_login_before_dpop(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, _, _, challenge, evidence = await _prepared_login(case, monkeypatch)
    assert finished.state == "replacement_committed" and finished.revision == 4
    assert evidence.run_id == str(finished.run_id)
    assert evidence.login_challenge_id == str(challenge.id)
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before["owner_lockout_qualifications"] == ()

    assert await _read_current_readonly(case, denied=True) is None

    assert dict(await _canonical_await(case.factory, case.snapshot())) == before


async def test_current_qualification_reader_retains_genuine_receipt_after_winner_expiry(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert qualified.run.state == "replacement_login_verified"
    assert qualified.run.revision == 5
    assert await _read_current_readonly(case) == qualified.receipt
    before = await _canonical_await(case.factory, case.snapshot())

    case.clock.advance(session.absolute_expires_at - case.clock.now() + timedelta(seconds=1))
    assert session.idle_expires_at < case.clock.now()
    assert session.absolute_expires_at < case.clock.now()

    assert await _read_current_readonly(case) == qualified.receipt
    assert await _canonical_await(case.factory, case.snapshot()) == before


async def test_current_qualification_reader_cannot_reuse_prior_recovery_generation(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert await _read_current_readonly(case) == qualified.receipt
    before_epoch = dict(await _canonical_await(case.factory, case.snapshot()))
    generation = qualified.receipt.recovery_generation

    def advance_epoch(tx):
        changed = tx.exec_driver_sql(
            "UPDATE owner_admin_recovery_epochs "
            "SET owner_admin_recovery_generation=? "
            "WHERE household_id=? AND owner_subject_id=? "
            "AND owner_admin_recovery_generation=?",
            (
                generation + 1,
                case.scope.household_id,
                case.scope.owner_subject_id,
                generation,
            ),
        ).rowcount
        assert changed == 1

    # Accepted fixture-only scope mutation, through the owned disposable writer.
    await _canonical_await(
        case.factory, _canonical_sql(case.factory, advance_epoch, commit=True)
    )
    before_deny = dict(await _canonical_await(case.factory, case.snapshot()))
    assert before_deny.keys() == before_epoch.keys()
    for table in before_epoch:
        if table != "owner_admin_recovery_epochs":
            assert before_deny[table] == before_epoch[table]
    assert before_deny["owner_admin_recovery_epochs"] != before_epoch[
        "owner_admin_recovery_epochs"
    ]
    assert len(before_deny["owner_lockout_qualifications"]) == 1

    assert await _read_current_readonly(case, denied=True) is None

    assert dict(await _canonical_await(case.factory, case.snapshot())) == before_deny
```

All names above are present in the inspected source or are the agreed new
reader method. The phase-4 assertion deliberately uses the authenticated
evidence/challenge pair: `LoopbackOrLanSessionView` exposes no internal session
ID. No test was executed during preparation.

## Exactly two additional reader negatives

Requested after ROOT applied the initial three-case module. This delta adds
only the two reader checks below. It retains the genuine producer chain,
same-original full user-table snapshots, active transaction checks, explicit
caller rollback and tracked terminal release from the first module. No stored
scope, HMAC, receipt, run, audit or installation evidence is edited in either
case. These remain internal repository tests, not full family eligibility.

Extend the existing imports and helper with this small patch. The existing
three tests keep their calls unchanged; the default denial error stays `_REQUIRED`.

```diff
-from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutQualificationV1
+from tuntun_core.services.auth.owner_lockout_records import (
+    OwnerLockoutQualificationV1,
+    OwnerLockoutScope,
+)
+from tuntun_core.services.storage_time import parse_utc_storage
@@
-async def _read_current_readonly(case, *, denied=False):
+async def _read_current_readonly(
+    case, *, denied=False, scope=None, now=None, expected_error=_REQUIRED
+):
+    selected_scope = case.scope if scope is None else scope
+    selected_now = case.clock.now() if now is None else now
     before = await _canonical_await(case.factory, case.snapshot())
@@
-                with pytest.raises(PermissionError, match=_REQUIRED):
+                with pytest.raises(PermissionError, match=expected_error):
                     await original.owner_lockout.require_current_qualification_in_uow(
-                        case.scope, now=case.clock.now()
+                        selected_scope, now=selected_now
                     )
@@
                     await original.owner_lockout.require_current_qualification_in_uow(
-                        case.scope, now=case.clock.now()
+                        selected_scope, now=selected_now
                     )
```

Then append exactly these two tests. The scope test changes one valid digest
nibble through strict model validation and proves every other field equals
the authentic scope. Discovery therefore still selects the genuine current
run/qualification, and the exact authenticated scope comparison must deny.
The clock test supplies one microsecond before the actual authenticated
`qualified_at` while keeping the fixture clock and persisted evidence unchanged.
Each test first proves the genuine current read succeeds, then proves the exact
new denial and unchanged committed SQL; the helper proves no writes even before
rollback.

```python
async def test_current_qualification_reader_denies_changed_installation_commitment(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert await _read_current_readonly(case) == qualified.receipt
    commitment = case.scope.installation_identity_commitment
    changed_commitment = ("0" if commitment[0] != "0" else "1") + commitment[1:]
    supplied_scope = OwnerLockoutScope.model_validate(
        {
            **case.scope.model_dump(mode="python"),
            "installation_identity_commitment": changed_commitment,
        },
        strict=True,
    )
    assert type(supplied_scope) is OwnerLockoutScope
    assert supplied_scope.installation_identity_commitment != commitment
    excluded = {"installation_identity_commitment"}
    assert supplied_scope.model_dump(mode="python", exclude=excluded) == case.scope.model_dump(
        mode="python", exclude=excluded
    )
    before = await _canonical_await(case.factory, case.snapshot())

    assert (
        await _read_current_readonly(
            case,
            denied=True,
            scope=supplied_scope,
            expected_error="^owner_lockout_current_qualification_scope_mismatch$",
        )
        is None
    )

    assert await _canonical_await(case.factory, case.snapshot()) == before


async def test_current_qualification_reader_denies_time_before_actual_qualification(
    lockout_case, monkeypatch
):
    case = lockout_case
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    qualified = await _prove(
        case, monkeypatch, finished, key, session, case.make_owner_login(qualify=True)
    )
    assert await _read_current_readonly(case) == qualified.receipt
    actual_now = case.clock.now()
    qualified_at = parse_utc_storage(qualified.receipt.qualified_at)
    supplied_now = qualified_at - timedelta(microseconds=1)
    assert supplied_now < qualified_at <= actual_now
    before = await _canonical_await(case.factory, case.snapshot())

    assert (
        await _read_current_readonly(
            case,
            denied=True,
            now=supplied_now,
            expected_error="^owner_lockout_qualification_clock_regressed$",
        )
        is None
    )

    assert case.clock.now() == actual_now
    assert await _canonical_await(case.factory, case.snapshot()) == before
```

## Deferred required writer port and test collaborator

The adopted writer port remains required, with no default, optional `None`,
public run UUID, route flag or production always-allow branch:

```text
require_lockout_recovery_qualified_in_uow(
    uow, *, household_id: UUID, owner_subject_id: UUID, now: datetime
) -> OwnerLockoutQualificationV1
```

- `ProfileService.create` (`profiles.py:174`): call once immediately after
  `_guardian_generation_for_create` returns and before display-label encryption
  or `uow.profiles.insert`. Pass the same active `uow`,
  `command.household_id`, authenticated current `auth.subject_id`, and the
  already captured `now`. `create_in_uow` checks identity then delegates here;
  `IdentityMutationCoordinator.create_profile` consumes its action grant and
  enters the same method. Ordinary OWNER creation remains forbidden.
- `EnrollmentService._request_in_active_uow` (`enrollment.py:358`): call once
  after the exact live profile/version and current consent/household checks,
  before `uow.enrollments.create`. Pass the original `uow`, authenticated
  household (the checked `profile.household_id`), `auth.subject_id`, and `now`.
  Direct `request`, `request_in_uow`, the enrollment coordinator and the real
  identity local provider converge here. Preserve direct unstaged-ownership,
  prepared execution ownership, privacy and action-bound fresh-passkey checks.

Only after production eligibility exists, add one explicitly test-only recording
allow/deny collaborator to `InMemoryIdentityStore` in `tests/identity_support.py`.
Inject it explicitly into both constructors at current lines 546/563, and into
the separate `EnrollmentService` constructor in
`tests/e2e/test_privacy_interrupt.py:758`. The probe records `(uow, household_id,
owner_subject_id, now)`, verifies `uow is store.scope.require_active_uow()`, and
can raise a stable sentinel `PermissionError`. Its permissive outcome models
only an admitted collaborator response; it is not an authenticated receipt,
qualification producer, SQL fixture receipt or onboarding proof. Keep it in
tests; production builders continue to construct the actual mandatory guard.
Do not add an optional production builder parameter just to keep old fixtures
passing. Existing isolated SQL enrollment fixtures presently seed a child and
consent plus hand-built auth; those may be adapted with explicit test service
construction for their repository purpose, never cited as family eligibility.

The small unit delta is one parametrized allow/deny test for each writer, each
with direct, explicit-in-UoW and coordinator entry (six executions per writer):

- Use existing exact command/grant factories. For direct profile create, open
  `mutation_scope` first. For direct enrollment request, leave scope closed to
  cover its own scope-opening branch. Explicit-in-UoW opens one caller scope;
  coordinator opens its own scope and consumes its own bound grant.
- Deny only after valid existing authorization. Assert the exact recorded
  original/current owner/household/time, zero repository `write_count`, no new
  subject/enrollment, unchanged audit count and no committed changes. These
  fake repository counters are outside the snapshot and therefore prove no
  attempted insert, even after rollback.
- Permit with the same exact invocation assertions and one inserted record/
  normal audit. For enrollment the target is a child while the recorded owner
  must remain `identity_env.owner.id`; for profile creation use ADULT, and keep
  the existing child/guardian generation tests as coverage of child creation.
- Strengthen existing denial tests with `probe.calls == []` where checks precede
  the guard: profile non-owner/invalid guardian and enrollment bound-passkey,
  stale version/consent. Preserve existing cross-scope tests, privacy tests and
  direct-versus-prepared action ownership coverage. No broad matrix is needed.

These unit tests prove placement and entry convergence, not authentication of
qualification evidence. The real reader tests above cover evidence independently.

## Native family continuation prerequisites

`test_owner_lockout_dpop.py:_prepared_login` and `_prove` provide the genuine
phase-4 and phase-5 seam. They use the same `case.factory`, exact custody,
`case.clock`, closed installation scope authority, current epoch, authenticator
and audit keys. The new reader can accept that exact `offline_fixture` scope as
internal authentication evidence. It cannot upgrade it to attended installation.

The missing production prerequisite is concrete:
`OwnerLockoutScope.original_setup_request_id` is typed strictly `None`, and the
fixture scope is explicitly `execution_provenance="offline_fixture"`. The
required real original setup request/closure and attended-installed provenance
have no producer here. A successful reader is therefore insufficient to open
the production family port. Do not manufacture an onboarding receipt, reinterpret
the DPoP receipt as onboarding, or relax this distinction in the writer.

A later genuine family positive path also needs a newly issued action-bound
passkey grant. `_canonical_local_passkey_grant` in `tests/owner_lockout_support.py`
uses synthetic legacy passkey material; replacement retires that credential, so
the helper is unsuitable for the postreplacement positive path. The real seam is
`ProductionOwnerPasskeyAuthService.create_passkey_options(BoundActionRequest,
context)` and `verify_passkey_assertion(BoundPasskeyAssertionRequest, context)`
(`owner_passkeys.py:629,723`), using the actual replacement private key (fixture
scalar 79), exact credential bytes/user handle, a higher sign count, and a new
prepared action's binding. It emits a persisted grant consumed by the actual
family mutation; an ordinary login session or the recovery grant is insufficient.

Prepared issuance must have actual current session/proposal/source evidence and
the exact desired action. Existing native profile mutation tests demonstrate
this WebAuthn step-up for export/delete, but `OwnerActionMapper` currently accepts
only export/delete and memory intents. It does not provide a family create or
enrollment intent mapper. Existing `IdentityLocalActionProvider` is real and
registered for enrollment; no profile-create local provider was found. Thus do
not reuse an export binding, directly seed an authentication grant/prepared row,
or claim the current public mapper supplies the missing family path. A narrowly
composed internal prepared producer would need to use real proposal/source and
prepared authority APIs; public route work remains separate.

Enrollment additionally needs a real live same-household subject and exact
current modality consent. Existing `test_enrollment_sql.py` provides repository
mechanics, but its seeded consent and hand-built `AuthContext` do not themselves
meet the requested connected authority proof. Both future writer tests must
read current qualification in their own mutation original, with the same-factory
closed lease/custody composition supplied by ROOT, then show the normal family
insert/audit and fresh grant consumption commit together.
