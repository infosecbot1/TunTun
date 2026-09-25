# Owner Offline Readiness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Connect a genuinely initialized, exact-recognizer-bound offline status source to authenticated owner GET and the EN/HI console.

**Architecture:** A shared noncapturing initializer feeds one container-owned lifecycle worker. Reads capture exact source/privacy tokens and finalize synchronously after terminal owner revalidation; they never trigger native/model work. A strict GET-only model preserves legacy mutation contracts.

**Tech Stack:** Existing Python 3.12/asyncio/Pydantic/SQLCipher/FastAPI, Vosk boundary, TypeScript/React/Vitest and current generators; no new dependency.

## Global Constraints

- Small internal changes are preapproved. Preserve the existing isolated worktree and all earlier edits.
- No Git writes, new dependencies, installs/downloads, network/listener/browser/SSH/VPN/real robot/provider operations, audio capture, installed database, Keychain, credentials or commissioning.
- Run only existing offline tools and private synthetic fixtures. Do not execute native Vosk against installed models during implementation or verification.
- GET performs no model activation/import/extraction/initialization, worker scheduling, audio/recognition, prompt playback or mutation.
- Use the exact selected recognizer, exact container lifecycle, exact app boundary and same optional privacy authority. No default/manifest substitute or fabricated readiness.
- `vosk==0.3.44`, both exact `OFFLINE_ASR_MODEL_IDS`, and `OFFLINE_ASR_PURPOSE` remain governed; initialization shares decoder rate and extraction limits.
- Ready validity is 300 monotonic seconds; all normal refresh/retry intervals are 240 seconds. Refresh publishes checking, never stale ready fallback.
- Preserve legacy `OfflineCapabilityView`, mutation DTOs, POSTs, receipts, prepared-action and authorization gates.
- No installed/home/full Phase 1 completion claim. All source edits use apply_patch; generated/mechanical formatting uses existing tools.

## Execution and interfaces

Controlling spec: `docs/superpowers/specs/2026-09-21-owner-offline-readiness-design.md`.
Root fully read/reconciled the 309-line lifecycle proposal and contract file map.
The spec deliberately chooses `OwnerOfflineStatusView`, `observed_at`, explicit
initialization/privacy facts, 240-second failure retry, and revalidatable negative
observations; proposal names/60-second retry/non-stopped-only check do not govern.

Existing linked worktree is authoritative. Baseline `owner-offline-readiness`
captured 345 dirty paths. Existing local ASR baseline: 95 pass, one inherited
LangGraph deprecation. No commits/worktree creation/cleanup. All paths below are
relative to this exact worktree, not the outer checkout.

Tasks 1 and 3 are independent. Task 2 may prepare lifecycle tests during Task 1
review; production follows accepted Task 1. Task 4 follows Tasks 2/3. Task 5 uses
disjoint UI paths after Task 3 shape freezes. One owner per file; root owns Task 4
unless explicitly handed off. Component review precedes acceptance.

### Task 1: Shared noncapturing initializer and exact recognizer inspection

**Files:** modify `apps/core/src/tuntun_core/offline/local_asr.py`,
`tests/unit/offline/test_local_asr.py`, `tests/unit/offline/test_local_asr_defensive.py`;
create `tests/unit/offline/test_local_asr_readiness.py`.

**Interfaces:**
```python
def LocalAsrRecognizer.inspect_readiness(self) -> bool: ...
def VoskZipLocalAsrDecoder.verify_initialization(self, model: ActivatedModelPort) -> None: ...
@contextlib.contextmanager
def VoskZipLocalAsrDecoder._initialized_recognizer(
    self, model: ActivatedModelPort
) -> Iterator[_VoskRecognizer]: ...
```

- [x] RED: add the unsupported-decoder test below. Use the real Vosk decoder with only the native loader mocked and tiny private ZIPs for positive/failure tests. Prove acquire-both-before-init, both configured-rate constructors, zero SetWords/audio/FinalResult/recognize calls, partial acquisition cleanup, first/second Model/Kaldi failure, all reverse closes attempted, temp cleanup failure and primary+cleanup failure. Add runtime distribution mismatch/missing tests without importing installed Vosk. Async direct inspection must reject before activation.

```python
def test_custom_decoder_has_no_initialization_evidence():
    class Registry:
        def require_activated(self, model_id, purpose):
            raise AssertionError("unsupported decoder must not activate")
    def decode(model, audio):
        raise AssertionError("readiness must not decode")
    recognizer = LocalAsrRecognizer(Registry(), decode)
    assert recognizer.inspect_readiness() is False
```

- [x] Run `.venv/bin/pytest tests/unit/offline/test_local_asr_readiness.py -q --tb=short`; record missing-method/behavior RED, then implement. Shared initializer performs existing archive selection/import/extraction/native construction; both methods enter it. Keep optional SetWords/audio exclusively in `__call__`, releasing the caller's local recognizer reference in finally before context exit. Inspection rejects a running event loop, returns False for unsupported exact decoder before side effects, acquires both leases, initializes both, attempts every reverse close, preserves primary failure and returns True only after cleanup. Exact version check belongs in shared `_load_vosk_runtime`, not a separate probe loader.
- [x] GREEN/regression: `.venv/bin/pytest tests/unit/offline/test_local_asr.py tests/unit/offline/test_local_asr_defensive.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short`; Ruff check/format and strict mypy on local_asr. Adapt runtime-import fakes for version metadata without weakening recognition assertions. Record commands/output/limits in `.superpowers/sdd/owner-offline-readiness-task-1-report.md`; freeze for independent spec/quality review.

### Task 2: Owned bounded-age lifecycle and observation tokens

**Files:** create `apps/core/src/tuntun_core/offline/readiness.py` and
`tests/unit/offline/test_readiness.py`. Do not edit container in this task.

**Consumes:** Task 1 exact inspection. **Produces:**
```python
type OfflineAsrInitializationState = Literal[
    "not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"
]
class OfflineAsrStatusSnapshot:
    state: OfflineAsrInitializationState
    asr_observed_at: datetime
class OfflineAsrStatusLifecycle:
    def __init__(self, clock: ClockPort) -> None: ...
    def bind(self, recognizer: object | None) -> None: ...
    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    def snapshot(self) -> OfflineAsrStatusSnapshot: ...
    def revalidate(self, snapshot: OfflineAsrStatusSnapshot) -> None: ...
```

- [x] RED: fake UTC/monotonic clock and real owned thread coordinated by events, not sleeps. Test pre-start/late bind, unbound/unsupported, checking→ready, 240 refresh/300 expiry, refresh failure, no concurrent probe, rebind late-result suppression, duplicate start, stop-before-start/idempotence/repeated cancellation drain, cross-thread/loop bind rejection, foreign/equal-looking/tampered/expired tokens, wall/monotonic rollback/nonfinite. Bound every test wait and always release thread events in finally.

```python
source = OfflineAsrStatusLifecycle(clock)
unbound = source.snapshot()
assert unbound.state == "not_configured"
source.revalidate(unbound)
source.bind(object())
with pytest.raises((RuntimeError, PermissionError)):
    source.revalidate(unbound)
assert source.snapshot().state == "unverified"
```

- [x] Implement one coordinator and at most one shielded retained executor future. Bind changes private observation authority and signals the existing event, never creates work. Only exact LocalAsrRecognizer is inspected. Worker publishes checking, awaits cleanup-complete result, validates generation, publishes ready/unverified/unavailable, then waits 240 seconds or binding event. New binding preempts wait, not native work. Snapshot is frozen/redacted with private source+observation provenance and strict shape validation. Stale derives without rewriting ASR time; revalidation compares current derived state/provenance, not public equality. Stop publishes stopped first and drains through caller cancellation; no unobserved future/task errors.
- [x] Run `.venv/bin/pytest tests/unit/offline/test_readiness.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short`, Ruff/format/strict mypy. Write Task 2 report with RED/GREEN and ownership proof; freeze for independent review.

### Task 3: GET-only DTO, finalizer seam, strict client and generated contracts

**Files:** 12-path contract set in `.superpowers/sdd/owner-offline-contract-file-map.md`,
plus new `apps/core/src/tuntun_core/api/owner_offline_read.py`. Owns owner_reads.py
and routes/owner_reads.py. UI files are Task 5, not this task.

**Produces:**
```python
class OwnerOfflineStatusView(OwnerApiModel):
    state: Literal["ready", "privacy_blocked", "unavailable"]
    initialization_state: Literal["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"]
    offline_asr_available: bool
    privacy_closed: bool | None
    asr_observed_at: UtcDatetime
    observed_at: UtcDatetime
    prompt_catalog_version: Literal["guest-1"]
    prompt_tests: tuple[OfflinePromptOptionView, ...]
@dataclass(frozen=True, slots=True, repr=False)
class OwnerOfflineReadResult:
    finalize: Callable[[], OwnerOfflineStatusView]
type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OwnerOfflineReadResult]]
```

- [x] RED: capture legacy OfflineCapabilityView/prompt mutation schema hashes before change. Test seven states×privacy true/false/null, exact nine-entry registry/order/text, required null/strict bool/time/extra keys, unknown states/reverse times/old GET rejection. Route tests prove exact envelope/model checks, finalizer runs after owner revalidation, constructed/tampered DTO rejection, revoked owner never finalizes and cancellation propagates. Preserve authenticated fixtures.
- [x] DTO validator computes `available = initialization_state == "ready" and privacy_closed is not None`; expected state unavailable if false, otherwise privacy_blocked iff closed, else ready. Enforce exact registry/ordered UTC times. Change only GET response binding. Specialized helper reads exact envelope, awaits existing owner revalidation, synchronously finalizes, exact/strict reconstructs the DTO, then returns without further await. Validate callable; redact repr; reject async finalizer results. Production callback single-use is Task 4, never a public token schema.
- [x] Generate `.venv/bin/python scripts/generate_openapi.py --write && node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`. Match complete Python validation in runtime client, exercising real client.read with all malformed states. Preserve mutations/receipts/legacy schemas.
- [x] Run mapped contract/app suites and focused client tests/type/lint. Explicitly report temporary Task 5 fixture type failures, never suppress them. Write Task 3 report; freeze independent review packet.

### Task 4: Container/source ownership, authenticated reader and HTTP integration

**Files:** create `apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py`,
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py`; modify
`bootstrap/container.py`, `bootstrap/owner_read_views.py`, `bootstrap/owner_mutations.py`
under that same package. Create `tests/unit/api/test_owner_offline_sources.py`,
`tests/integration/storage/test_owner_offline_views.py`, `tests/integration/test_owner_offline_http.py`.
Update concrete builder fixtures found with `rg -l 'build_owner_read_ports|build_owner_profile_mutation_runtime' tests`, only required source arguments/unavailable count.
Extend `tests/integration/identity/test_production_container_wiring.py` and existing
container lifecycle order tests. One assigned worker owns all container edits.

**Consumes:** accepted Tasks 1–3. **Produces:**
```python
@dataclass(frozen=True, slots=True, repr=False)
class OwnerOfflineReadSources:
    boundary: OwnerApiBoundaryConfig
    lifecycle: OfflineAsrStatusLifecycle
    privacy_authority: PrivacyAuthorityStore | None
class OwnerOfflineReader:
    def __init__(self, *, household_id: UUID,
                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
                 authority: OwnerMetadataAuthority, sources: OwnerOfflineReadSources): ...
    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult: ...
```

- [x] RED: exact/no-I/O source tests; same recognizer in linear/LangGraph/workflow binds only after successful install; pre-start/late install/stopped binding; stop drains before lower resources. Real synthetic SQLCipher/passkey authority and private native privacy tests cover invalid/revoked/wrong household context, rollback-only/no-DML, every projection row, stable ASR time, finalizer single use, source rebind/refresh/expiry/stop and privacy raw-word/epoch changes during final auth await, backward/session-expiry time. GET tripwires reject activation/import/extract/worker/recognize/playback/download/listener.
- [x] Add container-owned lifecycle slot/constructor/start/failure cleanup/stop. Bind immediately before installed-app assignment with no await; validate stopped/loop state before publication. Start last/stop first, no mandatory readiness dependency. `owner_offline_read_sources(boundary)` only assembles exact owned references. Both builders require source bundle and same boundary/privacy identity as Reachy/access before composition.
- [x] Reader follows existing exact-context/UTC/session/shared-passkey and rollback-only UoW pattern. Observe source/privacy after initial auth, authorize again, validate tokens, return single-use synchronous closure. Finalizer validates exact source token/current privacy epoch/raw word, checks current time/session, and constructs DTO. Unknown privacy stays null only when both observations unknown; malformed values deny. No per-request model work or retained token map.
- [x] Run focused source/reader/HTTP/container tests and every changed builder suite; report RED/GREEN, warnings, cancellation behavior and statics. Freeze independent review. Source count becomes 13/19 only after whole-increment acceptance; six unrelated ports stay unavailable.

### Task 5: Independent EN/HI offline observation card

**Files:** `apps/admin/src/operational-status-cards.tsx`,
`apps/admin/src/operational-status-cards.test.tsx`, `apps/admin/src/app.tsx`,
`apps/admin/src/i18n.ts`, `tests/e2e/phase1-management.spec.ts`.

**Consumes:** generated OwnerOfflineStatusView from Task 3.

- [x] RED: real DOM tests for ready/checking/stale/unsupported/stopped, unknown privacy, distinct ASR/response times, EN/HI copy, independent pending/error in both directions. Retain stale-gesture/prompt authority assertions; migrate both typed fixtures to nine exact canonical prompt entries.
- [x] Implement `OfflineStatusCard({view, t})` with closed translated labels, explicit unknown privacy, both timestamps and initialization-only limitation. Render successful offline independently of Reachy. Keep mutations inside existing paired-ready/capability/freshness/registry/prepared-action gates; ready grants no authority.
- [x] Run focused card/app/i18n, then full console once, whole TS/ESLint and private-output Vite. No browser/listener. Write Task 5 report and freeze independent review.

### Task 6: Combined acceptance and preservation

**Files:** spec/plan acceptance boxes and scratch checkpoint/reports; production
only for independently reviewed defects with RED/GREEN.

- [x] Root combined backend covers all new tests, legacy/new contracts/OpenAPI/registry, owner app/changed builders, container lifecycle/composition and synthetic installed Guest PTT. Include all actual changed fixture suites; after freezes run once and poll same live handle.
- [x] Full console/types/lint/private Vite; changed Python Ruff/format/strict mypy; explicit generator `--check` and TS byte comparison. Record inherited warnings honestly.
- [x] Unique baseline-relative whole-increment diff/hash packet, independent final review, focused findings fixes/rereview, final source hashes and original345 preservation/unchanged HEAD/empty index. Close evidenced boxes/update recovery and leave full Phase 1 goal active.

## Root self-review

Coverage: initializer→1; lifecycle/freshness/drain→2; strict GET/terminal auth
closure→3+4; exact stack/container ownership→4; UI/mutation preservation→5;
whole proof→6. Names/fields match the spec. Private tokens do not enter generated
API. Legacy schema hashes are separate from current GET routing. No new authority
model or other major design change is needed for this internal increment.
