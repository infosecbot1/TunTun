# Reachy A0.5 Supervised PTT Runbook

This runbook covers the disposable Reachy A0.5 push-to-talk and wake loops and their
offline preparation, deployment, removal, and evidence surfaces. It is diagnostic
operator guidance for gated supervised paths only. It is not evidence that physical
Reachy operation, the full POC, Phase 1, wake-word operation, formal acceptance, or
decommissioning is complete.

No command in this runbook proves physical completion by itself. Any output from these
commands is only one input to later owner-held hardware, live-cloud, removal,
decommission, daemon-health, and Phase 1 acceptance evidence.

Do not add actual hostnames, addresses, usernames, owner paths, keys, secrets, Keychain
labels, or household identifiers to this file. Use opaque placeholders in operator notes.

## Mode Matrix

Compiled/composed does not mean enabled. The default matrix stays closed before gates so
unsupported cells fail with `unsupported-talk-mode` before Keychain, budget, audio,
network, SSH, simulator, or hardware effects. The same code can compose additional cells
when the caller supplies current gates.

| Mode | Transport | Default state | Gated state | Input owner | Status |
| --- | --- | --- | --- | --- | --- |
| `fake` | `simulated` | available | available | Core terminal toggle | `task5_fake_simulated_only` |
| `fake` | `ssh` | closed | available only with active Reachy A0.5 deployment plus hardware opt-in | active deployment `ptt_input_mode` | `reachy_a05_deployment_active` |
| `live-cloud` | `simulated` | closed | available only with the live-cloud gate plus live-cloud opt-in and owner confirmation | Core terminal toggle with owner-supplied WAV | `live_cloud_gate_active` |
| `live-cloud` | `ssh` | closed | available only with both active Reachy A0.5 deployment and live-cloud gate, plus both opt-ins and owner confirmation | active deployment `ptt_input_mode` | `reachy_a05_deployment_and_live_cloud_gate_active` |

SSH talk follows the active deployment's `ptt_input_mode`. `accepted` capability with
local capture and stop input uses `reachy_local`. `conditional_mac_key` with
`local_input_unavailable` uses `core_terminal_toggle`. In the conditional path, the
Reachy-local input is unavailable and the Core terminal toggle owns PTT even though the
transport is SSH.

The live-cloud gate is a current resource/admission gate, not a generic cloud switch. The
live-cloud gate may read installed Keychain/database state while evaluating current
resources. The CLI still requires `TUNTUN_ALLOW_LIVE_CLOUD=1` plus an interactive owner
confirmation before provider use. Provider composition, budget reservation, provider
network, and turn audio/SSH effects occur only after mode gates, opt-ins, and interactive
owner confirmation pass. The SSH transport requires `TUNTUN_ALLOW_REACHY_HARDWARE=1`
before building a physical runtime.

## Always-Offline Checks

Run one SDK-free fake simulated turn:

```bash
.venv/bin/tuntunctl talk --mode fake --transport simulated
```

Run the Edge simulator directly. This command reserves stdout for binary PTT frames:

```bash
.venv/bin/tuntun-edge simulate-ptt --turn-id 81000000-0000-4000-8000-000000000001 --input-mode core_terminal_toggle
```

Validate an owner-prepared A0.5 preparation descriptor without publishing preparation
intent, opening SSH, querying hardware, or touching provider credentials. The input must
be an absolute owner-private `0600` file:

```bash
.venv/bin/tuntunctl reachy prepare-a05 --input <owner-private-absolute-prepare-a05.json> --dry-run
```

Build the offline bundle from the two previously built pure Tuntun project wheels and an
operator-supplied runtime package manifest. The Reachy SDK and native/media dependency
closure remain in the commissioned onboard `/venvs/apps_venv`; they are not copied into
the Tuntun bundle. This command must not download, transfer, query the Reachy host,
inspect local installed packages, compile native/support dependencies, or access
credentials:

```bash
.venv/bin/python scripts/build_reachy_a05_bundle.py \
  --wheel dist/tuntun_contracts-0.1.0.dev0-py3-none-any.whl \
  --wheel dist/tuntun_edge-0.1.0.dev0-py3-none-any.whl \
  --out var/hardware/reachy-a05-bundle.zip \
  --runtime-python-executable /venvs/apps_venv/bin/python3 \
  --source-commit <40-hex-commit> \
  --capability-report-sha256 <64-hex-digest> \
  --commissioning-state-sha256 <64-hex-digest> \
  --runtime-inventory-sha256 <64-hex-digest> \
  --runtime-package-manifest var/hardware/reachy-a05-runtime-packages.json \
  --dispatcher-sha256 <64-hex-digest>
```

`--runtime-package-manifest` is an offline, operator-supplied JSON file sourced from the
same reviewed target runtime inventory used to compute `--runtime-inventory-sha256`. The
current canonical closed runtime package list is `python`, `reachy-mini`, and
`websockets`. If a separate bundle change expands the closed list, update this runbook and
its contract test in the same integration. The manifest must contain exactly this shape
and package order:

```json
{
  "runtime_packages": [
    {"name": "python", "version": "<python VersionToken from runtime.python_version>"},
    {"name": "reachy-mini", "version": "<reachy-mini VersionToken from runtime.sdk_version>"},
    {"name": "websockets", "version": "<websockets VersionToken from the reviewed inventory>"}
  ]
}
```

Each `version` must use the same ASCII `VersionToken` grammar as commissioning state
(`^[A-Za-z0-9][A-Za-z0-9._+!-]{0,63}$`) and must not contain `xn--` in any case. The
runtime inventory digest is the SHA-256 of
`canonical_mapping_bytes({"runtime_packages": <that exact ordered array>})`. If the
reviewed offline inventory is missing, fail closed rather than guessing versions or
hashes.

The builder accepts exactly the `tuntun_contracts` and `tuntun_edge` `py3-none-any`
wheels. In particular, it rejects extra `numpy`, `onnxruntime`, Reachy SDK, or support
wheels so the project bundle cannot shadow the commissioned onboard dependency closure.

On the production Reachy Linux target, the dispatcher expands the two governed project
wheels into a unique owner-private import snapshot, fsyncs it, freezes files to `0400`
and directories to `0500`, and revalidates every path, mode, size, and digest immediately
before launch. It separately opens and validates the commissioned
`/venvs/apps_venv/lib/pythonX.Y/site-packages` directory without following symlinks. The
child runs with Python `-S` and a two-entry, descriptor-bound `PYTHONPATH`: the Tuntun
snapshot first and the commissioned Reachy site-packages second. User site-packages,
ambient `PYTHONPATH`, the current directory, and other system locations remain excluded.
The dispatcher holds the project snapshot lease until the direct child exits and removes
the snapshot afterward; a later launch scavenges unlocked crash remnants. This is an
owner-account boundary, not protection from malicious code already executing as the same
Reachy OS account, which can modify that account's commissioned environment.

Inspect the built bundle descriptor without SSH or hardware I/O:

```bash
.venv/bin/tuntunctl reachy deploy-a05 --bundle var/hardware/reachy-a05-bundle.zip --dry-run
```

The wake operator entrypoint is `tuntun_edge.cli.wake` inside the admitted bundle. It has
no public operator parameters: direct `tuntun-edge wake` runs fail closed unless the
forced dispatcher launches the module with its private active-generation, active-bundle,
executable-path, and executable-digest binding arguments. Shutdown uses exit code `130`
for keyboard interrupt and `70` for content-free runtime rejection.

Validate removal and decommission gates without SSH, hardware I/O, or completion claims:

```bash
.venv/bin/tuntunctl reachy remove-a05 --bundle-sha256 <64-hex-bundle-sha256> --dry-run
.venv/bin/tuntunctl reachy decommission-a05 --dry-run
```

## Active Commissioning And Deployment

Active A0.5 deployment is an attended, supervised operation. It requires current
owner-held commissioning state, a bundle built from the exact reviewed source commit and
evidence digests, the exact active bundle digest, a forced dispatcher, and an operator who
can observe the device locally.

After the dry-run preparation descriptor has been reviewed, publish the active preparation
intent from the same owner-private absolute file:

```bash
.venv/bin/tuntunctl reachy prepare-a05 --input <owner-private-absolute-prepare-a05.json>
```

This is commissioning-state preparation, not a physical deployment or decommission proof.
It must not be treated as evidence that a Reachy host was reached or changed.

Deploying without `--dry-run` is intentionally blocked unless the operator sets the exact
hardware opt-in:

```bash
TUNTUN_ALLOW_REACHY_HARDWARE=1 .venv/bin/tuntunctl reachy deploy-a05 --bundle var/hardware/reachy-a05-bundle.zip
```

The command may report `physical_deploy=completed` only after the physical runtime returns
an `ACTIVE` deployment result for the exact bundle digest and bounded generation. That
line is not a standalone physical-completion proof; it still needs later evidence binding
to the supervised run, hardware state, and acceptance criteria.

Remove the exact active bundle only under supervision:

```bash
TUNTUN_ALLOW_REACHY_HARDWARE=1 .venv/bin/tuntunctl reachy remove-a05 --bundle-sha256 <64-hex-bundle-sha256>
```

Removal can move the A0.5 deployment to `REMOVED` for the exact bundle generation. It does
not prove remote-root absence, dedicated-key rejection, dispatcher absence, official daemon
health, or device decommission. Those remain separate evidence requirements.

decommission-a05 remains intentionally unavailable beyond dry-run. Even with
`TUNTUN_ALLOW_REACHY_HARDWARE=1`, the current command exits with
`reachy-a05-decommission-unavailable` before runtime construction. Do not treat external
proof files, ceremony runners, or monkeypatched runtimes as accepted decommission evidence.

## Supervised Talk Commands

Run the supervised fake SSH path only after the active deployment gate is true and the
operator is physically supervising the device:

```bash
TUNTUN_ALLOW_REACHY_HARDWARE=1 .venv/bin/tuntunctl talk --mode fake --transport ssh
```

Run the live-cloud simulated path only when the live-cloud gate is current, the owner has
approved cloud use, and a bounded 16 kHz mono PCM WAV turn input is supplied:

```bash
TUNTUN_ALLOW_LIVE_CLOUD=1 .venv/bin/tuntunctl talk --mode live-cloud --transport simulated <owner-private-synthetic-turn.wav>
```

Run the supervised live-cloud SSH path only when both the active deployment gate and
live-cloud gate are true, both exact opt-ins are set, and the interactive owner
confirmation is accepted:

```bash
TUNTUN_ALLOW_REACHY_HARDWARE=1 TUNTUN_ALLOW_LIVE_CLOUD=1 .venv/bin/tuntunctl talk --mode live-cloud --transport ssh
```

The live-cloud gate may already have read installed Keychain/database state to prove the
current local resource/admission boundary. Provider composition, budget reservation,
provider network, and turn audio/SSH effects occur only after mode gates, opt-ins, and
interactive owner confirmation pass. Live-cloud talk does not establish wake-word behavior
or full Phase 1 acceptance.

`--activation` defaults to `ptt`, so all existing commands above keep their push-to-talk
behavior. Wake activation requires the active deployment to use
`reachy_local`; it is unavailable for simulated transport and for the conditional
`core_terminal_toggle` deployment path.

Run one supervised fake wake turn only after the active local-input deployment gate is
true and the operator is physically supervising the device:

```bash
TUNTUN_ALLOW_REACHY_HARDWARE=1 .venv/bin/tuntunctl talk --activation wake --mode fake --transport ssh
```

Run one supervised live-cloud wake turn only when the same local-input deployment and
live-cloud gates are current, both exact opt-ins are set, and the interactive owner
confirmation is accepted:

```bash
TUNTUN_ALLOW_REACHY_HARDWARE=1 TUNTUN_ALLOW_LIVE_CLOUD=1 .venv/bin/tuntunctl talk --activation wake --mode live-cloud --transport ssh
```

These wake commands exercise the gated production path, but their terminal output is not
physical wake-word evidence or formal Phase 1 acceptance evidence.

## Terminal Toggle And Runtime Boundary

The Core terminal adapter reads one byte at a time while temporarily placing the terminal
in cbreak mode. Space toggles `START` then `SUBMIT`; Escape emits `CANCEL`; every other
byte is ignored. Repeated Space bytes inside the local debounce interval are ignored. The
adapter does not use key-up events, Accessibility APIs, platform keyboard hooks, or key
logging, and restores the previous terminal mode in `finally` after success, timeout,
error, or Ctrl-C.

The fake simulated loop composes:

- the real PTT frame encoding and duplex guard;
- the real Edge `ReachyPttSession`;
- the Core `CorePttSessionSupervisor` and ephemeral `VoiceTurnPipeline`;
- an SDK-free Edge simulator with fake media;
- a Core subprocess bridge over bounded stdio.

The fake simulated loop does not import the Edge package into production Core, open a
listener, persist audio/transcript/answer content, import a hardware SDK, or make a
cloud/provider call. Test code may import Core and Edge together for direct byte-duplex
fixtures; production code may not.

## Cleanup And Non-Retention

Each turn is one disposable session. Normal completion performs one session handshake, one
capture, one playback, one safety receipt, and one acknowledgement. Failure at capture,
STT, LLM, TTS, conversion, or playback closes admission, sends content-free cleanup
status, closes provider transport where applicable, restores terminal mode, clears
mutable buffers, and tears down owned process/task resources within bounded waits.

The fixed PTT outcome vocabulary is `completed`, `cancelled`, `peer_closed`,
`protocol_rejected`, `capture_failed`, `provider_failed`, `playback_failed`,
`session_timeout`, and `cleanup_incomplete`. A missing or incomplete safety receipt
reports `cleanup_incomplete` even when the original semantic failure was known.

After fake runs, scan only the application-managed test tree for raw sentinel transcript,
answer, and PCM bytes. Do not assert brittle global descriptor equality across unrelated
runtime activity; use a small bounded-growth check for repeated warm runs.

## Evidence And Acceptance Limits

The canonical sanitized result remains owner-local and ignored:

```bash
.venv/bin/python scripts/verify_reachy_a05_evidence.py \
  var/hardware/reachy-a05-result.json \
  --expected-source-commit <40-hex-commit> \
  --expected-bundle-sha256 <64-hex-digest> \
  --expected-capability-report-sha256 <64-hex-digest> \
  --expected-commissioning-state-sha256 <64-hex-digest> \
  --expected-runtime-inventory-sha256 <64-hex-digest>
```

`--require-complete` also requires
`--expected-active-state-generation <bounded-generation>` and must match the result file's
active deployment generation. `--require-physical` and `--require-complete` intentionally
fail until the supervised hardware run, live-cloud language outcomes, removal,
decommission, and daemon-health checks are all present. A passing offline verifier run
reports only partial scaffold evidence.

Wake-word and formal Phase 1 acceptance evidence are unavailable from this runbook.
Formal acceptance still needs the separate accepted evidence set for wake, stop,
privacy/offline behavior, language outcomes, hardware supervision, decommission and
daemon-health state, and any other Phase 1 acceptance criteria. Do not infer those from a
compiled path, a dry-run, a bundle digest, or a talk command's terminal output.
