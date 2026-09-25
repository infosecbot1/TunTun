# Metadata profile-tail boundaries: two definitions / four cases

Source-only proposal; ROOT alone edits/runs Python. Replace only the two complete definitions below in `tests/integration/storage/test_owner_metadata_views.py`. No import, helper, shared-fixture, production or native-lifetime change belongs to this follow-up.

## Baseline and prerequisite

Read source SHA-256: **`eb0dd82349d06e5e0b2c5d39b94f66829600e78c175fcc6d2b242e113e897da0`**. At that source the targets begin at lines 1017 and 1204. ROOT's preceding auth15 migration is independent and will shift those line numbers; locate these replacements by their exact names/decorators and verify their original bodies remained unchanged after that application.

This proposal depends on the auth15 slice's `_accepted_profile` and imports in `.superpowers/sdd/metadata-auth-pagination-proposal.md`, pin `6a48794dbddacf534793357613eb7ffc35e02b2d2e086193d7c8881c1072f79d`. Do **not** duplicate or amend that helper here. Its contract is `_canonical_sql`-only: call it from an already tracked worker; it preserves exact extended-profile defaults/SQL/IDs/timestamps and commits before returning the UUID. It never calls `_canonical_await`. The proposed use below is one single-profile call inside the caller's sole exercise, with no nested worker.

Existing `persona_metadata_runtime` (`test_owner_consent_views.py`, pin `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`) supplies the same accepted factory, actual current-authority service, keys/clock/context and SQL statement observer. Its synthetic persisted session is validated against the actual fixture credential; no new passkey, family qualification or owner authority is invented. Both targets select only `identity_base`.

## 1. Complete wrong-input replacement

Replace the whole existing `test_wrong_household_and_exact_input_fail_before_source`, stopping before `test_scoped_cross_household_rows_are_unavailable`.

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_wrong_household_and_exact_input_fail_before_source(
    persona_metadata_runtime: Any,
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
        wrong = OwnerRequestContext(
            principal=rt.context.principal.model_copy(update={"household_id": uuid4()})
        )
        rt.statements.clear()
        for context, identifier in (
            (wrong, rt.owner),
            (rt.context, str(rt.owner)),
            (object(), rt.owner),
        ):
            with pytest.raises((PermissionError, TypeError)):
                await reader.profile(context, identifier)
        for filters in (
            object(),
            ProfileFilter.model_construct(limit=True),
            ProfileFilter.model_construct(active=1),
        ):
            with pytest.raises((TypeError, ValueError)):
                await reader.profiles(rt.context, filters)
        assert rt.statements == []

    await _canonical_await(rt.factory, exercise())
```

All six input tuples/filter values, both original allowed exception tuples, their ordering and the **strong whole statement-buffer equality** remain verbatim except `rt.reader` → the same real reader instance. Do not replace the last assertion with `_metadata_sql(rt) == []`. No profile seed, canonical SQL original or authority mutation is added. The reader checks context/identifier/filter shape before opening its UoW; `_canonical_await` only tracks the exercise and does not itself execute SQL. Fixture setup completes before the original statement-clear/read window.

## 2. Complete corrupt-lookahead replacement

Replace the existing `mutation` decorator and complete `test_invalid_lookahead_shape_precedes_every_label_decode`, stopping before `test_unexpected_adult_expiry_and_template_creation_after_approval_fail`.

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("mutation", ["label_bounds", "version_type", "noncanonical_uuid"])
async def test_invalid_lookahead_shape_precedes_every_label_decode(
    persona_metadata_runtime: Any, monkeypatch: Any, mutation: str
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
        subject = await _accepted_profile(rt, subject=UUID("ffffffff-ffff-4fff-8fff-ffffffffffff"))

        def mutate(tx: Any) -> None:
            changes = {
                "label_bounds": (
                    "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                    (b"x", str(subject)),
                ),
                "version_type": ("UPDATE subjects SET version=1.5 WHERE id=?", (str(subject),)),
                "noncanonical_uuid": (
                    "UPDATE subjects SET id=? WHERE id=?",
                    (str(subject).upper(), str(subject)),
                ),
            }
            tx.exec_driver_sql(*changes[mutation])

        await _canonical_sql(rt.factory, mutate, commit=True)

        def forbidden(*args: Any) -> None:
            pytest.fail("corrupt lookahead allowed label decoding")

        monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.profiles(rt.context, ProfileFilter(limit=1))

    await _canonical_await(rt.factory, exercise())
```

## Preservation and custody map

| Original | Proposed preservation |
| --- | --- |
| Wrong-input singleton | Same six invalid inputs, order, exact exception tuples and `rt.statements == []`; no source query may be hidden by narrowing the observation. |
| Three lookahead cases | Same ordered `label_bounds`, `version_type`, `noncanonical_uuid` parameter list; no extra case or replacement denial. |
| Exact seeded ID | Literal `UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")` unchanged. Shared accepted helper retains adult class, active/gen/version, original LABEL encryption, creation/update time and remaining original SQL fields. |
| Profile seed before mutation | `_accepted_profile` commits its original, then mutation gets its own committed canonical original. This retains the old two committed transactions and their ordering, not one collapsed final state. |
| Complete corruption dictionary/SQL | Verbatim byte `b"x"`, real-valued version `1.5`, uppercase UUID text and every SQL string/parameter expression. SQL callback returns `None`, not a cursor or Row. |
| Decoder tripwire | Original `pytest.fail("corrupt lookahead allowed label decoding")` callback and class monkeypatch, installed only after committed corruption, before the real page read. |
| Exact read and denial | Same `ProfileFilter(limit=1)` and `PermissionError` match `owner_metadata_unavailable`, through the actual metadata reader/current authority. |
| Lifetime | One `_canonical_await` exercise per test; helper/explicit mutation use `_canonical_sql` inside it, with no nested worker. Fixture alone owns SQL observation and native/factory cleanup. No raw engine transaction, independent factory or local closer. |

The accepted owner retains owner class, generation/version, active state and common original creation time. Its UUID and the old owner UUID both sort before the exact high lookahead ID, including its uppercase corruption. `select_profiles` fetches `limit + 1`, validates every row before returning snapshots, and only then can the reader decode returned labels (`owner_metadata_snapshots.py:155–210`; `owner_metadata_views.py:185–215`). Thus this remains the invalid-lookahead-before-**any**-decode test. Do not change the owner identity/class/timestamps to force the result.

Unlike the successful initial cursor read in auth15, this test forbids every label decode and never observes the valid owner's label text. An extra owner LABEL update is unnecessary; the added adult's original LABEL is already preserved by `_accepted_profile`. Any unexpected owner/subject label decode still triggers the same original failure callback.

The actual reader constructor is repeated exactly as existing accepted migrations use it; it neither opens an original nor registers a facade. Existing fixture setup is finished before either measured exercise. No new wrapper authority or grant is used. No changes to the legacy `runtime`, `_profile` or other consumers are justified by this follow-up.

## Exact finite selectors and handoff

```text
tests/integration/storage/test_owner_metadata_views.py::test_wrong_household_and_exact_input_fail_before_source
tests/integration/storage/test_owner_metadata_views.py::test_invalid_lookahead_shape_precedes_every_label_decode
```

Source expansion: **1 + 3 = four original cases**, each with the one accepted `identity_base` parameter. Preserve both definition bodies against the pre-auth15 baseline when applying on auth15's successor; take that actual post-auth15 whole-file pin before ROOT edits. Other definitions and the existing transaction-order singleton must remain unchanged. No new helper/import delta is part of this proposal.

ROOT's first runtime check, after independent review and prerequisite application, is only these accepted selectors under the existing bounded supervisor. Do not run the old native fixture to manufacture a RED or select the whole legacy module. Runtime behavior/cleanup remains unverified here; any genuine failure must be retained and diagnosed without changing the exact predicates. This is preparation only and no final aggregate count is claimed.

Source reads/JavaScript comparison and this Markdown write only; no Python/import/runtime/native/Git/network/source edit or cleanup. Full enrollment-history, controlled-search/Gate B and home/Phase 1 work remains separate and outstanding.
