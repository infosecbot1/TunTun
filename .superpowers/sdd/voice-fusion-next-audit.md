# Task 19 voice/fusion source checkpoint — 2026-09-20

Scope: bounded root source inspection, not a complete biometric implementation
review or any hardware/model test. No source, manifest or dependency changed.

## Current evidence

The anchor Task 19 (`docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1307`)
requires local voice enrollment/matching, quality calibration, safe fusion,
replay/liveness, governed conversion/runtime, host/distribution gates and household
aggregate evidence. Its original six-person-day estimate is not remaining effort.

`packages/contracts/src/tuntun_contracts/identity.py` defines bounded face/voice
evidence, at most one of each modality, requests and verified/unknown/ambiguous/
conflict decisions. `ports.py:167` exposes `IdentityFusionPort.resolve`. These are
contracts, not implementations. Production references to identity decisions are
consumers in personalized-turn context, offline actions and container code.
`packages/testing/src/tuntun_testing/fake_providers.py:209` has a fake resolver;
scenario fixtures likewise do not provide production fusion.

Targeted current source/file searches found none of Task 19's planned
`voice_enrollment.py`, `fusion.py`, `calibration.py`, `voice_onnx.py`, conversion
tooling or voice quality/fusion/calibration/runtime-distribution tests. No renamed
production `IdentityFusionPort`/`IdentityRequest` producer was found in Core source.
This supports “missing concrete implementation,” not “finished pending hardware.”

The current `models/manifest.yaml` contains only the two Vosk offline-command
entries. It contains no governed ECAPA voice-identity entry. Core dependencies and
the retained lock contain no ONNX Runtime, SpeechBrain or PyTorch stack. No model
archive, conversion result, installed runtime or physical evidence was inspected.

## Implementation versus external gates

The accepted Task 19 decision table already requires Guest on conflict, ambiguity,
poor quality or failed thresholds, with biometrics limited to personalization.
Implementing that accepted behavior is ordinary project work, not automatically a
new product vote merely because the code is missing. It still needs a concrete
calibration/evidence-provenance and active-session integration design; inventing
confidence thresholds or accepting arbitrary caller-created evidence is not a
substitute for that work. A disconnected fusion helper would not complete Task 19.

The accepted plan separately requires owner-approved active-host performance/
correctness evidence and hosted macOS arm64/Intel distribution gates before
promoting Core ONNX dependencies. Governed model artifacts, real calibration,
randomized local phrase verification and replay/genuine-completion gates remain
unverified. No download, activation or real capture is authorized by this audit.

Keep Task 19 in the full delivery scope. The existing first supervised **guest PTT**
entrypoint does not use personalized voice matching/fusion and must not be made to
wait for it. Conversely, the offline guest PTT test cannot prove Task 19 completion.
