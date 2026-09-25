# Release evidence caller context audit

Date: 2026-09-20. Worktree: `live-cloud-production-composition`. Observed HEAD: `f779ee813929fdcf142d4adc681d2704c83f3a09`.

This is a bounded source audit of the current dirty worktree, not a production CLI execution or a new test run. Existing dirty files were preserved. The only written artifact is this report. Selection of an async API with an owned/drained boundary versus a synchronous outer wrapper remains a pending design decision; this audit implements neither option.

## Complete production symbol inventory

Searched `scripts` and `apps/core` using `rg -n 'verify_evidence_set|release_verification_dependencies'`; this repository's core directory is `apps/core`, not a top-level `core`. Cross-checked references to `assemble`, `verify_candidate`, and `approve_p1r0` one caller outward. No matching production uses of the two requested symbols occur under `apps/core`.

| Symbol | Production references | Role |
| --- | --- | --- |
| `verify_evidence_set` | `scripts/release_evidence_gate.py:158`, `:434` | Synchronous definition and export. |
| `verify_evidence_set` | `scripts/approve_p1r0.py:40`, `:185` | Import and direct call inside `async def approve_p1r0` (`:155`). |
| `verify_evidence_set` | `scripts/assemble_release.py:405`, `:408` | Default resolver import and return; selected/called in async `assemble` at `:585–595`. |
| `verify_evidence_set` | `scripts/release_gate.py:582`, `:585` | Default resolver import and return; selected/called in async `verify_candidate` at `:254–265`. |
| `release_verification_dependencies` | `scripts/release_ceremony_composition.py:673` | Definition constructing `VerificationDependencies` at `:686–701`. |
| `release_verification_dependencies` | `scripts/approve_p1r0.py:325` | Synchronous CLI setup before entering `asyncio.run`. |
| `release_verification_dependencies` | `scripts/assemble_release.py:804` | Synchronous helper called from an already-running async CLI body. |

There is no safe synchronous production caller of `verify_evidence_set` in this inventory. A synchronous function definition or dependency constructor does not establish a synchronous execution context for calls made by an async body.

## Caller classification and cleanup

### P1R0: confirmed boundary problem, separate cleanup ownership concern

Entry chain: `main` (`scripts/approve_p1r0.py:384`) → synchronous `_cmd_approve` (`:306`) → `asyncio.run(approve_p1r0(...))` (`:332`) → direct synchronous `verify_evidence_set(...)` (`:185`). Dependencies are composed first at `:325`; their eventual use at `:185` still occurs on the active P1R0 loop.

This shares the confirmed production-verifier loop mismatch described by the root investigation. This audit independently confirms the source path, but does not repeat that dynamic demonstration. Latency verification is exercised only when applicable evidence requires a deviation; family review and child consent have their own evidence-dependent paths. The claim is incompatibility when a required production receipt path is reached, not that every malformed or early-rejected input reaches every verifier.

`_cmd_approve` calls `composition.close()` in `finally` at `:363`, after `asyncio.run` exits. That outer placement satisfies the composition's synchronous-context guard. It does not, by itself, prove all runtimes close on their owner loop: `p1r0_approval_service` creates a flow runtime and registers it at `scripts/release_ceremony_composition.py:623–624`; the P1R0 flow is awaited on the ceremony loop (`scripts/approve_p1r0.py:133`, `:214`). Composition later creates a fresh loop for remaining runtime closes (`scripts/release_ceremony_composition.py:379–384`). `_ReleaseRuntime.aclose` suppresses the wrong-loop error and sets `closed` regardless at `:154–165`. Root independently reproduced that lower-level defect. This report does not claim the current failing P1R0 evidence path reaches a successful flow or leaks a particular live production resource.

### Assembly: same verifier incompatibility plus unconditional invalid cleanup context

Entry chain: `main` (`scripts/assemble_release.py:872`) → `asyncio.run(_cmd_assemble(...))` (`:875`) → async `_cmd_assemble` (`:823`) → async `assemble` (`:537`, awaited at `:866`) → default sync verifier called at `:586`.

`_build_cli_verification_context` runs inside the active command loop (`:830`), creates production dependencies at `:804`, and returns `close=composition.close` at `:819`. Merely constructing these objects on an active loop is not the demonstrated error; executing the sync receipt methods there is. `await _maybe_await(verified)` at `:595` runs only after the synchronous call has already returned or raised, so it cannot relocate that call or repair its loop context.

Both cleanup paths also reject the active loop: helper setup failure calls `composition.close()` at `:813`, and command `finally` calls `context.close()` at `:868`. `ReleaseCeremonyComposition.close` checks for an active loop before popping any verifier/runtime (`scripts/release_ceremony_composition.py:366–384`). Thus, once a context has been returned, even an otherwise-successful assembly or an early command failure invokes cleanup in a forbidden context; cleanup can replace the original error. Source confidence: high. No assembly CLI was run.

### Publication gate: latent same boundary plus earlier composition wiring failures

Entry chain: default `main` path (`scripts/release_gate.py:908`) → `asyncio.run(_run_release_gate(...))` → async `_run_release_gate` (`:739`) → async `verify_candidate` (`:191`, awaited at `:753`) → default sync verifier invoked at `:256`.

With correctly supplied `VerificationDependencies`, the library function has the same receipt-verifier mismatch. The call is evaluated before `_maybe_await` receives its argument (`:255–265`), so awaitable inspection does not relocate the sync work.

The actual default CLI path has distinct, earlier source-level wiring defects:

1. It passes `composition` itself as `dependencies` at `:759`. The gate requires `type(dependencies) is VerificationDependencies` at `scripts/release_evidence_gate.py:173`, rejecting this value before receipt verification when reached. It never calls `release_verification_dependencies`.
2. It requests `getattr(composition, "p1r0_receipt_verifier", lambda: object())()` at `scripts/release_gate.py:760`. `ReleaseCeremonyComposition` has no `p1r0_receipt_verifier` method, so the fallback is an opaque `object`, not a usable receipt verifier. In contrast, the assembly context explicitly obtains `p1r0_approval_service` (`scripts/assemble_release.py:808`), whose async `verify` delegates to the persisted receipt verifier (`scripts/approve_p1r0.py:143–149`). This is a separate missing composition interface path; repairing dependencies alone does not repair it.
3. `_run_release_gate` loads a composition at `:752` and contains no close/finally through its return at `:778`. This source gap is not evidence of a dynamically observed production resource leak; the current path does not build the requested verification runtimes.

Source confidence: high. The default publication CLI was not executed; earlier file/schema checks may reject a particular invocation before these defects.

## Existing synchronous consumers that constrain a repair

The following are adjacent consumers of the same composed verifier interfaces, not additional calls to the audited aggregate gate. They show that the synchronous receipt contract remains in real production tooling:

| Consumer | Context and cleanup | Classification for this loop mismatch |
| --- | --- | --- |
| `scripts/verify_soak_evidence.py:_cmd_bundle` (`:467`) | Constructs latency verifier at `:475`; directly verifies at `:497`; closes verifier and composition in `finally` at `:512–516`; `main` dispatches synchronously at `:547`. | Safe synchronous context for verifier use and close, once inside this try/finally. Setup-failure cleanup outside that block was not expanded here. |
| `scripts/record_family_stage.py:_cmd_assemble` (`:1308`) | Composes review/consent verifiers at `:1320–1323`, calls `assemble_family_trial` at `:1327`, closes composition at `:1351`; synchronous `main` dispatch at `:1439`. | Safe synchronous context for these methods. |
| `scripts/record_family_stage.py:_cmd_verify` (`:1354`) | Calls `verify_trial` with composed verifiers at `:1374–1384`; synchronous finally close at `:1391`; same synchronous `main`. | Safe synchronous context for these methods. |

"Safe" here is limited to this active-event-loop mismatch. It is not an assertion that the complete command succeeds or is free of unrelated defects.

## Source-level constraints for a central repair

- Preserve the existing sync receipt protocols or deliberately adapt their synchronous callers. Latency `verify_owner` is synchronous (`scripts/verify_soak_evidence.py:48–57`); family review `verify_owner` and family consent `verify` are synchronous (`scripts/record_family_stage.py:137–160`). Production latency and family review methods explicitly reject an active loop (`scripts/approve_latency_deviation.py:257–274`; `scripts/release_action_approval.py:176–197`), and family consent does the same (`scripts/release_ceremony_composition.py:185–200`).
- The aggregate gate currently returns an exact `VerifiedEvidenceSet` and accepts exact `VerificationDependencies` (`scripts/release_evidence_gate.py:158–182`). P1R0 immediately checks the result's exact type/version/commit (`scripts/approve_p1r0.py:194–199`); unlike assembly and publication verification, it has no awaitable-result adapter. Changing only the gate into `async def` would therefore require an explicit P1R0 caller adjustment.
- P1R0 approval and verification are existing async interfaces (`scripts/approve_p1r0.py:101–106`, `:155`; `scripts/verify_p1r0.py:34–42`, `:150`). Assembly and publication verification also expose async entry points and support injected sync or awaitable verifiers (`scripts/assemble_release.py:475–478`, `:537`, `:585–595`; `scripts/release_gate.py:191`, `:254–265`, `:574–577`). API compatibility depends on the pending design choice, not simply deleting the synchronous guards.
- Verification dependencies carry no lifetime handle; the owning composition keeps separate verifier/runtime lists (`scripts/release_ceremony_composition.py:359–360`, `:673–701`). Preserve clear caller ownership across success, failure, and cancellation. `CliVerificationContext.close` is currently a synchronous callable (`scripts/assemble_release.py:178–183`); any async lifetime boundary must account for this interface and both setup/command failure paths.
- Factory ownership follows a particular event loop, not only a thread: `AsyncUnitOfWorkFactory._require_loop` binds the first loop and rejects another (`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:563–571`). The existing persisted receipt `verify` bridges through `asyncio.to_thread` into a retained Runner (`scripts/release_action_approval.py:199–229`). Merely scheduling work in a thread does not establish a drained lifetime or serialize concurrent Runner users. Root is investigating its cancellation behavior separately.
- Maintain gate-before-approval/signing ordering: full evidence verification at `scripts/approve_p1r0.py:185` precedes owner approval at `:214`, persisted re-verification at `:234`, and signing at `:254`. Preserve file snapshot lifetime while verification is pending: assembly stages frozen sources around the verifier call (`scripts/assemble_release.py:575–595`), and publication uses an `ExitStack` plus temporary copies around awaited verification (`scripts/release_gate.py:209`, `:246–265`, `:299–303`).

## Existing-test blind spots and remaining validation

No tests were run in this audit. The following is inspection of test source, not a fresh pass claim:

- `tests/acceptance/test_p1r0_approval.py:484–496` replaces `verify_evidence_set` with a synchronous result stub; denial/receipt tests replace it as well (`:552`, `:588`, `:622`). This covers ceremony sequencing without exercising composed synchronous receipt verifiers inside the async P1R0 body.
- Aggregate-gate tests call the gate synchronously (`tests/acceptance/test_release_evidence_gate.py:88–101`) and replace all lower semantic verifiers (`:294–297`). They do not demonstrate async caller compatibility with persisted dependencies.
- The assembly CLI success test replaces `_build_cli_verification_context`, installs `close=lambda: None`, and replaces the default evidence verifier (`tests/release/test_candidate_assembly.py:308–322`). It bypasses both the production dependency boundary and the forbidden sync close.
- The publication candidate test injects its own verifier (`tests/release/test_release_gate.py:318`, `:345`). No default `_run_release_gate` or composed aggregate dependency test is present in that file's symbol inventory.
- Composition coverage constructs aggregate dependencies and inspects their fields (`tests/acceptance/test_release_ceremony_family_actions.py:473–500`), but that is distinct from invoking the full gate under an active async CLI.
- Family consent integration coverage expressly validates active-loop rejection followed by later synchronous cleanup (`tests/integration/storage/test_family_consent_release_runtime.py:469–501`); this protects the guard and does not make the incompatible caller correct.

After the design decision, focused validation must join each real caller boundary to production-shaped receipt dependencies and assert cleanup on success, semantic rejection, setup failure, and cancellation. It should retain synchronous lower-level CLI behavior, exercise the actual publication composition interface, and verify factory/Runner completion rather than trusting `_ReleaseRuntime.closed` alone. This statement records gaps; it does not authorize broader changes or real release CLI execution.
