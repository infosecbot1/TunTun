# Local presence async — ROOT acceptance

2026-09-23: narrow source/offline repair accepted, uncommitted at unchanged HEAD
f779ee813929fdcf142d4adc681d2704c83f3a09. This is NOT first-owner, lockout recovery,
installed/home, full Phase 1 or whole-branch acceptance.

## Connected repair

The actual backup receipt source awaits a single admitted async inspector. All
before/native/after observation runs in a worker, not on the event loop. Only the
awaiting caller can invoke receipt issuance. Cancellation prevents delivery,
closes per-attempt state and boundedly drains; late callbacks cannot grant authority.
Ordinary unconfirmed results still reach the existing denial/audit guard.

Native allocated contexts are invalidated outside locks, including failed startup,
timeout and denial. Actual worker-finally acknowledgement controls admission, not
a cancelled asyncio wrapper. A stuck native call remains busy and cannot be forcibly
killed by Python. Fresh later attempts allocate new contexts. Sync observe/verify
and two-argument evaluator injection remain compatible. Accepted snapshot checks
and binding guard remain unchanged.

## TDD, review correction and final evidence

Implementer RED: 16 expected missing-adapter failures plus one compatibility pass.
Initial GREEN: 17 new tests and 87 prior tests. Independent review found one
Important requirement gap: eventual thread exceptions after wrapper cancellation
were unobserved. ROOT verified the source and reproduced four failing diagnostic
regressions (5e58df). Fixed synchronous worker-origin logging before re-raise:
only fixed safe messages, no native details/traceback, expected cancellation checked
against token state plus exact internal error, terminal acknowledgement in finally.
No additional task/future or authority path. All 21 new cases passed a9b25d.

Independent re-review is COMPLIANT / APPROVED, no unresolved code findings.
local-presence-async-task-review.md preserves finding, resolution and limitations.

ROOT final combined gate AFTER re-review:
.venv/bin/python -m pytest -q tests/unit/auth/test_local_presence_async.py tests/unit/auth/test_local_console_post_auth.py tests/security/test_local_presence.py -k 'local_presence_async or local_console_post_auth or macos_local' --tb=short
Result 121eef: exit0, 108 passed, 11 deselected, one inherited LangChain warning,
0.34s. Raw output in local-presence-async-final-terminal.json. Earlier separate
87-case recheck bec54b also passed. Ruff4 paths 4f289a, format4 paths 24a337 and
strict source-aware production2 mypy 1ebbcb all pass. Tracked diff-check4423a9
passes; original before-relative no-index checks emitted no whitespace diagnostics
(exit1 denotes actual differences, not a claimed zero exit). Final hashes5c5c78
are recorded in local-presence-async-final.sha256.

Initial/fix raw evidence is retained in local-presence-async-root-terminal.json and
local-presence-async-fix-terminal.json. The final manifest supersedes two hashes
in the implementer's earlier report. Three exact dirty-file beforeimages remain
preserved; no unrelated changes were reverted. Twenty-two other accepted hashes
were preserved f2ebeb/5729b1. Old local_presence accepted source is intentionally
superseded while its 87-test coverage is retained.

## Remaining work and holds

Real native/PyObjC behavior is unqualified. Worker cancellation does not claim to
solve cancellation after SQL receipt issuance begins. The separate recovery native
evaluator is not changed. First-owner closure and lockout candidate/factor/
retirement/qualification remain unfinished, as does installed owner composition.
Pending user question asks only major source adoption of a Mac-local owner/setup/
recovery entrypoint separate from robot/Edge transport with shared lifecycle/
storage. No answer inferred; decision check report confirms no additional
inseparable authority choice for planning that split.

No Git writes, installs, downloads, sync, actual listeners/network/browser, native
authentication, installed DB/Keychain/credentials/clock/settings, provider/Reachy
or VPN action. All runtime jobs/handles are terminal; ROOT owns source/runtime.
Full Phase 1 and its prior major decisions/release/home gates remain outstanding.

