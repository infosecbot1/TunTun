# macOS Upgrade And Rollback Runbook

Upgrade is installed-state only. Before the runtime link changes, the coordinator activates
Privacy Shield, disables new provider attempts, drains in-flight provider calls to zero,
creates an encrypted backup, and verifies that backup. A failed readiness check restores the
previous `current` link and encrypted database backup before the prior service is restarted.
Recovery attempts every applicable inverse even if an earlier inverse fails; any recovery
failure is durably recorded as `needs_owner_recovery` while preserving the original failure.

```bash
deploy/macos/upgrade.sh --candidate dist/tuntun-core-0.1.0-beta.1.tar.zst
```

The installed repair command uses the same lifecycle boundary and rollback semantics:

```bash
"${HOME}/Library/Application Support/Tuntun/runtime/current/bin/tuntunctl" \
  update repair --candidate dist/tuntun-core-0.1.0-beta.1.tar.zst
```

Recovery resumes from an opaque durable lifecycle record and cannot stage or activate a new
candidate:

```bash
deploy/macos/rollback.sh --record-id 00000000-0000-4000-8000-000000000000
```

Hardware-dependent checks are not converted into success. If Reachy is required and cannot be
sampled, readiness records `reachy_hardware_unavailable` and the candidate stays unavailable.
