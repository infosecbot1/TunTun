# macOS Uninstall Runbook

Uninstall removes the service registration, active runtime link, and runtime release tree while
preserving household state:

```bash
deploy/macos/uninstall.sh --preserve-state
```

The preserved locations are `~/Library/Application Support/Tuntun/data`,
`~/Library/Application Support/Tuntun/models`, and
`~/Library/Application Support/Tuntun/data/backups`. Keychain items are preserved for owner
recovery or a later approved reinstall.
