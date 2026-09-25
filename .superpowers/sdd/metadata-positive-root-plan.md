# Positive metadata reads Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development. ROOT alone edits Python and runs Python/import/static/pytest/native commands. Independent agents review source and author Markdown only.

**Goal:** Restore three existing positive metadata definitions/six cases under accepted same-owner custody, retaining exact profile classes, Unicode, original times, real SQL shape, and read-only behavior.
**Architecture:** Reuse persona_metadata_runtime, unchanged consent profile helper and real SqlOwnerMetadataReader. Existing canonical setup completes before any measured read. Only three decorated test definitions change; no production/shared-fixture/helper/import edit.
**Tech Stack:** Existing pytest, SQLCipher, real profile encryption, persisted owner authority and canonical owned originals.

## Global constraints

Previous goalturn PROGRESS:127 selected cases closed with audit394eac. Current linked feature worktree confirmed0ee5fa/2500dd, no submodule; dirty/untracked work preserved.
ROOT-only existing.venv,180-second process-group supervisor,512MiB free-space floor,max2 groups,native alone,no bytecode/pytest cache; scratch /private/tmp/tuntun-positive-metadata.pLoLZG.
No Gitwrites/install/network/listener/installedDB/credentials/nativeauth/VPN/robot/new nativeowner/reopen/transfer/manual cleanup/quarantine clearing.
Only exact named test selections, never entire legacy module. All previous ROOT runtime handles terminal before work.
Baseline5f7a7fe5/46294chars and dependencies freshly match0ee5fa, fullbeforeimage saved.
Standing user approval covers small internal test-resource changes; no new product/privacy/authority policy. No visual or missing product choice applies.
Existing original assertions/tests are the specification. Already accepted custody/helpers are reused. No production code/new behavior and no unsafe legacy native RED manufactured.

## Design choice and self-review

Selected: existing accepted fixture plus narrowly scoped original fixture-label setup and tracked real-reader workers. This preserves original inputs/oracles without another database owner.
Rejected: rewriting the entire shared legacy runtime/all helper callers at once exceeds this coherent positive-read slice. A new independent native fixture violates sole-custody constraints.
Original owner LABEL is restored before detail measurement and before class-specific seeds; decomposed adult label is installed before either read, with its extra setup transaction explicit. Never move statements.clear after the read or normalize e+combining accent. Never nest the existing profile helper worker.
Spec has no placeholders/contradictions: three exact replacements below supply all needed identifiers via existing imports or localcanonicalSQL imports. Classproposal reviewc65321 and detailproposal review666da4 ACCEPT before their respective applications.

## Finite steps

- [x] Inspect currentstate/originals/dependencies and preserve complete baseline.
- [x] Independent stored-class proposal reviewc65321 ACCEPT.
- [x] Exact classonly reconstruction4c8e04; focused4 dde0df exit0/4.01s includingteardown.
- [x] Independent detailproposal review666da4 ACCEPT before application.
- [x] Exact3definition reconstruction4c6a1d; focused6 6c116a exit0/4.89s includingteardown.
- [x] Fullfile978525/AST30f101, Ruff8a42fd/formatd5723c pass; sole layoutsuccessor recorded.
- [x] Independent appliedsource review ACCEPT; exactfullfile83e113b7.
- [x] Proportional final20cases/10selectors terminal247353 exit0/25.02s; no focusedoverlap added.
- [x] Fresh39pins/inventory match; independent executionaudit ROOT-read25a081 ACCEPT; all four durablecheckpoints updated. Fullgoal/Phase1/home remainincomplete.

Exact positive selectors:
tests/integration/storage/test_owner_metadata_views.py::test_detail_exact_unicode_times_and_no_writes
tests/integration/storage/test_owner_metadata_views.py::test_every_stored_class
tests/integration/storage/test_owner_metadata_views.py::test_exact_decomposed_unicode_label_is_preserved

Commands use existing boundedBase supervisor + .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp=<unique scratch child> <exactselectors>. Tests report1+4+1cases, no fullmodule. Poll actual live handles untilterminal; never relaunch on observationtimeout. No commits per standing noGitwrites constraint.

### Verification scope refinement

The initial plan proposed rerunning all127priorcases for a133total. Inspection confirms only three test definitions change, with no production, shared fixture, seed helper, import, plugin or other test edit. The final scope therefore targets their actual metadata/authority/crypto/canonical-worker dependencies and alreadyaccepted neighboring integrations, rather than repeating unrelated enrollment/ingress/suppression/action groups. Wholefile/AST preservation and all39previous source pins are revalidated. The prior127 result remains historical evidence at its recorded source state, not a new current133claim. This ordinary verification choice preserves the fullgoal and remainingintegration requirements; it does not retire any unselected acceptance obligation.

## Complete class replacement and requirements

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


## Complete detail replacements and requirements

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
