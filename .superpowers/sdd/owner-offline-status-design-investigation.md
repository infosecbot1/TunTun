# Offline owner status: source investigation and proposed minimal design

2026-09-21. Read-only source investigation; no runtime, model, audio, network,
database, or dependency operation was executed. This document is a recommendation
for the parent-owned spec and plan, not an implementation or installed-readiness
claim. All source references below are repository-relative.

## Recommendation

Use a capability source bound to the **exact installed guest recognizer**, with
an owned lifecycle check that exercises the decoder's existing model/runtime
initialization without audio. Retain the result and its actual observation time;
make the owner GET a pure projection of that evidence. A manifest, an installed
package, a callable decoder, or an imported Vosk module is insufficient for ready.

The lifecycle check can genuinely establish that both governed archives verify,
extract under the configured limits, load as Vosk models, and construct their
recognizers at the configured sample rate. It does not establish acoustic quality,
microphone/wake readiness, permissions for actions, prompt playback, or that a
future allocation/turn cannot fail. Describe ready as **ASR initialization verified
as of the observation**, never as an end-to-end turn guarantee.

There is a necessary distinction: the owner read is read-only, but meaningful
initialization of the current ZIP-backed decoder requires temporary extraction
and native allocation. If the entire observation producer is required to perform
zero filesystem writes, full initialization readiness is not obtainable from the
current decoder; its model/runtime substate must remain unverified. This is a
concrete effect to name in the spec, not a reason to label routine ownership/API
choices as major decisions.

## Facts and ownership

- `offline/local_asr.py:81-105` retains the exact registry and decoder in
  `LocalAsrRecognizer._registry/_decode`. Its only existing observation of model
  availability is inside `recognize()` after audio ingestion (`119-129`). Both
  `vosk-small-en-us-0.15` and `vosk-small-hi-0.22`, purpose `offline_command`, are
  mandatory (`19-20`, `125-126`).
- `bootstrap/container.py:3125-3128` constructs that recognizer from the selected
  registry/decoder. `install_simulated_guest_app` also accepts an injected
  recognizer (`3177`); the selected object is passed to both engines and the
  workflow (`3253`, `3264`, `3278`). Retain this final selected object at the
  successful installation commit (`3326`), not a second default registry or
  recognizer. Publish no binding if later composition fails. An injected custom
  recognizer cannot inherit the default Vosk stack's evidence.
- `ProductionContainer.__slots__` (`2026-2059`) lacks an offline capability
  source. `SimulatedGuestComposition` and `InstalledSimulatedGuestApp`
  (`1295-1328`) also lack one. Adding an explicit source/binding is the small
  missing composition seam; owner code should not traverse engine private fields.
- Guest installation is independent of `ProductionContainer.start()`
  (`2961-3036` versus `3163-3327`). The production live-cloud startup shown in
  `bootstrap/installed_live_cloud_production.py:566-581` starts a container
  without installing a guest ASR stack. Do not manufacture an offline runtime
  simply because a production container or prompt catalog exists. Account for
  guest installation before or after the container has started.
- `services/models/registry.py:650-711` loads manifest data only. Activation
  (`723-777`, `790-839`) validates purpose, owned paths, recovery marker,
  publication commit, exact file inventory, mode and content hashes, and returns
  caller-owned descriptors. This is strong governed-file evidence, not native
  model loading. The two default archives total 85,664,776 bytes
  (`resources/model-manifest.yaml:17-19,35-37`).
- **Activation is not strictly filesystem read-only:** `OwnedDirectory.lock`
  opens the lock file with `O_RDWR | O_CREAT` even for a shared lock
  (`services/models/fs.py:497-515`). Activation permits a 30-second lock wait
  (`registry.py:735-739`). Neither fact belongs on an owner GET's event loop.
- `ActivatedModel.all_files_verified` rehashes retained descriptors
  (`registry.py:529-535`, `418-437`). It does not prove that a newly opened path
  still selects those descriptors, or that the publication/recovery state is
  unchanged. A retained lease cannot by itself prove readiness of the current
  recognizer, which reacquires models each turn.
- `VoskZipLocalAsrDecoder.__call__` performs import, bounded ZIP extraction,
  `vosk.Model(path)`, and `KaldiRecognizer(model, sample_rate)` before audio calls
  (`local_asr.py:186-208`). `_load_vosk_runtime` only checks callable entry points
  and optionally changes global log level (`225-237`); this is not model-ready
  proof. The declared dependency is `vosk==0.3.44`
  (`apps/core/pyproject.toml:20`, `registry.py:45,173-180`).
  No installed-distribution version check is performed by that loader. The
  implementation should keep declared runtime, observed distribution version,
  import/API validity, and successful native initialization distinct; enforce the
  governed exact runtime in the shared initialization seam if claiming that
  bound. Distribution metadata alone is still not proof of loadable native
  libraries or usable models.

## Minimal concrete internal API

Names are illustrative; keep the owner DTO unchanged.

1. Factor `VoskZipLocalAsrDecoder._initialized_recognizer(model)` into an owned
   context manager used by both the existing `__call__` and a new
   `verify_initialization(model)` method. It shares the exact runtime loader,
   archive selection, extraction bounds, sample rate, `Model`, and
   `KaldiRecognizer` construction. The verifier enters/exits the context only.
   It never calls `__call__`, `recognize`, `SetWords`, `AcceptWaveform`, or
   `FinalResult`; optional word setup remains in the audio path. Probe and turn
   must not use separate initialization implementations or substitute defaults.
2. Add `LocalAsrRecognizer.inspect_readiness()` (synchronous worker-only API),
   which verifies both governed model leases from its own registry and passes
   each lease to its own decoder's explicit initialization verifier. A decoder
   without that supported verifier yields unverified/unsupported, never ready.
   Acquire both leases before initialization; close all acquired leases even if
   the second activation, initialization, or cleanup fails. A failure of cleanup
   prevents publication of success. No transcript, audio, paths, exception text,
   or model content enters the observation.
3. Add an `OfflineCapabilitySource` owned by the installed guest composition,
   retained by the production container and supplied explicitly to owner-read
   composition. Expose only `snapshot()` and `revalidate(snapshot)` to readers;
   lifecycle-only `start()/refresh()/stop()` invoke the exact recognizer's check.
   Use an immutable internal observation with `binding_generation`,
   `configured`, `model_evidence`, `runtime_evidence`, `status`, `observed_at`,
   and a monotonic freshness deadline. Suggested closed evidence values:
   models `unknown/verified/unavailable`; runtime
   `unknown/initialized/unavailable`; status
   `not_configured/unverified/checking/ready/unavailable/stale/stopped`.
4. Record a genuine initial composition observation when the source is created
   and another when a selected recognizer is successfully bound. A binding is
   configuration evidence, with unknown models/runtime. Record probe completion
   time after verification and cleanup finish. Expose that source timestamp as
   `updated_at`, explicitly meaning the represented observation's as-of time;
   it is not last-change time or request time. Preserve that time on repeated
   GETs. For expiry-derived unavailable, retain the original observation time
   (the timestamp identifies the stale evidence, not a fabricated failure time).

The smallest implementation keeps initialization resources scoped to each probe,
then retains only evidence. It does not introduce a model cache or change the
audio path's per-turn activation behavior. Retaining loaded models and sharing
them with turns could improve latency and strengthen ownership later, but brings
concurrency, memory, teardown, and model-update behavior beyond the minimum.

## Lifecycle, freshness, and boundaries

- Register the source only after successful guest installation. An installation
  before process startup is checked by the owned startup lifecycle. A late
  installation needs an explicit awaited lifecycle bind/start hook in its
  caller, or an already-owned supervisor that notices the new generation;
  synchronous `install_simulated_guest_app` must not spawn an unowned task.
- Run native initialization in one owned worker, at most one check in flight.
  Missing models/runtime is a capability failure; it should not newly make
  unrelated process/cloud readiness fail. Keep it out of global mandatory
  `readiness_dependencies` unless the surrounding product explicitly requires
  offline ASR for all service operation.
- Use an explicit bounded freshness policy. A concrete initial choice is a
  five-minute validity interval with a lifecycle refresh before expiry; make
  this named policy testable with fake monotonic time. Exact duration is a
  routine tuning choice, not evidence that files cannot change. A startup-only
  version must become stale on expiry and only recover after another owned
  check; it must not remain ready for the entire process merely by default.
- Invalidate on binding/decoder/registry generation change, stop, known model
  install/recovery change, and a reported initialization failure. Recheck on
  startup/rebind/owned refresh. File mutation outside these controlled paths is
  detected at the next governed recheck, not synchronously by a pure GET.
  Consequently this is bounded-age, as-of evidence, not a filesystem monitor.
- During refresh, publish checking/unverified, or preserve the previous ready
  observation only while it remains unexpired and the generation is unchanged.
  Pick one rule in the spec; conservative checking -> unavailable is simpler.
  Failed or cancelled checks must not restore an old ready result. A late
  worker result cannot publish after stop or generation replacement.
- Python thread cancellation does not stop native initialization. Await/drain
  the owned worker and its resource cleanup; never assume a timeout cancels
  Vosk. If a hard native-load time bound is required, a separate process and its
  termination/cleanup protocol would be an additional design, not a property of
  `asyncio.to_thread`. No new listener or recording task is needed.
- Startup probing may use the existing governed activation API and its lock
  creation as an explicitly named runtime effect. If lock creation is unwanted,
  add a narrow existing-lock-only `O_RDONLY` shared-lock acquisition preserving
  filesystem validation; absent/unsafe/busy locks fail closed. Do not copy a
  weaker path-based hash check into owner code.

## Closed owner projection

`OfflineCapabilityView` admits only ready/true, privacy_blocked/true, and
unavailable/false (`api/operational_dtos.py:151-174`). Internal distinctions stay
in the source; do not add accidental open-string states to the DTO.

| Source observation | Privacy authority | DTO state / ASR flag |
| --- | --- | --- |
| no configured recognizer | any | unavailable / false |
| configured, never checked or unsupported custom decoder | any | unavailable / false |
| checking, stale, stopped, generation mismatch | any | unavailable / false |
| either model unverified/missing/invalid or runtime import/init fails | any | unavailable / false |
| both governed models verified and initialized, fresh same binding | known open | ready / true |
| same verified availability | known closed, if explicitly defined as blocking ASR use | privacy_blocked / true |
| verified availability but required privacy source unknown/invalid | unknown | fail source unavailable; do not invent a privacy result |

No privacy closure can upgrade unverified models to privacy_blocked/true. If this
route is defined to report only ASR capability independently of privacy, omit the
privacy join and never emit privacy_blocked; choose and document the semantic
once. If joined, its coherent source observation must cover both capability and
privacy generation, including observation time. Do not present the ASR check's
old timestamp as the time of a newly sampled privacy transition.

Use the existing static prompt registry only for presentation. Preserve exact
DTO enforcement and post-await owner revalidation at
`api/routes/owner_reads.py:176-187`. Revalidate source generation/freshness after
any awaited operation too; owner authentication revalidation does not validate
capability freshness. If no valid source observation exists, preserve the current
source-unavailable error rather than filling timestamps with `clock.now()`.

## Alternatives and their actual evidence

| Alternative | What it proves | Limitation |
| --- | --- | --- |
| Registry/package inventory | configured IDs and declared runtime dependency | no usable files/native load; never ready |
| GET worker governed file verification plus runtime import | current verified archive bytes, runtime import/API shape | does not prove Vosk model load; costs 85.7 MB hashing plus lock waits; current activation can write lock files |
| Recommended owned initialization probe + retained snapshot | exact configured stack can verify/extract/load both models and construct recognizers as of a bounded-age observation | temporary disk/native resources; potential changes after observation; owned refresh required |
| Observation retained from real authorized turns | actual decoding path succeeded at that time | no initial readiness before first turn; success must bind both models/config; cannot trigger a turn for status |
| Retained prepared models used by both readiness and turns | readiness describes the resources actually used later | larger runtime cache/teardown/concurrency change; still no microphone or accuracy guarantee |

A file-verifying GET can supplement retained successful initialization evidence
by checking the same revision/hash binding; it cannot replace that initialization
evidence. TTL, file metadata, and callable APIs are not substitutes for native
model initialization either.

## Focused verification plan for implementation

- Extend `tests/unit/offline/test_local_asr_defensive.py:194-240`: the existing
  fake Vosk runtime already records model/recognizer/audio calls. Prove shared
  initialization uses configured rate/limits and calls neither audio nor final
  result methods; prove import success + failing Model/KaldiRecognizer stays
  unavailable. Verify temp directory/native-reference lifetime and cleanup on
  every failure branch without loading real Vosk.
- Extend `tests/unit/offline/test_local_asr.py:99-113,236-256`: both exact IDs
  and purpose required; partial acquisition closes the first lease; both models
  must initialize; arbitrary callable decoder has no ready proof. Existing
  synthetic tests establish logic, not installed machine model readiness.
- Add source lifecycle tests with fake clocks/workers: initial unverified state,
  success observation timestamp, repeated GET stability, expiry, refresh failure,
  rebind/stop during pending check, late completion suppression, cancellation
  draining, no leaked worker/leases/temp files, and backwards wall-clock changes
  not extending monotonic freshness.
- Extend `tests/integration/identity/test_production_container_wiring.py:1384-1425`
  to prove the source observes exactly the recognizer supplied to both workflow
  variants, including custom injection and unsuccessful installation. Cover
  install-before-start and install-after-start. No second manifest/default
  recognizer may be created by owner reads.
- Add projection tests for every row above, with static prompts present in every
  negative case. Extend existing DTO matrix tests
  (`tests/contract/test_owner_operational_dtos.py:348-382`) only if needed to
  establish additional projector behavior, not to repeat unchanged validation.
- At the owner route seam install tripwires for recognition, audio ingestion,
  decoder calls, model activation, import/extraction, download/install, provider
  calls, playback, and listener creation: none may run during GET. Prove existing
  post-await owner revalidation and source-generation revalidation still reject
  revoked/stale results.
- If adding a strictly read-only registry inspection seam, reuse the governed
  filesystem test cases (`tests/security/test_model_governance.py`, especially
  activation descriptor binding and invalid-file cases around `713-854`), and
  assert no `O_CREAT`, write/truncate, mkdir, chmod, or recovery/install operation.

No synthetic or installed-runtime tests were run for this investigation; source
reading was sufficient to determine the above contracts and limitations.
