# Reachy Managed App Install

This Phase 1 package installs only the managed `com.tuntun.edge` app on an already commissioned Reachy target. It never commissions a robot, enrolls keys, downloads target dependencies, or replaces the official Reachy daemon.

## Prerequisites

- `tuntunctl reachy commissioned-ssh-target --numeric --plain` returns the accepted owner-approved numeric target.
- `/private/var/lib/tuntun/reachy/known_hosts` pins the commissioned SSH host key.
- `tuntunctl reachy compatibility --field ...` reports the accepted SDK, daemon, Python executable, Python version, ABI, selected wheel tag, target tag-set hash, and runtime inventory hash.
- The target already has `/venvs/apps_venv/bin/python3` plus the accepted Reachy SDK/native dependencies. The package includes only pure Tuntun project wheels.

## Offline Build

```bash
REACHY_SDK_VERSION="$(uv run --frozen --offline --no-sync tuntunctl reachy compatibility --field sdk)" \
REACHY_DAEMON_VERSION="$(uv run --frozen --offline --no-sync tuntunctl reachy compatibility --field daemon)" \
REACHY_PYTHON_EXECUTABLE="$(uv run --frozen --offline --no-sync tuntunctl reachy compatibility --field python-executable)" \
REACHY_PYTHON_VERSION="$(uv run --frozen --offline --no-sync tuntunctl reachy compatibility --field python-version)" \
REACHY_PYTHON_ABI="$(uv run --frozen --offline --no-sync tuntunctl reachy compatibility --field python-abi)" \
REACHY_SELECTED_WHEEL_TAG="$(uv run --frozen --offline --no-sync tuntunctl reachy compatibility --field selected-wheel-tag)" \
REACHY_TARGET_TAG_SET_SHA256="$(uv run --frozen --offline --no-sync tuntunctl reachy compatibility --field target-tag-set-sha256)" \
REACHY_RUNTIME_INVENTORY_SHA256="$(uv run --frozen --offline --no-sync tuntunctl reachy compatibility --field runtime-inventory-sha256)" \
SOURCE_DATE_EPOCH="$(git show -s --format=%ct HEAD)" \
deploy/reachy/build_app.sh
```

The build writes `dist/tuntun-edge-0.1.0-beta.1.tar.gz`, `.sha256`, and `.manifest.json`. Re-run `(cd dist && shasum -a 256 -c tuntun-edge-0.1.0-beta.1.tar.gz.sha256)` before install.

## Install

```bash
deploy/reachy/install_app.sh dist/tuntun-edge-0.1.0-beta.1.tar.gz
```

Exit codes are `0` for success, `65` for invalid local invocation/input, and `70` for target verification, transport, or recovery failure. A nonzero result means retry the exact command or perform owner recovery; it never authorizes manual recursive deletion.

The public installer transfers exactly the archive argument, its sidecar manifest, and the archive verifier over pinned SSH/SCP options. Target-side verification happens before extraction. The private payload script is only an adapter: it enters `recovery_bootstrap.py install`, which owns the stable lock, journal, hook installation, payload rename, final-path venv creation, offline wheel install, compatibility probe, link switch, registration, start, and health check.

## Recovery And Retry

The stable boot recovery helper is installed and durably verified before the installer creates or mutates `journal`, `current`, or `releases`. Install and recovery use one owner-only no-follow target-side lock so boot recovery and another installer cannot mutate shared state concurrently. Journals are closed canonical JSON records for each fsynced transition. A completed journal is a boot no-op; incomplete records restore the exact prior-or-absent app, firewall generation, unit enablement, and current-link state before deleting incomplete candidate bytes. If any daemon operation fails, recovery records `needs_owner_recovery` and exits `70`.

The venv is created only after payload bytes are renamed to their final release path, so console-script shebangs do not point into staging. The offline wheel install uses only the packaged pure Tuntun wheels with `--no-index --no-deps`; vendor/native Reachy dependencies remain in the accepted onboard runtime.

This review tranche proves the target-side install/recovery/uninstall state machine with synthetic daemon and firewall adapters. The service row records the exact deferred slices instead of claiming packaged unit files that are not wired yet. Production firewall unit/table installation, Mac public transport hardening, deterministic build-verifier completion, core reboot qualification, and real reboot evidence remain fail-closed until their dedicated Task 3 slices are wired and qualified.

## Uninstall

```bash
deploy/reachy/uninstall_app.sh
```

Uninstall transfers the reviewed bootstrap helper to a fresh owner-only target stage and invokes `recovery_bootstrap.py supervise-uninstall`. The target writes durable intent before stop/unregister work. Code, journals, `current`, and the recovery helper are removed only after bounded assistant inventory proves this app and hook are absent. A hard loss before hook removal lets the boot hook resume the intent; a hard loss after hook removal cannot restart the app and is resumed by rerunning the public uninstaller.

Preserved state:

- Reachy commissioning.
- TLS, signing, and HMAC keys.
- Household pairing.
- User data outside the managed-app code root.
- Every unrelated assistant app and recovery hook.

Removed state:

- Validated `com.tuntun.edge` managed code.
- `current`.
- Install journals.
- The `com.tuntun.edge` recovery helper.
