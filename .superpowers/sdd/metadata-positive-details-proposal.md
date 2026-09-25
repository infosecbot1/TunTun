# Positive metadata detail and exact Unicode: complete proposal

Source-only proposal for exactly two existing singleton definitions. Together with the separately reviewed `metadata-stored-class-proposal.md`, these form one coherent positive-read batch: three definitions / six cases (1 + 4 + 1). ROOT alone edits Python and runs any import/static/test/native command. Do not apply during the current final regression batch.

## Original source and exact boundaries

Fresh target `tests/integration/storage/test_owner_metadata_views.py` SHA-256: `5f7a7fe59e1c857132a8e1148ab5b07ec0186d99d880e09bd4f023b016b8c9d3`.

Dependencies: consent support `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`; lockout support `36a20b9eafd9ed23ba1d3be7624cd6ed7e742bf94ee843c08ed39c405cbb9d6f`; actual owner metadata reader `d5b51576b3aad44e3e1873ba0b63eb3d15d6299463564ee185e6f0d0ac9af300`. Stored-class companion proposal: `eb0339684e90970178b4edc44c8259230f50908c45102512fdfa00ce4d5d7ab4`.

Read both original tests completely, the old runtime/profile helper, accepted metadata runtime/profile helper, SQL-observer helper and actual reader profile/list methods before drafting. No current API or required-oracle blocker found.

Replace only:

1. `test_detail_exact_unicode_times_and_no_writes`, ending before the original `profile_class` decorator on `test_every_stored_class`.
2. `test_exact_decomposed_unicode_label_is_preserved`, ending before the existing `lockout_case` decorator on `test_genuine_persona_replace_and_clear_preserve_current_version_label`.

Keep separating whitespace and all other bytes unchanged, except the separately authorized stored-class definition if ROOT applies the six-case batch together. No shared fixture/helper/import/plugin changes. Frozen unreadable-detail, persona and child-schedule definitions are untouched.

## 1. Exact detail, original times, SQL shape and no writes

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_detail_exact_unicode_times_and_no_writes(
    persona_metadata_runtime: Any,
) -> None:
    from tests.owner_lockout_support import _canonical_sql

    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    def seed_original_owner_label(tx: Any) -> None:
        # Original runtime fixture input, completed before the measured read.
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                rt.crypto.seal_display_label(rt.household, rt.owner, 1, LABEL),
                str(rt.owner),
            ),
        )

    await _canonical_await(
        rt.factory,
        _canonical_sql(rt.factory, seed_original_owner_label, commit=True),
    )

    async def exercise() -> None:
        rt.statements.clear()
        value = await reader.profile(rt.context, rt.owner)
        assert value.display_label == LABEL
        assert value.created_at == value.updated_at == auth._NOW
        assert value.consent_health == "unavailable"
        assert value.profile_id == rt.owner and value.active is True
        assert not any(
            s.lstrip().upper().startswith(("UPDATE", "INSERT", "DELETE", "COMMIT"))
            for s in rt.statements
        )
        sql = _metadata_sql(rt)
        assert len(sql) == 1
        assert "WHERE household_id=? AND id=?" in sql[0]
        assert "persona" not in sql[0] and "consent" not in sql[0]

    await _canonical_await(rt.factory, exercise())
```

All eight original assertions are retained verbatim. The original legacy runtime changed its owner's label before exposing the runtime; the accepted base owner has a different valid encrypted label. The proposed exact same label-column SQL and version-1 encryption restore that original fixture input using the accepted owner identity, without updating timestamps, version, generation, current owner authority, session or qualification.

That setup commit and its canonical worker finish **before** the measured worker begins. `rt.statements.clear()` remains immediately before the real profile read; nothing clears or filters the observer afterward. The original UPDATE/INSERT/DELETE/COMMIT detection remains exactly the same, and `_metadata_sql` is unchanged. Reader construction adds no original, SQL or facade registration. The read uses the actual observed engine/factory and actual production authority; its real rollback and release complete before assertions. No synthetic empty statement list or mocked projection is used.

The accepted owner row has original `auth._NOW` creation/update timestamps, because fixture `NOW` and passkey support `_NOW` are both 2026-09-05 12:00 UTC. No clock advance or timestamp rewrite is proposed. Keep the literal original equality against `auth._NOW`, not a weakened equality to a newly selected timestamp.

## 2. Exact decomposed Unicode in detail and list

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_exact_decomposed_unicode_label_is_preserved(
    persona_metadata_runtime: Any,
) -> None:
    from tests.owner_lockout_support import _canonical_sql

    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    label = "Asha 花 e\u0301 🌻"
    # Existing adult fixture seed owns its tracked worker; keep it outside reads.
    subject = await consent_support._profile(rt)

    def seed_original_decomposed_label(tx: Any) -> None:
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                rt.crypto.seal_display_label(rt.household, subject, 1, label),
                str(subject),
            ),
        )

    await _canonical_await(
        rt.factory,
        _canonical_sql(rt.factory, seed_original_decomposed_label, commit=True),
    )

    async def exercise() -> None:
        assert (await reader.profile(rt.context, subject)).display_label == label
        page = await reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT))
        assert page.profiles[0].display_label == label

    await _canonical_await(rt.factory, exercise())
```

The exact string remains `Asha 花 e\u0301 🌻`: letter e followed by combining acute accent, not the composed `é` in the default seed. Neither normalization nor approximate string comparison is allowed. Both original assertion predicates and their detail-then-list order remain; the list retains the exact ADULT filter and first-profile assertion. The accepted base has an owner only; the helper creates the single adult, so the original first-item condition is preserved.

The unchanged accepted profile helper has no label parameter. Rather than edit it or copy its full profile insertion, the proposed local setup replaces only the new adult's label using the original household/subject/version-1 encryption inputs before either real read. This adds one explicit setup transaction compared with the original one-step seed, but preserves every profile field, timestamp, class, original read input and oracle; no reader observes the helper's intermediate composed label. The original test has no setup SQL-count/no-write assertion. No profile service mutation, version bump, audit event or family authority is substituted for this explicit fixture data.

The helper's worker finishes first; the label-update worker finishes next; the measured detail/list worker runs last. These are sequential same-factory workers, not nested `_canonical_await` calls. Explicit SQL callbacks return None; no Row/Result/iterator escapes. Both actual reader originals perform their original authorization/projection/rollback behavior, and fixture cleanup remains sole owner.

## Shared boundaries and ROOT-only verification

Existing module imports/async marking/plugin and `persona_metadata_runtime = consent_support.metadata_runtime` already provide all referenced dependencies except each function-local `_canonical_sql` import. No new fixture or helper is needed. The reused actual authority validates the fixture's explicitly synthetic persisted session and credential; these tests claim neither passkey issuance, recovery qualification nor child/profile creation grants. Both new setup operations change encrypted display-label data only, never authorization state.

After independent review and the current verification batch's terminal completion, ROOT may preserve the full baseline and apply these two definitions plus the separate stored-class replacement. Reconstruct the entire file with exactly those three target substitutions. All 25 other top-level declarations (23 functions plus two classes), module prefix and other source spans must remain unchanged. If applying only these two first, preserve all 26 other declarations instead. Document any strictly mechanical formatting successor.

Run exactly this six-case positive batch, using the existing approved 180-second supervisor, ROOT's native-alone/memory-floor/no-bytecode/no-cache rules and fresh unique evidence records:

```text
tests/integration/storage/test_owner_metadata_views.py::test_detail_exact_unicode_times_and_no_writes
tests/integration/storage/test_owner_metadata_views.py::test_every_stored_class
tests/integration/storage/test_owner_metadata_views.py::test_exact_decomposed_unicode_label_is_preserved
```

No full legacy module, HTTP/installed/robot operation or additional matrix is authorized. Keep every original no-write/query/count/Unicode assertion; report a genuine failure instead of moving the measurement clear after the read or rewriting expected values. Existing tests and accepted helpers supply the test-first basis; do not run the legacy native owner to manufacture a RED. ROOT must verify actual terminal cleanup and later choose nonoverlapping regression accounting. This proposal claims no pass, completion percentage or full delivery result.
