# Independent review — action-only first four and shared setup

## Verdict

**Spec: PASS. Quality: PASS. No remaining blocking source finding.**

Reviewed the complete `action-only-plan.md` (including ROOT's RED seed, GREEN generation block and explicit import correction), complete `action-only-first-proposal.md`, and complete `action-only-architecture-review.md` against the current original test definitions, actual composition, repository, accepted fixture and custody helpers. This review covers **four definitions / 11 cases**, the two accepted attach/sealed helpers, and ROOT's shared setup. It does **not** independently review this author's last-five proposal.

No Python, imports, execution, native operations, Git or production edits were performed. These are source verdicts, not runtime pass/cleanup evidence.

## Original obligations preserved

| Definition | Cases | Result |
|---|---:|---|
| `test_real_production_five_kinds_capture_selected_rule_and_scope` | 5 | All original kind values and assertions retained: one actual registry selection, kind/digest/risk/assurance, actor identity, literal 7 or actorless `None`, target/resource/times, unavailable fields and absent memory metadata |
| `test_actual_reference_actions_capture_exact_original_key` | 4 | Same four action parameters; exact `ApprovalRequestKey("memory", original_ref, 1)`, reference link and absent draft commitment |
| `test_actual_action_staging_preserves_sql_authority_generation_above_jcs_count_range` | 1 | Same committed subject-only `2**53` update; real staged/evidence generation, decimal-string JSON and unchanged complete sealed tuple after actual retry |
| `test_async_existing_request_authenticates_after_primitive_worker_transfer` | 1 | Same exact tuple/dict/primitive shape, exactly one real transfer, exact request identity and caller-thread actual HMAC verification |

The registry observer is installed only after actual source attachment, delegates the captured original method and does not count setup activity. The transfer test stages before installing its HMAC observer, delegates the captured bound `run_sync` and actual `open_request`, and does not introduce another observed read.

`ApprovalEvidenceRepository.require_existing_request_in_uow` really performs one `run_sync(_snapshot)` and then `_checked` on the awaiting thread. `_snapshot` returns a builtin dictionary and sealed primitive tuple; the real boundary receives no SQLAlchemy row. `rollback` does not call the patched `run_sync`, so the proposed original exactly-one-transfer assertion is not contaminated by transaction cleanup.

## Setup, constructor and ownership checks

- ROOT's seed aliases the exact accepted evidence runtime/factory/authentication/keys/clock. It creates no engine, factory, runtime, facade, authority, owner domain row or closer. The accepted phase already composes all three action facades before its first original and returns before full identity/family composition.
- Device/session inputs retain original `reachy-mini`, `fixture-{uuid}`, `b"p" * 32`, signing-key ID, sequence zero, active state and speaker identity. Their times consistently use the accepted clock. These remain synthetic relational inputs, not real pairing or authenticated owner/family grants.
- The GREEN block updates only the accepted subject and matching household/subject pointer to 7. Its two `scalar_one() == 7` checks establish the exact selected rows exist and carry the intended initial values. This satisfies the architecture audit's narrow seed requirement without requiring a new rowcount oracle. The later large-generation test deliberately changes only the subject, preserving the original pointer drift.
- The RED plan is meaningful only as the original budget-kind literal-7 assertion against accepted generation 1. It is accurately described as fixture adaptation, not a production defect. No runtime outcome is inferred here.
- The full action-memory builder invokes the same real evidence constructor and aliases its actual proposal, approval, provenance and local-source collaborators. The narrow constructor does not fake authorization. Its budget-evidence mapping differs from the legacy fixture, but these four definitions use actual local sources and never the provider-response branch. No provider/budget evidence conclusion follows.
- Original `_signer()` and accepted keys are currently the same deterministic test key bundle. A separate real `ApprovalEvidenceRepository(commitments=_signer())` and the unchanged `_open` therefore preserve original independent HMAC verification; neither is a successful fake.
- Each exercise is the single `_canonical_await` worker for its case. Setup and generation SQL callbacks return `None`; the view is returned only within normal async code, never through `run_sync`. Service staging retains its actual service-owned original and commit behavior; there is no encompassing outer original or nested worker.
- Accepted attach commits and positively exits its genuine original before attaching the genuine source receipt. Accepted sealed read explicitly rolls back, exits and asserts actual terminal outcome. The explicit transfer original follows the same owner and terminal proof. The tracked exercise returns `None`; no live original, namespace or domain result escapes the outer worker boundary.

## Resolved dependency and limits

The baseline module has no `utc_storage` import. The initial first-proposal import block alone would not support ROOT's seed callback. The current complete plan explicitly adds `from tuntun_core.services.storage_time import utc_storage` before the intended RED, resolving this dependency; the review approves the **combined plan**, not application of the first proposal in isolation without ROOT's import/setup delta.

Shared `production`, `_attach`, `_sealed` and every mixed action/memory or full-composition test remain untouched. This slice proves no shared action/memory object identity, genuine family qualification, WebAuthn, native script, home or whole-suite behavior. The live shared builder expression remains, so 54 outstanding named expressions across 21 files is unchanged by these replacements. ROOT still owns application, genuine RED/GREEN, selected final execution, source preservation and final evidence acceptance.

Reviewed pins: plan `12cb46c5a3741f4eb0ff8b9d59887569761126aff1d03c82e08eabce293f905d`; first proposal `37661931f585278cf8d9098820719a1d3b175a03b532e7d8dca26cea2e6ea9d8`; architecture audit `af52b6bde55787e01ac81002251314da7978b2575bfa9ce79620f9f5fe9c84e7`; original test module `9701aef76134ddc6027bb84e364dfcde0a35d7eae7f12126214b40b66f70054f`.
