# Four stored metadata classes: exact bounded proposal

Source-only proposal for one existing definition / four cases. ROOT must not apply during its current final verification batch. No Python/source implementation, import, runtime, native operation or Git write was performed by this author.

## Feasibility and the one necessary seed detail

The existing accepted `persona_metadata_runtime` alias and unchanged `consent_support._profile` support this migration without a new fixture or production change. The original owner, adult, K2 and N1 branches and single equality assertion can remain intact.

There is one concrete difference that bare fixture substitution would hide: the accepted owner starts with encrypted `Synthetic recovery owner`, whereas the original legacy runtime explicitly seals `LABEL` (`Asha 花 é 🌻`) for its owner before every test. Preserve the legacy runtime's exact label UPDATE through existing canonical setup, using the accepted household/owner IDs and the same version-1 crypto. Do not replace the owner, change its class/version/generation, edit its session, or call a production profile writer. This is the original fixture-data setup, not authority or qualification fabrication.

The label setup must complete before non-owner profile seeding. The existing profile helper runs its own tracked worker; invoke it outside another canonical worker. The final reader then runs in its own bounded canonical worker. These are sequential operations under the same accepted factory and sole fixture lifetime, not extra native owners or untracked tasks.

## Pins and exact replacement boundary

- `tests/integration/storage/test_owner_metadata_views.py`: `5f7a7fe59e1c857132a8e1148ab5b07ec0186d99d880e09bd4f023b016b8c9d3`.
- `tests/integration/storage/test_owner_consent_views.py`: `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`.
- `tests/owner_lockout_support.py`: `36a20b9eafd9ed23ba1d3be7624cd6ed7e742bf94ee843c08ed39c405cbb9d6f`.

Replace only the decorated `test_every_stored_class` definition, from `@pytest.mark.parametrize("profile_class", ["owner", "adult", "k2", "n1"])` up to the separating blank lines before the next `@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)` belonging to `test_unreadable_detail_is_unavailable`. Keep all other source bytes, especially the frozen unreadable-detail and child-schedule definitions. No import/plugin/helper/fixture changes are proposed.

## Complete decorated replacement

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("profile_class", ["owner", "adult", "k2", "n1"])
async def test_every_stored_class(
    persona_metadata_runtime: Any,
    profile_class: str,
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
        # Preserve the original runtime's owner-label fixture input only.
        # Owner identity, generations, session and qualification are unchanged.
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
    # The reused seed helper owns its canonical worker; do not nest it.
    # These are existing repository fixture profiles, not family creation grants.
    subject = (
        rt.owner
        if profile_class == "owner"
        else await consent_support._profile(rt, profile_class)
    )
    result = await _canonical_await(rt.factory, reader.profile(rt.context, subject))
    assert result.profile_class.value == profile_class
```

## Preservation and actual dependencies

All four parameter values/order and the complete original assertion `assert result.profile_class.value == profile_class` are unchanged. Owner reads still use the actual current owner's ID; the other branches create exactly one corresponding profile with a new UUID. No extra owner profile is inserted.

The unchanged accepted seed sets adult guardian to None/generation 0; K2/N1 guardian to the real accepted owner/generation 1. It retains original class, encrypted version-1 Unicode label, absent traits/reminder/revocation, empty current consent IDs, active/authority/version 1 and original start-clock timestamps. `identity_base` supplies the actual unqualified owner, active credential and unchanged generation/profile version 1. Owner IDs are intentionally mapped to that accepted fixture, not copied as authority from an unrelated seeded household.

The existing accepted metadata fixture provides the real production owner authority over its explicitly synthetic persisted session/credential link. Neither this test nor its reused seed claims WebAuthn issuance, genuine action grants, consented child creation or family qualification. The owner-label update changes no authority field and no qualification record; it merely restores the same decryptable profile input the old runtime supplied.

`SqlOwnerMetadataReader` construction is no-I/O/no-registration and accepts the exact factory, keys, clock and authority provided. Its `profile` path still validates current persisted authority, performs the real scoped SQL projection, decrypts/validates the original label, and returns the actual `ProfileView`. No fake DTO or family-denial substitute is introduced. Its originals are allocated/closed inside the tracked reader worker.

The canonical setup callback returns None, not a live SQL result. Each setup/seed/read worker completes before the next begins. The fixture alone handles factory shutdown, native closure, engine disposal, path cleanup and its SQL observer. No `rt.engine`, `aclose`, new engine/factory/scope, scope fallback or shared fixture edit appears.

Existing module imports and `persona_metadata_runtime = consent_support.metadata_runtime`, support plugin and asyncio marker already provide every dependency other than the function-local `_canonical_sql` import. The historical alias name is reused rather than adding a new fixture solely for naming.

## ROOT-only finite handoff

After the current final batch is terminal, ROOT may independently review this exact proposal, preserve the full target baseline and apply only this definition. Reconstruct the full file from that baseline plus this replacement; all other definitions/prefix/suffix must remain exact. Record any formatter-only successor explicitly.

Only this existing selector is in scope, under the existing approved 180-second supervisor, ROOT's native-alone/memory-floor/no-bytecode/no-cache controls and fresh unique evidence record:

```text
tests/integration/storage/test_owner_metadata_views.py::test_every_stored_class
```

It denotes four cases, not a whole metadata-module run. Do not execute the legacy runtime to manufacture RED, expand into detail/no-write/keyset tests, or weaken class/reader assertions to obtain green. Preserve any authentic failure and verify terminal fixture cleanup. This proposal removes one legacy-runtime consumer, not the shared runtime or a full identity-builder expression. No static/native pass or broader delivery completion is claimed.
