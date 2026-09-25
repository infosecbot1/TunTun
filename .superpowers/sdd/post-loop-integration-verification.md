# Post-loop integrated offline verification — 2026-09-20

Root ran the recently accepted lifecycle and owner/storage/PTT slices together in
one pytest process while the next-work audits ran. This is integration evidence,
not a full Phase 1 or physical home-play acceptance claim.

Command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_backup_views.py tests/integration/test_installed_guest_ptt_offline.py
```

Session 86507 terminated with exit 0: **132 passed, 1 warning in 23.51s**.
The sole warning is the previously recorded upstream LangChain pending deprecation
about the future `allowed_objects` default. No tests were skipped or deselected.

The selection exercises real loop/thread/lifespan ownership with fake sockets,
real private synthetic SQLCipher owner/backup authorities, and the real installed
guest PTT assembly with physical/provider boundaries replaced. The PTT fixture
explicitly rejects connect/bind/listen, DNS and application subprocess calls, and
substitutes test Keychain and provider/Reachy transports before the real assembly.
The owner storage fixtures use private temporary migrated databases and test keys.

No production source changes were made for this run. It does not establish that
an installed owner server, real database/credentials, VPN-off robot connection,
real recording/playback, provider commissioning or attended Stop works at home.
Those authorities and checks remain separately gated. The overall goal is active.
