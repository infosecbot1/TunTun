# Wake Playback Forced-Command and Entrypoint Slice

## Goal

Add a distinct, signed, generation- and turn-bound `run_wake_playback` forced-command route that leaves stdin open for the subsequent playback-only binary protocol, while preserving `run_wake` as a one-frame capture handoff that requires EOF.

## Global constraints

- Use TDD and record the exact RED failure before production changes.
- Do not access hardware, network, Keychain, providers, or `/opt`.
- Existing `run_ptt` and `run_wake` behavior and legacy active bundles must remain usable.
- New bundles always emit a dedicated `wake_playback_entrypoint`; a legacy manifest lacking it must fail closed only when `run_wake_playback` is requested.
- Request `expected_state_generation` is the exact captured handoff/deployment generation; do not add a duplicate generation payload field.
- `run_wake_playback` is valid only for an active `reachy_local` deployment.
- Errors and CLI stderr remain content-free.

## Required wire contract

- Core enum value: `DispatchVerb.RUN_WAKE_PLAYBACK = "run_wake_playback"`.
- Request payload is exactly `{ "turn_id": "<canonical-lowercase-UUID>" }`.
- Dispatcher response payload is exactly `{ "input_mode": "reachy_local", "ready": true, "turn_id": "<same canonical UUID>" }`.
- Core does not half-close stdin for `RUN_PTT` or `RUN_WAKE_PLAYBACK`; it continues to half-close for `RUN_WAKE` and all non-duplex verbs.
- The new verb uses the existing long child-ready response timeout, but no wider write timeout.
- A lost/uncertain dispatch is non-resumable; status reconciliation may report state but cannot reattach to stdio.
- Dispatcher stdin parser allows bytes after the request only for `stage`, `run_ptt`, and `run_wake_playback`; `run_wake` still requires immediate EOF.

## Dedicated Edge entrypoint

- Add `apps/edge/src/tuntun_edge/cli/wake_playback.py` with `main()` and `wake_playback()`.
- Its exact private argv is: `--turn-id`, `--state-generation`, `--active-bundle-sha256`, `--executable-path`, `--executable-sha256`.
- Add a typed invocation/parser and binding validator in the existing Edge bootstrap boundary. It must reject missing/extra/legacy `--input-mode` arguments and require the active deployment's `PttInputMode.REACHY_LOCAL` before any SDK/runtime construction.
- A runtime factory may be injected in tests. The child-ready ACK is emitted only after invocation parsing, deployment/executable binding, and runtime construction succeed, immediately before awaiting the runtime.
- Until the next slice supplies the real capture-free runtime, the production factory must fail closed clearly and content-minimally; tests must not introduce any microphone/capture object.

## Signed bundle/dispatcher binding

- New manifest field: `wake_playback_entrypoint = ["bin/python", "-m", "tuntun_edge.cli.wake_playback"]`.
- The builder and dispatcher import-chain validators require `tuntun_edge/cli/wake_playback.py` with callable `main` and `wake_playback` and a main guard.
- When present, all PTT/wake/wake-playback entrypoints use the same validated executable.
- Manifest parsing remains backward compatible for legacy bundles without `wake_playback_entrypoint`; only `_handle_run_wake_playback` requires it.
- Dispatcher exec argv adds `--turn-id <canonical UUID>` before the existing private binding arguments.

## Tests

Add or extend focused tests for:

1. private invocation exact parsing, duplicate/extra/missing args, noncanonical UUID, bounds, and deployment/bundle/executable drift before SDK/runtime creation;
2. ready ACK ordering and generic stderr on construction/run errors;
3. builder output and real wheel import-chain verification;
4. dispatcher happy path exact response/argv/module;
5. invalid/missing/extra/noncanonical turn payload; inactive/stale/terminal-toggle deployments;
6. queued child input preserved after dispatcher request for `run_wake_playback`;
7. `run_wake` still rejects trailing bytes and retains one-frame+EOF semantics;
8. legacy manifest existing verbs pass while new verb rejects;
9. Core response mismatch for turn/mode/extra keys and exact stdin/timeout behavior;
10. uncertain new-verb reconciliation is explicitly non-resumable.

Run all touched unit/CI suites, existing `run_ptt`/`run_wake` subsets, Ruff format/check, strict mypy for production sources, Python 3.11 parse/compile checks where relevant, and `git diff --check`. Commit only this slice.
