# Unreadable metadata detail Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development; ROOT alone edits Python and executes Python/import/static/pytest/native work, agents source-only review/Markdown.

**Goal:** Migrate the one existing unreadable-detail definition/five cases without weakening exact metadata-denial behavior.
**Architecture:** Reuse accepted persona_metadata_runtime alias, exact existing consent profile helper and real metadata reader. Seed in its own completed worker; commit original mutations inside canonical SQL and invoke real reader in one tracked exercise.
**Tech Stack:** Existing pytest/SQLCipher, real owner authority, crypto and metadata decoding.

## Global constraints

Same accepted existing linked feature worktree and180s process-group supervisor,512MiBfloor,max2groups,nativealone,no-bytecode/cache; scratch /private/tmp/tuntun-direct-passkey.qeTH2J.
No Gitwrites/install/network/listener/installedDB/credentials/nativeauth/VPN/robot/newowner/reopen/transfer/manualcleanup/quarantineclear. No production/sharedfixture/helper/import edits.
Directreader5 focusedcases passed but final regression still pending. Metadata baseline2565d865 matches prior final116; preserve all other definitions and exact previous child-schedule singleton.
ROOT fullyread exactproposal d132a8 and actual original/helper; independent review accepted. No major policy decision; small internal test lifetime change under standing approval. Existing behavioral test is reused; do not run obsolete nativeowner to manufacture RED.

## Checklist

- [x] Full original/proposal/real dependencies and independent review; baseline beforeimage.
- [x] Apply exact decorated singleton only; f18b96 fullreconstruction.
- [x] Focus b39666 fivecases including teardown; Ruffa83b0c/formatf02b27/AST49f625 pass.
- [x] Independent applied review ACCEPT, completefile5f7a7fe5 exact.
- [x] Final combined regression main117+enrollment5/3/2 =127distinctcases, all exit0. No preliminary overlap added;39pinsc7003a match.
- [x] Fresh39pinsc7003a match; independent finalaudit394eac ACCEPT; allfour checkpoints updated. Fullgoal ACTIVE/incomplete.

Exact native selector:
tests/integration/storage/test_owner_metadata_views.py::test_unreadable_detail_is_unavailable
Run existing boundedBase + .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp=<unique scratch child> <exact definition>.
Do not weaken original PermissionError match or use fake auth/session success if actual tests fail.

## Complete implementation

# Unreadable metadata detail: exact five-case migration proposal

Source-only proposal. ROOT alone applies Python and runs imports/static checks/tests/native work. No implementation or execution was performed by this author.

## Scope and pins

Replace only the complete decorated definition `tests/integration/storage/test_owner_metadata_views.py::test_unreadable_detail_is_unavailable`. Preserve all other bytes, including existing helpers, legacy runtime, accepted persona/child-schedule tests, imports, plugin and fixture alias. One definition / five existing parameter cases; no new matrix and no full-builder-expression reduction claimed.

Fresh source pins:

- Target module: `2565d865887c0f5172c24f3940ae635cf64b973630f59b2cbfcc8613edc73f8c`.
- `tests/integration/storage/test_owner_consent_views.py`: `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`.
- `tests/owner_lockout_support.py`: `36a20b9eafd9ed23ba1d3be7624cd6ed7e742bf94ee843c08ed39c405cbb9d6f`.
- `tests/fixtures/owner_lockout_custody.py`: `8a268925bfef967a7727cdd7ecd91d3a16d27f44b39c19f38adb4e7e41993c24`.
- Actual metadata reader: `d5b51576b3aad44e3e1873ba0b63eb3d15d6299463564ee185e6f0d0ac9af300`.
- Actual metadata snapshots: `927f7f9da750bbf0392274b20e9d63024fefa663dc7ed5b9df4d37da2846be37`.

The exact replacement boundary starts at the original `@pytest.mark.parametrize("mutation", ["label", "version", "control", "time", "missing"])` and ends immediately before the next `@pytest.mark.parametrize("revoked", [False, True])` belonging to `test_inactive_detail_and_page_lookahead_fail_before_decode`. Keep the original separating blank lines.

## Complete decorated replacement

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("mutation", ["label", "version", "control", "time", "missing"])
async def test_unreadable_detail_is_unavailable(
    persona_metadata_runtime: Any,
    mutation: str,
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
    # Existing repository fixture seed, not a successful ProfileService.create.
    # This helper owns its canonical setup worker; do not nest it in exercise.
    subject = await consent_support._profile(rt)

    async def exercise() -> None:
        def mutate(tx: Any) -> None:
            if mutation == "label":
                tx.exec_driver_sql(
                    "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                    (b"x" * 28, str(subject)),
                )
            elif mutation == "version":
                tx.exec_driver_sql("UPDATE subjects SET version=2 WHERE id=?", (str(subject),))
            elif mutation == "control":
                tx.exec_driver_sql(
                    "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                    (
                        rt.crypto.seal_display_label(rt.household, subject, 1, "bad\nlabel"),
                        str(subject),
                    ),
                )
            elif mutation == "time":
                tx.exec_driver_sql(
                    "UPDATE subjects SET created_at='2026-02-31T12:00:00.000000Z' WHERE id=?",
                    (str(subject),),
                )

        # Preserve committed corruption before the independent real reader
        # original. The missing case retains an empty setup transaction and
        # requests another UUID without deleting or changing the seeded adult.
        await _canonical_sql(rt.factory, mutate, commit=True)
        requested_subject = uuid4() if mutation == "missing" else subject
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.profile(rt.context, requested_subject)

    await _canonical_await(rt.factory, exercise())
```

## Dependencies and semantic preservation

The module already supplies `Any`, `pytest`, `importlib`, `uuid4`, `MODULE`, `consent_support`, `_canonical_await`, `pytest_plugins=("tests.owner_lockout_support",)`, module-wide asyncio marking and `persona_metadata_runtime = consent_support.metadata_runtime`. The function-local `_canonical_sql` import is the only additional dependency reference; no module import/plugin/helper edit is required. The existing fixture alias is reused despite its historical persona-oriented name.

`metadata_runtime` already uses exact `identity_base` factory/services/clock, a separate explicitly synthetic persisted session linked to the real active base credential and the actual `ProductionOwnerPasskeyAuthService`. No fresh login, family recovery qualification or action grant is claimed. The target adult is distinct from the owner authority, so corrupting its label/version/time does not replace the intended metadata error with owner-auth denial. No family writer or family qualification guard is entered.

The existing accepted `_profile(rt)` performs the real repository insert and commits under its own tracked worker. It matches the original adult fixture fields: encrypted `Asha 花 é 🌻` label bound to household/subject/version 1, no guardian, guardian generation 0, absent traits/reminder/revocation, empty consent IDs, active/authority/version 1. Its accepted clock starts at original `auth._NOW` and is not advanced. The helper must stay before the later exercise to avoid nesting `_canonical_await` workers.

The complete original test has no standalone `assert` statements; its oracle is the exact `pytest.raises(PermissionError, match="owner_metadata_unavailable")` across five parameters. That clause and all parameter values/order are unchanged. The reader-presence assertion is retained from the old runtime's setup rather than replacing the oracle.

All four original UPDATE statements/parameters remain identical. In particular, `control` still uses actual valid encryption of `"bad\nlabel"`, `version` leaves the version-1 ciphertext unchanged, and `time` retains the exact impossible February date. Corruption commits before the real reader opens its independent original. Callback return is only None, so no Row, Result, deferred object or UUID crosses `run_sync`.

The original missing branch creates a new UUID inside an otherwise empty engine transaction. The replacement generates that unrelated requested UUID immediately after its empty committed canonical setup transaction. It is still generated exactly once after valid adult seeding and before the sole tested read, is not inserted or used by another operation, and leaves the seeded adult intact. Moving this pure ID selection across the no-op setup boundary avoids a cross-worker mutable result without changing any durable state, SQL, authority, clock or original error predicate. It is not a profile deletion substitute.

Actual metadata construction is metadata-only: it neither registers a facade nor allocates an original. The reader continues to run real current-authority validation and actual scoped selection/decryption/snapshot conversion. Its existing error mapping—not a test fake—must produce the preserved error. Setup session/profile workers and the single exercise all use the same fixture factory; the accepted fixture alone owns close/disposal/path cleanup. The fixture's existing observer remains untouched.

## ROOT-only application and exact native selection

1. Preserve the complete target baseline and get independent source review of this replacement. Do not execute the legacy runtime to manufacture a RED; this is an existing behavioral test using already accepted custody helpers, not new production behavior.
2. Apply only the decorated definition. Any formatter-only successor must be documented and compared. Reconstruct the entire file from the preserved baseline plus this one replacement; all other definitions, module prefix and suffix must remain exact.
3. Run only the following selector through the **existing approved 180-second process-group supervisor**, existing `.venv`, established memory floor/native-alone/no-bytecode/no-cache controls and a fresh ROOT-owned scratch/output record. Do not run standalone unsupervised native pytest, the whole metadata module, the legacy runtime, or broaden the case matrix.

```text
tests/integration/storage/test_owner_metadata_views.py::test_unreadable_detail_is_unavailable
```

This selector is exactly the five original mutation values, each with `identity_base`. Select by the definition above, not guessed per-case suffixes. If measured duration requires a split, ROOT may use observed collected IDs under the same supervisor bounds, not an extended timeout.

4. Preserve any actual setup/runtime failure at its true stage; do not replace the original error match or add an authorization bypass to obtain green. Require terminal fixture cleanup along with the five cases. Subsequent regression selection belongs to ROOT and must not double-count focused repeats or claim the shared legacy runtime has been migrated.

No production/shared fixture/seed helper changes, new native ownership, engine/factory creation, local closer, reopen, HTTP, installed-state operation or family policy change are part of this proposal. Full delivery remains incomplete. This artifact contains source only and claims no test/static/native result.
