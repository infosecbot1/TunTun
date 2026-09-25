# Backup failure persistence accepted — 2026-09-20

Full goal **Finish the remaining work!** stays active/incomplete. This continuation made concrete progress, not an unchanged wait/blocker. No goal status change, commits or real-system actions.

## Accepted slice

Real SQLCipher reproduction proved initial failure CHECK rejection and completed/restore CursorResult worker rejection. New0017 schema supports exact failed-without-manifest state; FailedBackupCreation preserves truthful NULL metadata without weakening complete ManagedBackup; callbacks return only None; ordinary persistence failure preserves original operation exception with a content-free note. Failed attempts cannot be replayed/completed/verified/restored and unknown content still blocks privacy deletion. A matching post-deletion failed attempt cannot inherit the creating recovery exception. New migration included in source wheel inventory/smoke assertions; historical0016 migration tests explicitly pinned.

All4 task gates and fresh final integration Approved, no actionable findings. Root final three disjoint selections:409 +8 +93 =510 tests passed,5 deliberate synthetic-fork exclusions,one inherited LangChain warning per invocation.15-file Ruff/format,3-module strict mypy and diff checks pass; unused LocalAuthentication config note unchanged.17 frozen hashes stable;152 prior dirty paths unchanged,12 reviewed incremental overlaps;171 expected current paths. HEAD f779ee813929fdcf142d4adc681d2704c83f3a09/index unchanged. See backup-failure-root-verification.md, backup-failure-final.sha256 and backup-failure-final-integration-review.md. All test sessions terminal:20454,49597,1856,39373,57778,79635; do not poll/restart.

## Next work and boundaries

- Owner backup source is NOT delivered. Read backup-owner-contract-audit.md and owner-backup-source-design-input.md for exact fixed100 cursor contract, SQL current-authority/read-only keyset source, existing-key token codec, required-nullable summaries, exact labels, separate detail invariants, pagination/browser/null guards and source-index consideration. JS executable dependencies are absent; no install attempted/authorized. Other offline lifecycle/evidence projections remain available work.
- No automatic migration of old stuck creating rows, deletion of unknown archives, restore timestamp repair, retention policy or repeated-cancellation durability is claimed.
- First-home installed offline conversation remains passing on the new head. Actual installed/provider/Keychain/Reachy readiness is still unknown. User says Reachy available on home network but VPN prevents connection; they must disconnect it. Pending request for explicit read-only setup/connection checks remains unanswered. No VPN/hardware/SSH/DB/credentials/cloud/installation authority inferred from continuation.
- Direct first supervised adult guest PTT route remains independent of all19 owner read ports, face flow and four-day release trial. No credible hour/day ETA until real installed state checked. FullPhase1 also has owner/transport/face/recovery/child-trial/physical acceptance scope; do not narrow it or mark complete.
- Previous installed-ptt-rehearsal-checkpoint.md and other accepted slices are not to be redone.
