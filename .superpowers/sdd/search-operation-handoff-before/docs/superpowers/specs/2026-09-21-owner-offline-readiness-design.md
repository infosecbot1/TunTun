# Owner offline speech readiness

## Scope and authority

One cohesive Phase 1 increment: genuine noncapturing initialization of the exact
selected local recognizer, owned refresh/stop lifecycle, authenticated GET-only
projection, strict client and English/Hindi console display. This is not installed
or home qualification, wake-word readiness, acoustic quality or permission to act.
Full Phase 1 remains commissioned and incomplete after this increment.

Small internal changes are preapproved. Preserve the existing isolated worktree
and all earlier edits. No Git writes, new dependencies, installs/downloads,
network/listener/browser/SSH/VPN/real robot/provider operations, audio capture,
installed database, Keychain, credentials or commissioning. Run only existing
offline tools and private synthetic fixtures. Do not execute native Vosk against
installed models during implementation or verification.

## Chosen approach and alternatives

Use one container-owned initialization lifecycle. It probes the actual selected
recognizer outside requests, retaining only a bounded-age observation. A status
request never starts work. Registry/package inventory alone cannot prove native
initialization. Probing inside GET would add model hashing, lock creation,
temporary extraction and native allocation to requests. Retaining loaded models
for subsequent turns would require a larger cache/concurrency redesign and is
not selected. Existing per-turn behavior remains, sharing initialization code.

The runtime producer can use existing governed activation locks and temporary
ZIP extraction. These are explicitly producer effects, never GET effects. A
successful observation means both language recognizers initialized and owned
cleanup completed at that time; it is not a promise about a future allocation.

## Shared initializer

`VoskZipLocalAsrDecoder.verify_initialization(model: ActivatedModelPort) -> None`
uses the same private context-managed initialization as `__call__`: retained
archive descriptor, bounded extraction, runtime loading, `Model`, and
`KaldiRecognizer` at the decoder's configured sample rate. Require the governed
distribution version `vosk==0.3.44` in the shared runtime loader. A package/version
check alone is never success. Initialization verification never invokes
`SetWords`, `AcceptWaveform`, `FinalResult`, audio ingestion or recognition.

`LocalAsrRecognizer.inspect_readiness() -> bool` is synchronous and worker-only.
Reject invocation from a running asyncio event loop before activation. Return
`False` only for an unsupported decoder (`type(_decode) is not
VoskZipLocalAsrDecoder`). Otherwise acquire BOTH exact `OFFLINE_ASR_MODEL_IDS`
(`vosk-small-en-us-0.15`, `vosk-small-hi-0.22`) with purpose `offline_command`,
then initialize both through that same decoder. Close every acquired lease in
reverse order even on partial acquisition, initialization or cleanup failure.
Return exact `True` only after successful cleanup. Failures raise; preserve a
primary failure and report cleanup failure without leaking model content.

Release owned recognizer/model references before temporary directory cleanup;
the decode caller must not retain its yielded recognizer beyond the scope.
Do not claim forcible native termination or control of external references.
Preserve existing recognition, confidence, grammar and audio-zeroization behavior.

## Process-owned lifecycle

Create `offline/readiness.py` with `OfflineAsrStatusLifecycle` and immutable,
redacted `OfflineAsrStatusSnapshot`. Its public lifecycle/source methods are:

```python
def bind(self, recognizer: object | None) -> None: ...
async def start(self) -> None: ...
async def stop(self) -> None: ...
def snapshot(self) -> OfflineAsrStatusSnapshot: ...
def revalidate(self, snapshot: OfflineAsrStatusSnapshot) -> None: ...
```

Constructor takes the process clock (`now()` and `monotonic()`). Binding retains
the exact selected recognizer, never a second default stack. Unsupported custom
recognizers remain unverified; do not call an arbitrary object's inspection
method. `bind()` changes the binding generation synchronously, invalidates old
evidence and signals the already-owned worker. It starts no task. Loop ownership
must reject cross-loop/cross-thread mutation once running. Same-loop late install
and install-before-start both work. Binding after stop is rejected.

The closed initialization states are `not_configured`, `unverified`, `checking`,
`ready`, `unavailable`, `stale`, `stopped`. Unbound means not configured. A bound
unsupported object means unverified. Only exact `LocalAsrRecognizer` plus
successful inspection produces ready. Ordinary probe failure means unavailable;
exceptions are not public status text. Capture wall time after probe AND cleanup.

Use 300 seconds monotonic validity and refresh after 240 seconds. At refresh
start, replace ready with checking; no old-ready fallback after failure or cancel.
All ordinary completed probes (including failure/unsupported) wait for the next
refresh or binding signal; no busy retry. No configured recognizer waits for bind.
Reject invalid/nonfinite/negative/backwards clock observations. Wall-clock
rollback cannot extend freshness or produce a future observation. Expiry projects
stale while retaining the original source observation timestamp.

One lifecycle task owns at most one thread probe. Stop invalidates immediately,
prevents new probes, signals the task and drains the in-flight worker and cleanup.
Caller cancellation must not detach the probe or allow late publication. Rebind
while a probe runs retains worker ownership until completion, discards the old
result and processes the new generation. Duplicate start fails; stop is safe
before start and idempotent. No hard native timeout is promised. Source tokens
bind the exact source instance, generation and observation identity: equal-looking,
foreign, replaced, expired or tampered tokens do not pass revalidation.

The snapshot exposes `state` and `asr_observed_at`; provenance fields stay private
and redacted. A snapshot is an observation token, not a readiness authorization:
a current stopped/not-configured/stale observation can be revalidated as that
negative state. A ready token that expires before revalidation is rejected.

## Container and read source

`ProductionContainer` constructs one lifecycle from `core.clock`, starts it last
after existing owned lifecycles, and stops/drains it before shared resources.
Start failure cleanup includes it; concurrent stop prevents late startup and
binding. It is not a new mandatory global readiness dependency. The successful
`install_simulated_guest_app` commit binds exactly the recognizer supplied to
the selected engine and workflow; failed composition publishes no binding.

Create `bootstrap/owner_offline_sources.py` with exact frozen/redacted
`OwnerOfflineReadSources(boundary, lifecycle, privacy_authority)`. Boundary is
the same `OwnerApiBoundaryConfig` object as the Reachy/access source and owner
app, lifecycle is the container's exact source, privacy is the same optional
`PrivacyAuthorityStore`. `container.owner_offline_read_sources(boundary)` only
assembles this bundle; it performs no observations or initialization. Both owner
builders require `offline_read_sources`; mismatched boundaries/privacy sources
fail before composition. No fabricated absent lifecycle defaults in production.

## Public GET-only contract

Add `OwnerOfflineStatusView` to `api/operational_read_dtos.py` and its existing
registry. Change only GET `/api/v1/offline` response binding. Preserve the legacy
`OfflineCapabilityView`, all mutation models, prepared-action contracts and POSTs.

Exact required fields:

| Field | Type / invariant |
| --- | --- |
| `state` | `ready`, `privacy_blocked`, `unavailable` |
| `initialization_state` | the seven closed lifecycle states above |
| `offline_asr_available` | strict boolean; true iff initialization ready AND privacy known |
| `privacy_closed` | required boolean or null; unknown is not open |
| `asr_observed_at` | strict aware UTC time of the retained source observation |
| `observed_at` | strict aware UTC time of final synchronous response projection; >= ASR time |
| `prompt_catalog_version` | exact `guest-1` |
| `prompt_tests` | exact ordered `OFFLINE_PROMPT_TEST_REGISTRY` (nine entries) |

Ready initialization with known privacy projects ready/open or
privacy_blocked/closed; every other combination projects unavailable/false.
Presentation metadata never establishes ASR readiness or prompt execution authority.
No worker/generation IDs, paths, exception text, model content, audio or transcript.

## Authenticated reader and terminal revalidation

`OwnerOfflineReader` in `adapters/sqlcipher/owner_offline_views.py` uses the same
production owner passkey authority and rollback-only async UoW pattern as other
owner readers. Validate exact context, household, nonzero IDs, generations,
loopback mode and UTC session bounds. Authorize before source observation and
again after any awaited work; do not hold SQL transactions across worker waits.
GET does not await or schedule the worker at all.

Use an exact frozen, redacted internal `OwnerOfflineReadResult` in
`api/owner_offline_read.py`, with a single synchronous
`finalize: Callable[[], OwnerOfflineStatusView]` callback. The production reader
captures the exact source token and privacy snapshot (process epoch and raw word,
not just the closed bit). It validates before handing back the result. The route
requires the exact envelope, performs its existing final awaited owner-context
revalidation, then calls the finalizer with NO further await. The finalizer
revalidates source/token/freshness and privacy observation, checks current session
time and constructs the strict DTO with the final `observed_at`. Changes deny for
retry; no partial data or broad exception-to-ready fallback. Ordinary errors map
to the existing sanitized unavailable response; cancellation propagates. An
unavailable privacy source can be represented as null only if it remains
unavailable at both bracket reads; malformed privacy observations deny.
Finalizers are single-use, including a failed attempt. Consuming one never grants
the underlying source token external authority.

The route validates exact returned DTO type and strict field reconstruction,
including constructed/mutated objects. The envelope/callback is internal trusted
dependency plumbing, never accepted from HTTP or serialized. Preserve all other
owner route behavior. No unbounded per-request token cache.

## Client and presentation

Generate OpenAPI and TypeScript using existing tools. Match Python's complete
field/state/time/registry validation in the runtime client; reject old GET shapes,
extra fields, missing nulls, coercible booleans and contradictory states.

An independent offline status card shows initialization state, privacy unknown
when appropriate, ASR status observation time and response observation time in EN/HI. Explain
that initialization is not microphone, wake-word or future-turn assurance.
Keep Reachy status visible when offline fails and vice versa. Preserve existing
paired-resource, capability, prompt registry, freshness and prepared-action gates.
Do not enable mutations, add routes or treat ready as authorization.

## Acceptance

- [x] Shared initializer/inspection passes focused RED/GREEN, cleanup and regression tests.
- [x] Owned lifecycle passes race/freshness/stop/cancellation tests with synthetic runtime.
- [x] Strict GET contract/client and unchanged legacy schemas independently reviewed.
- [x] Container/source/reader/real synthetic authenticated HTTP integration passes.
- [x] EN/HI independent UI and existing mutation gates pass console tests/types/lint/build.
- [x] Combined verification, generated drift, baseline preservation and independent final review pass.

No acceptance box implies installation, physical Reachy or full Phase 1 completion.
