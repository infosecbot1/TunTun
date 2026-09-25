# Action-only approval evidence migration implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development with the binding ROOT-only execution adaptation below.

**Goal:** Migrate nine complete existing action-only definitions / 18 parameterized cases to accepted async custody without reducing their original behavioral obligations.

**Architecture:** Reuse existing lockout_case[action_evidence] and its exact real factory, clock, keys and ActionEvidenceRuntime. Use one tracked canonical exercise per case, owned explicit originals for repository transactions, and canonical SQL callbacks returning closed primitives. Leave shared production fixture and every mixed action/memory test unchanged.

**Tech stack:** Existing Python venv, pytest/pytest-asyncio, real SQLCipher, production HMAC approval/provenance repositories.

## Design and scope

The previous goal turn was PROGRESS: final64 runtime plus completed source inventory changed the next action. Current source hash for the test module is 9701aef76134ddc6027bb84e364dfcde0a35d7eae7f12126214b40b66f70054f, captured in action-only-original-source.md.

Options considered: (1) reuse accepted action_evidence only for nine complete action-only definitions (selected); (2) replace global production fixture (loses memory/execution and exact shared-object obligations, rejected); (3) create another full fixture/factory (violates sole accepted native ownership, rejected). ROOT read the actual constructor: the full action_memory builder calls the same action_evidence builder and aliases its collaborators. This is an internal test migration, covered by the user's standing small-change approval; no new design approval or visual companion is needed.

Global constraints:
- ROOT alone edits Python and executes any Python/import/pytest/lint/formatter/native command. Agents are source-only and may edit Markdown with apply_patch.
- Existing genuine issued_install + lockout_case custody only; no new engine/factory/lifetime, reopen, ownership transfer, fabricated native close, or cleanup/quarantine bypass.
- Every ROOT runtime uses the existing 180-second process-group supervisor, 512MiB free-space floor, maximum two groups; native groups run alone. Existing venv, no installs, bytecode or pytest cache; unique /private/tmp scratch.
- No Git writes, network, listeners, installed state, credentials, native authentication, VPN, robot or manual cleanup.
- Preserve generation 7, all original assertions and parameter cases, exact typed-draft passkey-floor disclaimer, real signed source/evidence, actual worker transfer and original commits/rollbacks.
- Synthetic device/session and direct relational authority seeds are existing test inputs, not native/passkey/family qualification or home acceptance.
- Source-only fixture equivalence is not full action+memory composition verification. Shared production helper remains required; count stays 54 outstanding named expressions across 21 files.
- Full Phase 1, scripts, recovery/UI/provider/family/home requirements remain active; no broad acceptance or calendar ETA from this slice.

## File map

Modify only tests/integration/storage/test_owner_approval_evidence_producers.py: imports/plugin, three accepted-only helpers, nine exact definition replacements. Preserve original source outside those spans byte-for-byte except mechanical formatting if needed. No production or accepted fixture edits.

Shared imports include `from tuntun_core.services.storage_time import utc_storage`, `from tests.fixtures.owner_lockout_custody import owner_original`, and `from tests.owner_lockout_support import _canonical_await, _canonical_sql`; declare `pytest_plugins = ("tests.owner_lockout_support",)`. Cross-review caught the omitted explicit utc_storage dependency before application; ROOT includes it before the intended RED.

Add action-only-*.md/json evidence in .superpowers/sdd and update the four existing progress/recovery checkpoints.

## Task 1: Preserve authority seed and first four definitions

- [x] Baseline existing accepted roundtrip + unit composition (4 cases) under supervisor; retain complete result.
- [x] ROOT read independent architecture audit and full first-four proposal before applying.
- [x] Add per-definition indirect action_evidence decorator and sole canonical exercise. Keep original 5-kind/4-reference/generation/worker assertions.
- [x] Add _accepted_action_production(case), _accepted_action_attach and _accepted_action_sealed. Complete helper bodies and replacement definitions are supplied in action-only-first-proposal.md; setup contract below is authoritative.
- [x] First reproduce original budget-kind literal actor generation 7 assertion against unchanged accepted seed generation 1. This is a fixture-adaptation RED, not a newly discovered production bug.
- [x] Minimal setup correction: update accepted owner subject and matching current_owner_authority to 7 in one canonical committed callback before original synthetic device/session insertion. Re-run identical selector to GREEN.
- [x] Run all first-four definitions (11 cases), including exact SQL generation 2**53 decimal serialization and caller-thread authenticated primitive transfer.

The accepted setup runs inside the tracked exercise and returns a SimpleNamespace aliasing case.evidence/factory/clock/keys, household=case.household_id, actor=case.owner_subject_id, session=a fresh UUID. Assert phase/factory identity/authentication and use utc_storage(case.clock.now()).
```python
tx.exec_driver_sql(
    "UPDATE subjects SET authority_generation=7 WHERE id=? AND household_id=?",
    (str(case.owner_subject_id), str(case.household_id)),
)
tx.exec_driver_sql(
    "UPDATE current_owner_authority SET owner_generation=7 "
    "WHERE household_id=? AND subject_id=?",
    (str(case.household_id), str(case.owner_subject_id)),
)
```
Insert the original synthetic reachy-mini device (fixture-{uuid}, b"p"*32, reachy-signing-test-v1, last_sequence 0) and active session/speaker. Read initial (7,7) inside the callback after the RED has demonstrated the original generation mismatch. Later >JCS/retry tests retain their original subject-only updates, leaving pointer 7.

## Task 2: Remaining five definitions / seven cases

- [x] ROOT read full last-five proposal and independent review.
- [x] Apply exact complete definitions from action-only-last-proposal.md, using shared accepted helpers.
- [x] Preserve child decision typed-draft floor only; subclass rejection; nested household mismatch with zero proposal/evidence rows; all three retry substitutions; identical repository write and conflicting sensitivity denial with retained bytes.
- [x] Preserve source commit preceding mismatch denial. Do not describe that already-committed receipt as rolled back.
- [x] Run exactly all nine definitions (18 cases), never the whole mixed legacy module.

## Task 3: Final evidence and preservation

- [x] Independent task-scoped applied-source review, including all original assertions/parameters and helper/fixture boundaries. Resolve Important/Critical findings and re-review before completion.
- [x] ROOT Ruff check/format-check changed file under supervisor. No new broad typing claim; existing imported stub limitation retained.
- [x] Final exact 18 + previous64 selection = 82 distinct cases, on final source, under one native group. Earlier runs overlap, not additive.
- [x] Verify changed pin, all 18 preceding accepted pins unchanged, whole-file reconstruction, diff whitespace, and named-call count unchanged.
- [x] Independent final evidence review and ROOT-read acceptance (27dbc0, bounded82 accepted).
- [x] Update recovery/progress/remaining/current-boundary with actual outcomes, RED meaning, source-only next frontier and unfinished full scope; no Git integration or goal-complete claim.

## Self-review

No new production API, schema, authority, factory or global fixture rewrite. Approaches/acceptance are bounded to original nine semantic obligations. Source proposals supply complete definition code; ROOT setup adds only original relational preconditions. Retained source receipt semantics and pointer-vs-subject generation updates are explicit. No unresolved requirement or user decision blocks this internal migration.

## Complete ROOT setup code

### Observed import-cycle correction

Initial runtime 85207c exited 4 during collection: eager symbol import cycles through owner_lockout_support -> test_production_owner_passkeys -> this module, before any native case. Retain action-only-import-red.json; this is not generation evidence. ROOT traced the cycle and changes only the new import to `from tests import owner_lockout_support as lockout_support`, with runtime `_canonical_await`/`_canonical_sql` attribute lookups on that module. All code blocks below and both proposals use this mechanical qualified-name adaptation when applied. This supersedes their eager import. No fixture, constructor, or legacy helper changes.

RED uses this exact helper without the generation-update block (it retains the original literal7 assertion in the selected budget-kind test). GREEN inserts the block below immediately after now; no other code changes between the two runs.

```python
async def _accepted_action_production(case):
    assert case.phase == "action_evidence"
    assert case.custody["factory"] is case.factory
    assert case.evidence.authentication is case.authentication
    case.authentication.require_uow_factory(case.factory)
    device, session = uuid4(), uuid4()

    def seed(tx):
        now = utc_storage(case.clock.now())
        tx.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,0,?,NULL)",
            (
                str(device),
                str(case.household_id),
                "reachy-mini",
                f"fixture-{device}",
                b"p" * 32,
                "reachy-signing-test-v1",
                now,
            ),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
            (
                str(session),
                str(case.household_id),
                str(device),
                "active",
                str(case.owner_subject_id),
                now,
                now,
            ),
        )

    await _canonical_sql(case.factory, seed, commit=True)
    return SimpleNamespace(
        runtime=case.evidence,
        factory=case.factory,
        keys=case.keys,
        clock=case.clock,
        household=case.household_id,
        actor=case.owner_subject_id,
        session=session,
    )
```

```python
        # Preserve the original action fixture's generation-seven authority.
        tx.exec_driver_sql(
            "UPDATE subjects SET authority_generation=7 WHERE id=? AND household_id=?",
            (str(case.owner_subject_id), str(case.household_id)),
        )
        tx.exec_driver_sql(
            "UPDATE current_owner_authority SET owner_generation=7 "
            "WHERE household_id=? AND subject_id=?",
            (str(case.household_id), str(case.owner_subject_id)),
        )
        assert tx.exec_driver_sql(
            "SELECT authority_generation FROM subjects WHERE id=? AND household_id=?",
            (str(case.owner_subject_id), str(case.household_id)),
        ).scalar_one() == 7
        assert tx.exec_driver_sql(
            "SELECT owner_generation FROM current_owner_authority "
            "WHERE household_id=? AND subject_id=?",
            (str(case.household_id), str(case.owner_subject_id)),
        ).scalar_one() == 7
```
