# Installation ownership foundation — ROOT acceptance

Task 1 is complete and accepted for source/offline use, uncommitted. This is NOT
connected installation continuity, first-owner/recovery qualification, installed
readiness, or full Phase 1 completion. HEAD remains
`f779ee813929fdcf142d4adc681d2704c83f3a09`.

## Verified result

- Fresh final finite gate: `8e66a4`, exit 0, **456 passed, 1 inherited warning,
  26.66s**. Includes store, real temporary SQLCipher projection/migrations,
  historical search/owner-action/timer tests, package source assertions, and
  actual current migration-head verifier.
- Ruff check `7a43c8` and format check `68ae2b`: all 13 changed Python paths pass.
- Strict source-aware mypy `21dca6`: all three production modules pass. Existing
  unused macOS configuration note retained.
- Independent re-review: spec Compliant, quality Approved; no Critical or
  Important issue remains. See installation-ownership-task-1-review.md.
- Five durability regressions reproduced RED before the fixes and pass GREEN.
- All command handles are terminal. ROOT owns all source/runtime again.

Final 15-file hashes and raw ROOT command results are in
`installation-ownership-task-1-final.sha256` and
`installation-ownership-task-1-root-v2-terminal.json`. The seven accepted
browser/async repair hashes were preserved. No Git writes or external operations.

## Accepted small corrections

The original plan omitted durability of the witness directory's own parent entry
and allowed same-context acknowledgement after a failed directory sync. The store
now requires an existing trusted database parent, fsyncs that held descriptor
before admission, and repeats directory durability barriers on matching existing
publication and fence acknowledgement. No record is replaced or deleted on error.
The old 0023→0022 migration-edge assertion is restored alongside the new head.

Historical tests now explicitly pin the revisions they exercise; only real
current-release upgrade assertions expect 0024. The implementer's initial
out-of-scope search test change was corrected by ROOT's explicit bounded
compatibility supplement and freshly verified. Its review beforeimage was
reconstructed from exact reported edits plus pre-read evidence, not a Git baseline.

## Deliberately still open

Task 1 supplies immutable signed-record contracts/store, strict SQL projection,
unavailable-only migration, packaging source mappings and tests. The genuine
consumed installer producer, registered CLI, every restore/rollback path, startup
and canonical credential writer are NOT yet connected. Thus upstream authority,
consumer lock ordering, exact-request reconciliation and legacy restore handling
remain their integration tasks' gates, not claims made by this foundation.

Next source repair: execute the independently prepared
`native-original-terminal-task-1-brief.md` after capturing its three existing-file
beforeimages. It makes UnitOfWork closure follow the exact original native guard,
not SQLAlchemy wrapper closure. Its publisher/factory/positive-readback integrations
remain later work. No native-lifetime production edits have started.

Actual wheel execution, installed Keychain/native authentication, hardware power
loss, home networking and Reachy playtest remain unqualified and held. The pending
Mac-local owner/Edge app-boundary decision and other major choices are unchanged.
Inherited LangChain warning is a tracked Minor, not suppressed. No dependable
home-delivery ETA or full-project completion is claimed. Goal remains ACTIVE.
