# Direct passkey reader Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development. ROOT alone edits Python and executes Python/import/static/pytest/native commands. Agents perform independent source review and Markdown-only proposals.

**Goal:** Restore the two direct passkey reader definitions (five cases) under accepted same-owner custody, preserving real authority validation and every original oracle.
**Architecture:** Reuse the existing empty guest_identity_base phase and exact composed factory. Reuse two existing strict pre-original seed routes; add the same optional custody route to the third helper without changing its SQL/default behavior. Execute reads and committed negative mutations inside existing canonical workers.
**Tech Stack:** Existing pytest, SQLCipher, owner passkey service, observed synchronous connection custody and canonical async originals.

## Global constraints

Existing linked feature worktree confirmed48ecbc; preserve dirty work. No Git writes/install/network/listener/installed DB/credentials/native auth/VPN/robot/native ownership transfer/reopen/manual cleanup/quarantine clearing. Existing .venv only. ROOT uses the existing180s process-group supervisor,512MiB free floor,max2groups,native alone,no bytecode/pytestcache,unique scratch /private/tmp/tuntun-direct-passkey.qeTH2J. All metadata runtime groups terminal before source changes.
Original source pins freshly match43411a. Reader37933chars; support159321chars. Beforeimages retained in scratch. Full proposal ROOTread3c0437/c02292; independent full source review b71e83 ACCEPT. Small internal test resource-routing choice is within standing approval; no major policy change.
Never run a whole legacy module. Do not modify larger HTTP/action-memory runtime or other tests. No new real WebAuthn/qualification/physical robot proof is claimed by synthetic seeds.

## Execution checklist

- [x] Read actual original tests/helper, complete proposal, exact custody chain review and verify source pins.
- [x] Preserve both complete sources.
- [x] Apply reader changes only; run exact positive under accepted guest phase. Initial4b5ecf collectioncycle fixed by reviewed support-first import; genuine setupRED ee192b missingcustodykeyword with terminalfixture.
- [x] Add exact optional session-authority helper route; samepositive f0953d GREEN then fournegatives c5fef7 GREEN.
- [x] Fullsource/AST3eb5bf preservation, Ruff70ef0e/format45211f; applied independentreview4d7a4e ACCEPT. Singlecalllayout successor accounted.
- [x] Finalsource regressions127 across main117+A5+B3+C2, all exit0;39pinsc7003a match, inventoryunchanged. Evidenceaudit/checkpoints tracked by combined ROOTreport.

Exact selectors:
tests/integration/storage/test_owner_read_runtime.py::test_direct_passkey_read_returns_current_credential_metadata
tests/integration/storage/test_owner_read_runtime.py::test_direct_passkey_read_rejects_changed_revoked_or_expired_authority

Each run is prefixed by the existing boundedBase supervisor, then:
.venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp=<unique scratch child> <exact selectors>
No repeated original/native launch when a live handle exists. Preserve any actual failure and diagnose it without weakening predicates.

## Complete implementation specification

# Direct passkey reader accepted migration proposal

Complete source-only proposal for the existing two definitions / five cases in `tests/integration/storage/test_owner_read_runtime.py`. No Python edits, imports, runtime or native operations were performed. ROOT owns implementation and verification. No production/shared fixture change, new engine/factory, native owner or local closer is proposed.

## Chosen setup seam and alternatives

Use `lockout_case[guest_identity_base]`, which returns the existing fully composed factory with no original and no household/subject seed. This permits the original fixed household `9401`, owner `9402`, credential `9403` and synthetic admin session `9410`, not substitutions from `identity_base`. The actual private key generation, credential bytes/hash/COSE/user handle, zero sign count, transports, RP/origin, owner/profile/credential versions, recovery epoch and timestamps remain the original helper's inputs.

The two existing wrappers `_seed_owner_and_passkey(..., custody=...)` and `_seed_admin_session(..., custody=...)` already route through the accepted `owner_sync_connection`. Reuse their complete bodies unchanged. Add only the same keyword-only optional routing to `_seed_webauthn_session_authority`, whose existing default callers retain `engine.begin()` and identical SQL/parameters. Every newly selected test always supplies the exact actual custody; no unguarded fallback is used by these cases.

This is smaller and more faithful than extracting three transaction-body helpers or copying seven INSERT statements into the reader module. An engine-shaped stand-in is neither necessary nor permitted. Canonical SQL originals are required for the later asynchronous exercise but are not the sole accepted mechanism for these pre-original synchronous seeds:

- `owner_sync_connection` (`tests/fixtures/owner_lockout_custody.py:376`) calls `require_owner_observation` before opening the actual registered engine, performs `BEGIN IMMEDIATE` for `commit=True`, commits, really closes the connection and verifies actual native/wrapper/registry release before returning.
- The already-installed `_observe_owner_allocations` roots the actual SQLAlchemy construction record before initialization and captures the native/guard during `_bind_path_guard`, including partial failures. It forwards the native callback rather than substituting a close flag. The same common fixture finalizer retains failures and remains the only factory/engine/path closer.
- These synchronous calls do not spawn a task, allocate an original or await. They finish sequentially on the calling test task before any service worker starts. The new helper asserts zero originals before and after all three seeds and requires terminal observation. There is no untracked async worker or concurrent raw connection.
- The selected asynchronous read and each negative mutation execute inside the existing `_canonical_await` worker. `_canonical_sql` owns the real mutation original and materializes no SQL result across the boundary. Service-created originals remain observed by the exact same factory/custody.

Source pins before application: reader module `b7203567553da0da0f210452d48c43eaacb2b8a36437bb061466e3b0c8d48094`; passkey support module `be8ceb267c294e5901a4f9ab882cc492a1980d175d7040686e92cfd6ec6e0fa2`.

## 1. Reader-module import/plugin delta

Only remove the imports made unused by these two migrated definitions and add the existing fixture plugin. Keep all other imports, including those used by the larger excluded HTTP/runtime definition.

```diff
--- a/tests/integration/storage/test_owner_read_runtime.py
+++ b/tests/integration/storage/test_owner_read_runtime.py
@@
-from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
-    AsyncUnitOfWork,
-    AsyncUnitOfWorkFactory,
-)
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
@@
-from tuntun_core.adapters.sqlcipher.owner_auth_repositories import owner_auth_repository_facades
@@
-pytestmark = pytest.mark.asyncio
+pytest_plugins = ("tests.owner_lockout_support",)
+pytestmark = pytest.mark.asyncio
```

The module-level marker remains only `asyncio`. The accepted phase is applied to the two selected definitions individually, not to the preceding no-native test or the larger runtime test. Runtime-local support imports below avoid introducing another eager canonical-helper import edge.

## 2. Complete narrow accepted setup helper

Insert this new function immediately after the unchanged `test_direct_passkey_read_rejects_authority_before_credential_projection` and before the positive definition (original line 138). It does not replace any existing helper.

```python
def _accepted_direct_passkey_context(case: Any) -> OwnerRequestContext:
    from tests.fixtures.owner_lockout_custody import require_owner_observation

    assert case.phase == "guest_identity_base"
    assert case.identity.uow_factory is case.factory
    assert case.identity.identity_services is case.services
    assert case.custody["factory"] is case.factory
    assert case.custody["originals"] == []
    case.services.authentication.require_uow_factory(case.factory)
    require_owner_observation(case.custody)
    # The accepted empty phase starts at this exact original seed timestamp.
    # Preserve it rather than replacing the clock or shifting the principal.
    assert case.clock.now() == passkey_support._NOW
    private_key = ec.generate_private_key(ec.SECP256R1())
    engine = case.custody["engine"]
    household_id, subject_id = passkey_support._seed_owner_and_passkey(
        engine,
        private_key,
        custody=case.custody,
    )
    principal = passkey_support._principal(household_id, subject_id)
    context = OwnerRequestContext(principal=principal)
    # These remain explicit synthetic persisted session inputs, not WebAuthn
    # issuance, recovery qualification or a freshly issued action grant.
    passkey_support._seed_admin_session(engine, principal, custody=case.custody)
    passkey_support._seed_webauthn_session_authority(
        engine, principal, custody=case.custody
    )
    assert case.custody["originals"] == []
    require_owner_observation(case.custody)
    return context
```

The original helpers retain exact fixed IDs and all seed values; the generated key is still generated once per case. Nothing in this helper registers a facade, constructs an authority scope, enters a family writer or obtains qualification. The existing full fixture composition already binds the real required guard, but it is not invoked by these owner reads.

## 3. Complete positive replacement

Replace only `test_direct_passkey_read_returns_current_credential_metadata` (original lines 138–163).

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_direct_passkey_read_returns_current_credential_metadata(
    lockout_case: Any,
) -> None:
    from tests import owner_lockout_support as lockout_support

    case = lockout_case
    context = _accepted_direct_passkey_context(case)

    async def exercise() -> None:
        service = passkey_support._owner_service(case.factory, None, case.clock)
        service.require_uow_factory(case.factory)
        result = await service.passkeys(context)

        assert type(result) is PasskeyListView
        assert len(result.passkeys) == 1
        assert result.passkeys[0].credential_id == passkey_support._uuid(9403)

    await lockout_support._canonical_await(case.factory, exercise())
```

The real service's `passkeys` method is unchanged: real persisted authority validation precedes the active-credential projection and actual commit, then the actual `PasskeyListView` maps credential ID, capability, factor, creation and last-use fields. The original exact three assertions are retained. Because the original credential row is retained verbatim, its created-at value is still `_NOW`, capability remains `owner_admin`, factor remains `passkey`, and last-use remains `None`; this migration does not introduce a DTO fake or broaden the assertion matrix.

## 4. Complete four-case negative replacement

Replace only `test_direct_passkey_read_rejects_changed_revoked_or_expired_authority`, including its original parameter decorator (original lines 165–211).

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
@pytest.mark.parametrize("authority_change", ("changed", "revoked", "owner_epoch", "expired"))
async def test_direct_passkey_read_rejects_changed_revoked_or_expired_authority(
    lockout_case: Any,
    authority_change: str,
) -> None:
    from tests import owner_lockout_support as lockout_support

    case = lockout_case
    context = _accepted_direct_passkey_context(case)
    principal = context.principal

    async def exercise() -> None:
        statements = {
            "changed": (
                "UPDATE webauthn_credentials SET credential_version=2 WHERE id=?",
                (str(passkey_support._uuid(9403)),),
            ),
            "revoked": (
                "UPDATE webauthn_credentials SET revoked_at=? WHERE id=?",
                (utc_storage(passkey_support._NOW), str(passkey_support._uuid(9403))),
            ),
            "owner_epoch": (
                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                (str(principal.household_id),),
            ),
        }
        if authority_change in statements:
            statement, parameters = statements[authority_change]

            def mutate(connection: Any) -> None:
                connection.exec_driver_sql(statement, parameters)

            await lockout_support._canonical_sql(case.factory, mutate, commit=True)
        if authority_change == "expired":
            case.clock.advance(principal.absolute_expires_at - case.clock.now())
            assert case.clock.now() == principal.absolute_expires_at
        service = passkey_support._owner_service(case.factory, None, case.clock)
        service.require_uow_factory(case.factory)
        with pytest.raises(PermissionError):
            await service.passkeys(context)

    await lockout_support._canonical_await(case.factory, exercise())
```

The three SQL statements, parameters and committed-before-read ordering are exact originals. The expired case uses the same clock object and advances only forward to the original exact `_NOW + 8 hours` principal boundary; no clock replacement or backwards assignment occurs. The original idle deadline is also earlier, so this remains the original authority-expired case, not a new claim to isolate the absolute-time predicate from idle expiry. Keep the original broad `PermissionError`, not a newly narrowed error string. The actual service is constructed after the mutation/time adjustment as in the original test; no preceding fabricated authority success or grant is introduced.

## 5. Complete session-authority wrapper replacement

In `tests/integration/storage/test_production_owner_passkeys.py`, replace only `_seed_webauthn_session_authority` (original lines 535–544) with this exact block. `owner_sync_connection` is already imported and used by the adjacent two helpers. Do not modify their bodies, `_principal`, `_owner_service`, `_uuid`, constants or any test definition in this module.

```python
def _seed_webauthn_session_authority(
    engine: sa.Engine,
    principal: AdminSessionPrincipal,
    *,
    custody=None,
) -> None:
    with (
        engine.begin() if custody is None else owner_sync_connection(custody, commit=True)
    ) as connection:
        connection.exec_driver_sql(
            "INSERT INTO webauthn_session_authorities "
            "(admin_session_id,credential_id,credential_version,created_at) VALUES (?,?,1,?)",
            (str(principal.admin_session_id), str(_uuid(9403)), utc_storage(_NOW)),
        )
```

Compatibility proof: both existing positional parameters and return `None` remain; the only signature addition is keyword-only `custody=None`. A source-text comparison confirms the complete `connection.exec_driver_sql(...)` body is byte-identical. The default expression still enters exactly `engine.begin()` before evaluating that body, so original lexical dependencies, fixed `9403`, version 1, `_NOW`, commit-on-normal-exit and exception behavior remain the original ones. For selected cases the new route enters the existing strict custody context before that same body; body/commit/close failure propagation follows the already accepted custody helper, with no swallowed denial or manual cleanup. No SQL is moved across a context boundary or duplicated. This is an optional test resource-routing seam, not an optional production authorization dependency.

## Test-first / preservation handoff for ROOT

1. Preserve both full sources. Apply reader changes (sections 1–4) before section 5. Run only the selected positive case under `guest_identity_base`. Expected setup RED is `TypeError` for the missing `custody` keyword on `_seed_webauthn_session_authority`, after the first two real custody-aware seeds. It is a setup-capability RED, **not** a production authentication failure. The sole accepted fixture must still settle native ownership on this failure; do not run the old `migrated_database` path.
2. Apply the exact optional wrapper change. Run the same positive selector; only then run the existing four-case negative selector. These are five distinct cases, not six when counting the repeated positive. ROOT alone chooses bounded regression partitions; no whole legacy module run is requested.
3. Verify all untouched definitions in the reader module, especially the preceding no-native authority-before-projection test and the entire following `test_owner_mutation_runtime_exposes_real_reads_and_http_routes`, are byte-identical apart from the explicitly planned import/plugin area. The larger action-memory/HTTP composition remains outside this slice.
4. Independently compare the complete old/new session-authority SQL body and default route; verify the adjacent custody-aware wrappers and all other passkey-support content remain unchanged. Static formatting may collapse calls, but any semantic delta needs review. No fixture/prod edit or additional helper extraction is authorized by this proposal.
5. Confirm the positive still has exactly one fixed credential and the exact three original assertions; verify the four unchanged parameters, real committed mutations, unchanged broad denial and exact expiry boundary. Actual runtime/cleanup evidence belongs to ROOT's report, not this proposal.

This removes two local UoW factory constructions and their local `aclose` blocks; it does not remove a full identity-builder expression. Synthetic seed/session provenance remains explicit, and no WebAuthn ceremony, recovery qualification, installed attendance, reopen or overall-goal completion is claimed.
