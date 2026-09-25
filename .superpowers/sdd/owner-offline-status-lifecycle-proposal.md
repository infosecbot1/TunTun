# Owner offline-ASR status lifecycle proposal

Date: 2026-09-21. This is an implementation proposal, not an implementation or
an installed/native readiness claim. It resolves the remaining ownership and
sequencing choices from `owner-offline-status-design-investigation.md` without
repeating that source audit.

## Chosen shape

Use one process-lifetime `OfflineAsrStatusLifecycle` owned by
`ProductionContainer`. The lifecycle owns an immutable observation source, one
long-lived asyncio worker task, and at most one awaited native initialization
job. `install_simulated_guest_app()` synchronously binds the exact selected
recognizer and signals the worker; it never creates a task. The owner GET only
captures and revalidates retained evidence. It never activates models, imports
Vosk, extracts archives, creates lock files, plays prompts, reads audio, or
refreshes readiness.

The status is informative and must not join global mandatory
`readiness_dependencies`: offline ASR can be unavailable without making the
unrelated owner/cloud process unready.

## 1. Exact noncapturing initialization API

In `apps/core/src/tuntun_core/offline/local_asr.py`, add these synchronous,
worker-only methods:

```python
class VoskZipLocalAsrDecoder:
    def verify_initialization(self, model: ActivatedModelPort) -> None: ...

class LocalAsrRecognizer:
    def inspect_readiness(self) -> bool: ...
```

`VoskZipLocalAsrDecoder.__call__()` and `verify_initialization()` must share one
private context manager:

```python
@contextmanager
def _initialized_recognizer(
    self,
    model: ActivatedModelPort,
) -> Iterator[_VoskRecognizer]: ...
```

That context performs the current exact archive selection, bounded temporary
extraction, runtime load, `vosk.Model(str(model_path))`, and
`vosk.KaldiRecognizer(vosk_model, float(self._sample_rate_hz))` now embedded at
`local_asr.py:186-208`. The audio path enters the context, then performs its
existing optional `SetWords(True)`, `AcceptWaveform`, and `FinalResult` calls.
The verifier only enters and exits it. The verifier must never call
`LocalAsrRecognizer.recognize`, `VoskZipLocalAsrDecoder.__call__`, `SetWords`,
`AcceptWaveform`, or `FinalResult`, and it receives no audio object.

`LocalAsrRecognizer.inspect_readiness()` has closed behavior:

- Return `False` only when its exact bound decoder is not a
  `VoskZipLocalAsrDecoder`. A custom/callable decoder cannot inherit the default
  Vosk stack's evidence.
- Otherwise acquire both `OFFLINE_ASR_MODEL_IDS`, in declared order and with
  exact `OFFLINE_ASR_PURPOSE`, before initializing either. This uses the exact
  registry retained at `local_asr.py:102-105`, not a reconstructed default or a
  manifest-only reader.
- Call the bound decoder's `verify_initialization()` for both acquired models.
  Return `True` only after both native recognizers were constructed and all
  cleanup succeeded.
- Activation, archive, import, native-model, native-recognizer, temporary-dir,
  or lease-close failure raises. The lifecycle maps every such failure to
  unavailable without storing/logging exception text, paths, or model content.
- Close every acquired model in reverse order on every branch. If the second
  activation fails, close the first. Try all closes; any cleanup failure prevents
  success. If initialization and cleanup both fail, preserve the initialization
  exception as primary and attach only a fixed cleanup code.

The shared context releases Python references to the recognizer and model before
leaving `TemporaryDirectory`; failure to remove the temporary directory is a
probe failure. Vosk exposes no explicit close contract here, so the claim is
limited to reference release plus verified temporary-directory cleanup, not
universal immediate native-memory destruction. Activation's shared lock-file
creation and temporary extraction are lifecycle producer effects, never GET
effects.

A manifest, dependency declaration, imported module, callable API, or successful
model activation without native `Model` and `KaldiRecognizer` construction can
never yield ready.

## 2. Lifecycle/source interfaces

Add an internal module such as
`apps/core/src/tuntun_core/bootstrap/offline_status.py` with:

```python
@dataclass(frozen=True, slots=True, eq=False)
class OfflineAsrStatusSnapshot:
    binding_generation: int
    configured: bool
    phase: Literal[
        "not_configured", "unverified", "checking", "ready",
        "unavailable", "stopped",
    ]
    models_verified: bool
    runtime_initialized: bool
    asr_observed_at: datetime
    fresh_until_monotonic: float | None

class OfflineAsrStatusLifecycle:
    def bind(self, recognizer: object | None) -> None: ...
    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    def snapshot(self) -> OfflineAsrStatusSnapshot: ...
    def revalidate(self, snapshot: OfflineAsrStatusSnapshot) -> OfflineAsrStatusSnapshot: ...
```

Snapshots are channel-minted identity capabilities: `eq=False`, exact-type
checked, and revalidation requires `self._observation is snapshot`, the same
binding generation, a non-stopped lifecycle, and—when ready—fresh monotonic
time. Callers never supply or compare generations. Expired ready evidence maps
to stale/unavailable without mutating the retained observation and retains its
original `asr_observed_at`.

Use these fixed initial policy values so tests and behavior are determinate:

- ready validity: 300 monotonic seconds;
- normal refresh begins after 240 seconds;
- unavailable retry: 60 seconds;
- during every check, publish `checking` immediately, which projects as
  unavailable; do not keep serving the previous ready result;
- wall time is sampled only for the observation timestamp; expiry and scheduling
  use monotonic time exclusively.

Every published transition creates a new immutable observation object. Success
is published only after `inspect_readiness()` returns `True` and all resource
cleanup is complete. Failure/cancellation never restores an earlier ready
observation.

## 3. One owned worker and native cancellation

`start()` creates exactly one named lifecycle worker and returns without waiting
for the potentially expensive first probe. The worker serially handles bind,
initial check, periodic refresh, failure retry, and stop wakeups. There is never
more than one initialization in flight.

Run `inspect_readiness()` through one executor future directly awaited by the
worker. Shield and retain that future. If the asyncio worker is cancelled while
native initialization is running, continue awaiting/observing the same future
until `inspect_readiness()` has finished its cleanup, then propagate
cancellation. Python cancellation must never be described as stopping Vosk.
No timeout may publish failure while native work continues detached. A hard
native deadline would require a separate process and is not part of this change.

`stop()` ordering is exact:

1. Mark stopping, advance binding authority, publish `stopped`, and set the wake
   event so no new check begins.
2. Do not cancel an in-flight native future. Await the single worker until that
   future and its model/temp cleanup finish; suppress its late result because the
   captured generation is stale.
3. Observe the worker result, clear the worker reference, and retain the stopped
   observation. A cancelled caller must not abandon this drain; use the existing
   shield/uninterrupted-cleanup pattern.

`ProductionContainer.stop()` stops this lifecycle first, before timer, privacy,
foundation/Reachy, identity, storage, or process-lease teardown
(`container.py:3056-3090`). This ensures a probe cannot retain model descriptors
or temp/native resources while lower dependencies close.

## 4. Install/start/rebind sequencing

Create the lifecycle/source with the container and retain it in an explicit slot;
owner read composition receives its read facade directly. Do not discover it by
walking engine private attributes.

At the successful end of synchronous `install_simulated_guest_app()`:

1. Finish engines, workflow, app, route inventory, and the immutable installed
   value (`container.py:3262-3343`). No status binding exists if any of those
   operations fails.
2. Call `offline_status.bind(offline_recognizer)` with the exact selected object
   already supplied to both the engine and workflow (`:3271-3299`). `bind()` is
   synchronous, contains no native/file work, increments authority, publishes
   `unverified` (or `not_configured` for `None`), then sets the lifecycle wake
   event.
3. Assign `self.simulated_guest_app = installed` and return (`:3344-3345`). Since
   there is no await in this sequence, a started worker cannot run between bind
   and the installation commit. `bind()` must validate before changing state and
   must not fail after publication.

If installation occurs before container start, the binding and wake remain
pending; `start()` creates the worker and consumes them. If installation occurs
after start, the same synchronous event wakes the existing worker—no task is
spawned by the installer. A different rebind immediately invalidates any prior
snapshot/result. A same-object bind is idempotent. A rebind during native work
cannot cancel that work; the old generation's result is discarded after cleanup,
then the worker checks the new binding. Binding after stop is rejected before
state change.

Start the status lifecycle last in `ProductionContainer.start()`, after mandatory
identity/foundation/privacy/timer lifecycles (`container.py:2979-3011`). Its
worker infrastructure starts even when no guest recognizer is configured; the
state remains not-configured until a late bind. Probe failure changes only the
offline status, not container startup readiness.

## 5. Strict GET-only status envelope

Use a new GET-only response DTO rather than overloading the old single
`updated_at` meaning:

```python
class OfflineCapabilityStatusView(OperationalRouteModel):
    state: Literal["ready", "privacy_blocked", "unavailable"]
    offline_asr_available: bool
    prompt_catalog_version: PromptVersion
    prompt_tests: tuple[OfflinePromptOptionView, ...]
    asr_observed_at: AwareDatetime
    checked_at: AwareDatetime
```

`asr_observed_at` is the retained lifecycle observation time (bind/check
start/check completion/stop as appropriate). For an expired ready observation,
it remains the old successful initialization time. `checked_at` is sampled once
when the GET reader captures capability plus privacy authority. It is response
observation time, not proof that ASR was reinitialized then. Repeated GETs may
advance only `checked_at`; they never advance `asr_observed_at` or refresh the
source.

Keep all legacy mutation DTOs and action schemas—including
`OfflinePromptTestRequest` and `offline.prompt_test`—unchanged. The GET returns
static prompt metadata only and never invokes prompt playback/testing.

The internal reader returns an exact frozen finalizer envelope, not a public
generation token, a per-request token-map key, or a prematurely finalized DTO.
Place this internal route seam in `api/owner_offline_read.py`:

```python
@dataclass(frozen=True, slots=True)
class OwnerOfflineReadResult:
    finalize: Callable[[], OfflineCapabilityStatusView] = field(repr=False)
```

The specialized offline route flow is:

1. The production reader performs pure capture: exact owner/household check,
   `offline_status.snapshot()`, `privacy_authority.state_snapshot()`, and static
   prompt projection. It closes those exact private values into `finalize` and
   returns an exact `OwnerOfflineReadResult`. No await, producer effect, or public
   authority value is involved.
2. The route exact-type validates the envelope, then awaits the existing terminal
   owner-session revalidation.
3. With no further await, call `finalize()`. It revalidates the exact ASR snapshot
   identity/binding/freshness and exact privacy epoch/raw-word/generation, samples
   `checked_at`, projects the DTO, and strict-validates that the result is the
   exact `OfflineCapabilityStatusView` type.
4. Return that DTO immediately. The callback is single-use so the captured
   authority cannot be reused after publication.

Do not compare only public booleans/timestamps. The private closed-over snapshots
are what close the await race. Unknown/invalid privacy authority makes the read
source unavailable. Privacy closed maps a fresh ready ASR observation to
`privacy_blocked`; it cannot upgrade unverified/unavailable ASR. This requires a
specialized offline read helper rather than the current generic reader path at
`api/routes/owner_reads.py:174-185` / `api/owner_reads.py:290-303`.

## Alternatives considered

1. **Recommended: synchronous bind + one lifecycle worker.** Preserves the
   synchronous installer, handles pre-start and late install uniformly, and
   provides exact cancellation/drain ownership.
2. **Make guest installation async and await initialization.** Simpler immediate
   sequencing, but cascades through existing synchronous callers, makes a large
   native probe part of installation latency, and conflates capability failure
   with app composition failure.
3. **Probe lazily in GET or trust manifest/import evidence.** Rejected. The first
   performs filesystem/native producer effects on an owner read and can block the
   event loop; the second never proves either model/native recognizer initializes.

Retaining prepared native models for turns was also rejected for this increment:
it changes memory, concurrency, update, and teardown behavior beyond a status
source.

## Focused tests

- `tests/unit/offline/test_local_asr_defensive.py`: prove both decode and verifier
  use the same initializer; verifier constructs `Model` and `KaldiRecognizer` at
  the configured rate twice and never calls SetWords/audio/final result. Cover
  Model failure, recognizer failure, temp cleanup failure, and reference cleanup.
- `tests/unit/offline/test_local_asr.py`: exact two IDs/purpose, acquire-both-before-
  initialize order, partial activation cleanup, reverse close on every path,
  cleanup failure blocks success, and custom decoder returns `False` without
  invoking it.
- New lifecycle unit tests with fake wall/monotonic clock and fake executor:
  pre-start bind, late bind wake, one check maximum, checking projection,
  240-second refresh, 300-second stale boundary, 60-second retry, backwards wall
  clock, rebind during check, stale-result suppression, stop drain, repeated
  cancellation, and no worker/future/resource left unobserved.
- `tests/integration/identity/test_production_container_wiring.py`: exact selected
  recognizer is bound only after successful installation; it is the same object
  in linear/LangGraph engines and workflow; failed install publishes no binding;
  custom injection never borrows default evidence; cover install-before-start,
  synchronous install-after-start, and offline stop before dependent lifecycles.
- Owner reader/route tests: GET tripwires prove no activation/import/extraction/
  recognize/audio/prompt/listener/download operation; validate all projection
  rows; `asr_observed_at` stability and advancing `checked_at`; expiry preserves
  the old ASR time; ASR rebind/freshness or privacy generation changes during the
  final owner await reject the envelope. Contract tests update only the GET DTO;
  legacy mutation DTO/OpenAPI schemas remain byte-for-byte stable.

No tests, native runtime, model activation, extraction, audio, network, database,
Keychain, provider, listener, or hardware operation was run for this proposal.
