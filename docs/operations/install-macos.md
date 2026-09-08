# macOS Install Runbook

Phase 1 installs on the owner-approved Darwin arm64 household Core target from ADR 0001.
The bootstrap path requires the signed native candidate launcher and the owner bootstrap kit;
architecture or model observations do not authorize commissioning.
`deploy/macos/install.sh` executes only the candidate-held
`bin/tuntun-lifecycle-bootstrap`; if that native bootstrap is absent, it exits `70`
without falling back to an ambient interpreter or installed `tuntunctl`.

```bash
deploy/macos/install.sh \
  --candidate dist/tuntun-core-0.1.0-beta.1 \
  --bootstrap-authorization var/release/bootstrap-authorization.json \
  --owner-trust var/release/external-owner-trust.json \
  --owner-presence-receipt var/release/owner-presence-receipt.json
```

The installer uses `~/Library/Application Support/Tuntun/runtime/releases/<version>` and
switches `~/Library/Application Support/Tuntun/runtime/current` atomically only after the
candidate is verified. It rejects an existing `current` link; use the upgrade runbook instead.
Data, models, backups, and Keychain items are outside the runtime release tree.
The installed launchd plist is rendered for the approved owner home by the lifecycle code and
points directly at the verified `bin/tuntun-core-service` plus `config/core.yaml`.
