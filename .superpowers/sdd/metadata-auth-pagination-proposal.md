# Metadata authorization and pagination: exact 15-case migration

ROOT-only application/runtime. This source-only proposal changes `tests/integration/storage/test_owner_metadata_views.py` at frozen SHA-256 **`eb0dd82349d06e5e0b2c5d39b94f66829600e78c175fcc6d2b242e113e897da0`**, 50,245 characters. Scope: two necessary import additions, one narrowly scoped canonical counterpart of the existing extended `_profile`, and the four complete decorated replacements below. Preserve the legacy `_profile`, `runtime`, `_enrollment`, all other tests and the newly accepted transaction-order singleton unchanged.

The existing `persona_metadata_runtime` provides the actual current-authority service and explicit synthetic session linked to the accepted owner's credential. It is not WebAuthn issuance, recovery qualification or a family writer. Every test below uses the same `identity_base` factory and one tracked exercise. Only keyset setup uses additional sequential, settled canonical workers—one for each original profile-seed transaction—before its pagination exercise. Helper SQL originals always run inside the caller's tracked worker; no nested `_canonical_await` calls. No new engine/factory/service/fixture/native closer is introduced.

## 1. Exact import hunk

```diff
@@
 from tuntun_core.services.storage_time import utc_storage
 
+from tests.fixtures.owner_lockout_custody import owner_original
 from tests.identity_support import (
     build_test_task1_accounting_factory,
     task1_test_identity_keys,
 )
@@
-from tests.owner_lockout_support import _canonical_await
+from tests.owner_lockout_support import _canonical_await, _canonical_sql
```

Existing local `_canonical_sql` imports in other tests remain unchanged; the new module-level import is used by the new helper/replacements. No new dependency or fixture plugin is needed.

## 2. New helper immediately after the unchanged legacy `_profile`

This is deliberately not `consent_support._profile`: that helper cannot preserve exact UUID/active/revocation fields. `_accepted_profile` retains every original signature default, UUID-selection expression, SQL byte sequence, field value and timestamp expression except the `rt` annotation and ownership wrapper. It runs only inside the caller's already tracked worker; it does not start another worker. Each call still commits its own profile insertion before returning, preserving the original 3/101 separate seed transactions. UUID allocation occurs before the SQL callback; callback return is `None`.

```python
async def _accepted_profile(
    rt: Any,
    profile_class: str = "adult",
    *,
    label: str = LABEL,
    household: UUID | None = None,
    subject: UUID | None = None,
    active: int = 1,
    revoked: datetime | None = None,
) -> UUID:
    subject, household = subject or uuid4(), household or rt.household
    child = profile_class in {"k2", "n1"}

    def insert(tx: Any) -> None:
        tx.exec_driver_sql(
            "INSERT INTO subjects (id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,active,"
            "authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,NULL,?, ?,1,1,NULL,?,?,?)",
            (
                str(subject),
                str(household),
                str(rt.owner) if child else None,
                1 if child else 0,
                profile_class,
                rt.crypto.seal_display_label(household, subject, 1, label),
                b"[]",
                active,
                utc_storage(auth._NOW),
                utc_storage(auth._NOW),
                None if revoked is None else utc_storage(revoked),
            ),
        )

    await _canonical_sql(rt.factory, insert, commit=True)
    return subject
```

## 3. Complete four decorated replacements

Replace the current contiguous block starting at the existing `revoked` decorator for `test_inactive_detail_and_page_lookahead_fail_before_decode`, through the end of `test_invalid_cursor_precedes_profile_query`, immediately before the original enrollment `state` parameterization. The four definitions below are the complete replacement block.

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("revoked", [False, True])
async def test_inactive_detail_and_page_lookahead_fail_before_decode(
    persona_metadata_runtime: Any, monkeypatch: Any, revoked: bool
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    async def exercise() -> None:
        subject = await _accepted_profile(
            rt, subject=UUID(int=(1 << 128) - 1), active=0, revoked=auth._NOW if revoked else None
        )
        calls: list[object] = []
        monkeypatch.setattr(ProfileCrypto, "open_display_label", lambda *args: calls.append(args))
        for run in (
            lambda: reader.profile(rt.context, subject),
            lambda: reader.profiles(rt.context, ProfileFilter(limit=1)),
            lambda: reader.profiles(rt.context, ProfileFilter(active=False)),
        ):
            with pytest.raises(PermissionError, match="owner_metadata_policy_unavailable"):
                await run()
        assert calls == []

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("limit", [1, 100])
@pytest.mark.parametrize("active", [None, True])
async def test_equal_time_keyset_traversal_and_no_lookahead_decode(
    persona_metadata_runtime: Any, monkeypatch: Any, limit: int, active: bool | None
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    count = 101 if limit == 100 else 3
    subjects = [
        await _canonical_await(
            rt.factory,
            _accepted_profile(rt, subject=UUID(int=i + 1)),
        )
        for i in range(count)
    ]

    async def exercise() -> None:
        calls: list[UUID] = []
        original = ProfileCrypto.open_display_label

        def observe(self: Any, household: UUID, subject: UUID, version: int, blob: bytes) -> str:
            calls.append(subject)
            return original(self, household, subject, version, blob)

        monkeypatch.setattr(ProfileCrypto, "open_display_label", observe)
        cursor, found = None, []
        while True:
            page = await reader.profiles(
                rt.context,
                ProfileFilter(
                    profile_class=ProfileClass.ADULT, active=active, limit=limit, cursor=cursor
                ),
            )
            found.extend(p.profile_id for p in page.profiles)

            def mutate(tx: Any) -> None:
                tx.exec_driver_sql(
                    "UPDATE subjects SET updated_at=?,encrypted_display_label=? WHERE id=?",
                    (
                        utc_storage(auth._NOW + timedelta(days=1)),
                        rt.crypto.seal_display_label(rt.household, subjects[0], 1, "Changed 花"),
                        str(subjects[0]),
                    ),
                )

            await _canonical_sql(rt.factory, mutate, commit=True)
            cursor = page.next_cursor
            if cursor is None:
                break
        assert found == subjects == calls
        empty = await reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.GUEST))
        assert empty.profiles == () and empty.next_cursor is None

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    "mutation",
    [
        "owner_epoch",
        "profile_epoch",
        "session_epoch",
        "credential_revoked",
        "credential_rp",
        "credential_origin",
        "session_revoked",
        "expiry",
    ],
)
async def test_current_authority_before_metadata(
    persona_metadata_runtime: Any, mutation: str
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    async def exercise() -> None:
        statements = {
            "owner_epoch": ("UPDATE current_owner_authority SET owner_generation=2", ()),
            "profile_epoch": ("UPDATE subjects SET version=2 WHERE id=?", (str(rt.owner),)),
            "session_epoch": ("UPDATE admin_sessions SET session_version=2", ()),
            "credential_revoked": (
                "UPDATE webauthn_credentials SET revoked_at=?",
                (utc_storage(auth._NOW),),
            ),
            "credential_rp": ("UPDATE webauthn_credentials SET rp_id='other.invalid'", ()),
            "credential_origin": ("UPDATE webauthn_credentials SET origin='https://other.invalid'", ()),
            "session_revoked": ("UPDATE admin_sessions SET revoked_at=?", (utc_storage(auth._NOW),)),
        }
        if mutation == "expiry":
            rt.clock.advance(rt.context.principal.idle_expires_at - rt.clock.now())
            assert rt.clock.now() == rt.context.principal.idle_expires_at
        else:

            def mutate(tx: Any) -> None:
                tx.exec_driver_sql(*statements[mutation])

            await _canonical_sql(rt.factory, mutate, commit=True)
        rt.statements.clear()
        with pytest.raises(PermissionError):
            await reader.profile(rt.context, rt.owner)
        assert _metadata_sql(rt) == []

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_invalid_cursor_precedes_profile_query(
    persona_metadata_runtime: Any, monkeypatch: Any
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    base_reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    async def exercise() -> None:
        def seed_original_owner_label(tx: Any) -> None:
            tx.exec_driver_sql(
                "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                (
                    rt.crypto.seal_display_label(rt.household, rt.owner, 1, LABEL),
                    str(rt.owner),
                ),
            )

        # Restore the original runtime's valid owner fixture input before the
        # unfiltered cursor-producing read; no owner/generation/session change.
        await _canonical_sql(rt.factory, seed_original_owner_label, commit=True)
        await _accepted_profile(rt)
        first = await base_reader.profiles(rt.context, ProfileFilter(limit=1))
        assert first.next_cursor is not None

        def forbidden(*args: Any) -> None:
            pytest.fail("invalid cursor reached label decryption")

        monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
        rt.statements.clear()
        tampered = ("A" if first.next_cursor[0] != "A" else "B") + first.next_cursor[1:]
        for filters in (
            ProfileFilter(limit=2, cursor=first.next_cursor),
            ProfileFilter(cursor="x" * 96),
            ProfileFilter(limit=1, cursor=tampered),
        ):
            with pytest.raises(PermissionError, match="owner_profile_cursor_invalid"):
                await base_reader.profiles(rt.context, filters)
        assert _metadata_sql(rt) == []
        for profile_key in (
            replace(rt.keys.profile, root_key=bytes(reversed(range(32)))),
            replace(rt.keys.profile, key_id="another-profile-key"),
        ):
            reader = type(base_reader)(
                household_id=rt.household,
                async_uow_factory=rt.factory,
                clock=rt.clock,
                keys=replace(rt.keys, profile=profile_key),
                authority=rt.service,
            )
            with pytest.raises(PermissionError, match="owner_profile_cursor_invalid"):
                await reader.profiles(rt.context, ProfileFilter(limit=1, cursor=first.next_cursor))
        assert _metadata_sql(rt) == []
        alternate = OwnerRequestContext(
            principal=rt.context.principal.model_copy(update={"admin_session_id": uuid4()})
        )

        def seed_alternate_admin_session(tx: Any) -> None:
            principal = alternate.principal
            tx.exec_driver_sql(
                "INSERT OR IGNORE INTO admin_sessions "
                "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
                "session_version,access_mode,authenticated_at,idle_expires_at,"
                "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(principal.admin_session_id),
                    str(principal.household_id),
                    str(principal.subject_id),
                    None,
                    principal.owner_generation,
                    principal.profile_version,
                    principal.session_version,
                    principal.access_mode,
                    utc_storage(auth._NOW),
                    utc_storage(principal.idle_expires_at),
                    utc_storage(principal.absolute_expires_at),
                ),
            )

        # Preserve the original admin-session commit before the separately
        # committed credential-authority seed. Both precede the measured denial.
        await _canonical_sql(rt.factory, seed_alternate_admin_session, commit=True)
        now = rt.clock.now()
        async with owner_original(rt.factory) as original:
            credentials = await original.webauthn_credentials.list_active_for_subject_in_uow(
                rt.household, rt.owner, now=now
            )
            assert len(credentials) == 1
            credential = credentials[0]
            assert credential.capability == "owner_admin"
            assert credential.owner_generation == alternate.principal.owner_generation
            assert credential.profile_version == alternate.principal.profile_version

            def seed_alternate_credential_authority(tx: Any) -> None:
                tx.exec_driver_sql(
                    "INSERT INTO webauthn_session_authorities "
                    "(admin_session_id,credential_id,credential_version,created_at) "
                    "VALUES (?,?,?,?)",
                    (
                        str(alternate.principal.admin_session_id),
                        str(credential.id),
                        credential.credential_version,
                        utc_storage(auth._NOW),
                    ),
                )

            await original.run_sync(seed_alternate_credential_authority)
            assert await rt.service.require_current_in_uow(original, alternate, now) is alternate
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        rt.statements.clear()
        with pytest.raises(PermissionError, match="owner_profile_cursor_invalid"):
            await base_reader.profiles(alternate, ProfileFilter(limit=1, cursor=first.next_cursor))
        assert _metadata_sql(rt) == []

    await _canonical_await(rt.factory, exercise())
```

## 4. Preservation map and explicit setup differences

| Original obligation | Exact proposed preservation |
| --- | --- |
| Two revoked cases; maximal UUID; active zero; optional `auth._NOW` revocation | Original parameters/ID/field expressions retained in `_accepted_profile` call. All three real detail/page/active-false calls retain `owner_metadata_policy_unavailable` and zero-decoder-call assertion. |
| Four `(limit, active)` combinations; 3 or 101 fixed increasing UUIDs, equal creation times | Original decorators and `count` expression remain; top-level awaited list comprehension settles one canonical worker per ID `UUID(int=i + 1)` in order, each still committing its own original. Pagination starts only after every seed worker settles. Full legacy seed SQL/defaults/`auth._NOW` timestamps retained. |
| Decoder delegation; first-subject mutation after every page including last | Observer still records then invokes the original decoder. Same update SQL, +one-day **updated** timestamp, valid encrypted `"Changed 花"` label and exact first ID; commit precedes reading `next_cursor`. No creation-time mutation or batched/collapsed pages. |
| Complete traversal and empty guest page | Literal `found == subjects == calls`; literal empty profiles and `next_cursor is None`; same ADULT/GUEST filters. Owner remains excluded from ADULT traversal. |
| Eight original authority changes | Parameter order and complete seven-entry SQL/parameter dictionary are unchanged. Canonical commits replace raw `engine.begin` only; statement buffer is cleared after committed mutation. Broad original `PermissionError` and no-metadata-SQL oracle retained. |
| Exact expiry boundary | Actual accepted `FakeClock.advance(idle_expires_at - now())`, then explicit equality to that boundary. Never assign the inert `.current` attribute, add epsilon, replace the clock or change the expiry predicate. |
| Real initial cursor with valid original owner label | Restore only the owner's encrypted `LABEL` using the same household/owner/version before the adult seed and unfiltered read. This preserves the legacy fixture input; no owner identity/authority/qualification is altered. |
| Cursor limit/length/authentication failures | Same original three filters, tampered first character, 96-character cursor, exact `owner_profile_cursor_invalid` and forbidden label decoder. Both altered key material and key ID remain real reader instances; base reader is kept separately for the final alternate-session request. |
| Different valid current session cannot use old cursor | Same principal model copy changing only a newly generated admin session ID. Preserve the exact legacy admin-session INSERT OR IGNORE SQL and its separate commit. Replace only the legacy hardcoded credential UUID/version with the actual owned active credential/version in the second committed original. Actual authority precheck must succeed there; no FK/session denial may masquerade as cursor rejection. |
| Three measured no-metadata-SQL assertions in cursor test | All three retained in the same positions: after malformed/filter cursors, after changed keys, and after alternate-current-session denial. Alternate setup/positive precheck complete before the final `statements.clear()`. |
| Original lifetime/worker discipline | One tracked read/mutation exercise per case; only the keyset's 3/101 initial profile seeds use separately awaited canonical workers before that exercise. Helper invokes `_canonical_sql`, never `_canonical_await`; no nested worker. No raw-engine transactions. Existing fixture alone removes its observer and performs native/factory cleanup. SQL callbacks return `None`; seed workers return only their UUID, never cursor/Row/transaction. |

The accepted `identity_base` fixture has the original one owner/one active canonical credential and the metadata fixture's single synthetic current session; this batch does not acquire recovery qualification or create additional family members through writers. The original global authority-mutation SQL therefore remains in the isolated fixture scope. The cursor test creates its second explicitly synthetic session only in its own case; neither changes a genuine recovery session.

The two extra positive alternate-session checks (actual owned credential linkage and actual `require_current_in_uow`) establish setup reachability of the original cursor-denial oracle. They do not invent passkey issuance or a successful action grant. The original two setup commits remain two commits, followed by the original final reader window. ROOT separately verified the accepted fixture's actual NOW chain equals `auth._NOW` (2026-09-05 12:00 UTC; source check `075c31`), so the original timestamp expressions require no correction.

### Explicit successor delta

This supersedes proposal pin `61a0d8cf10bb1133c05b49125890d3ec28b9d03866c71a470cab391a70d9d8dd` with ROOT's chosen scheduling-only adjustment. The `_accepted_profile` implementation and contract are unchanged. Move only the keyset `count`/`subjects` setup out of its exercise; wrap each profile coroutine in its own sequential `_canonical_await` before starting the pagination exercise. All 3/101 distinct transactions and commits remain; no bulk insert/transaction, timeout increase, clock change or concurrent seed task is introduced. Other single-profile tests still call the same helper inside their own exercise. The single pagination exercise now contains only the original page reads, per-page committed updates, decoder observations and assertions.

## 5. Exact finite selection and source-only verification plan

```text
tests/integration/storage/test_owner_metadata_views.py::test_inactive_detail_and_page_lookahead_fail_before_decode
tests/integration/storage/test_owner_metadata_views.py::test_equal_time_keyset_traversal_and_no_lookahead_decode
tests/integration/storage/test_owner_metadata_views.py::test_current_authority_before_metadata
tests/integration/storage/test_owner_metadata_views.py::test_invalid_cursor_precedes_profile_query
```

These four selectors expand to exactly **2 + 4 + 8 + 1 = 15 original cases**, with no new behavioral matrix. Every definition additionally has the one accepted `identity_base` parameter. Explicit original parameter sets: `revoked=[False, True]`; `limit=[1, 100]` and `active=[None, True]`; eight mutation strings shown in the complete code. Do not substitute whole-module selection, drop limit100, or count the new fixture parameter as extra cases.

Before application ROOT should independently review the complete seed SQL/defaults, lexical references, exact decoder delegation, unchanged authority mutation dictionary, base-versus-changed-reader distinction, owner LABEL restoration, alternate-session positive precheck and ordered commit/read windows. Preserve a whole-file baseline and reconstruct only the stated imports/helper/four replacements; transaction singleton and every other definition remain unchanged. Any formatter successor must be separately explained.

ROOT then runs accepted selected tests under the existing bounded supervisor; actual timings and original cleanup remain unverified here. The 101 separately committed seeds are not placed under one canonical-worker deadline: each seed's worker settles before the next, then the pagination-only worker begins. Every existing worker bound remains unchanged. Do not run unsafe legacy fixture paths to manufacture a RED, batch transactions or alter timeouts to conceal a failure. If real tests expose an API/timing failure, retain and diagnose that result before changing source. A later scoped regression may reuse the frozen prior metadata21 list plus these four disjoint selectors (15 selectors/36 cases); only actual terminal evidence supports such a result.

This migration reduces legacy async fixture consumers by four definitions/15 cases, not the named full-builder count, and does not retire the legacy helpers. `_metadata_sql` remains its original SQL-text subset check, not a universal payload privacy guarantee. No search handoff, Gate B/lineage choice, installed/home/VPN or production-policy change is authorized or needed.

Author performed source/hash reads and this Markdown write only. No Python/import/runtime/native/Git/network/source edit or cleanup. No test result is claimed.
