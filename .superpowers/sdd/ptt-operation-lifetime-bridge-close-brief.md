# Task 6 — shared bridge cleanup owner

Read the Task 6 section of docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md
and the corresponding shared bridge cleanup section of its design first. They are
the exact requirements. Also read the frozen installed-failure-diagnostic.md and
ptt-bridge-close-design-input.md in this directory for causal evidence and call paths.

Own only apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py and
tests/unit/poc/test_ssh_ptt.py. Root separately owns installed regression/docs.
Do not change deadlines, supervisor, safety authority, fixture or generic helpers.
If implementation requires expanding scope, report concrete need before editing.
No Git writes, installs/dependencies, network/listeners/SSH/provider/Reachy/browser,
installed DB/Keychain/credentials or commissioning. Existing offline tools and
private fixtures only. Preserve current405path baseline; no new baseline.

Follow TDD and independent-review workflow. Small internal choice approved by root
under user's standing authority: replay cached close failures (old second-close
no-raise expectation changes explicitly), map internal non-cancellation cleanup
scalar to content-free SshPttBridgeError at public boundary. Original caller primary
and cancellation identity remain separate/preserved. No relaxed timeout or proof.
Every acquired normal shared owner must be strictly joined even when waiter is
cancelled; this is the transitive lifetime proof, not detached shield-and-return.
Owner setup failure uses one same-caller fallback but remains failed/unproved.

Report to .superpowers/sdd/ptt-operation-lifetime-bridge-close-report.md: exact RED
and GREEN commands/output, covering suites, static checks, source/test hashes and
any remaining concern. Self-review failure and cancellation ordering. Return short
status only; no claim of full increment/Phase1/home acceptance and no commits.
