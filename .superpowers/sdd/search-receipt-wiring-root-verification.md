# Receipt dependency wiring — root verification

2026-09-23. Bounded dependency-wiring task ACCEPTED, source/offline only,
uncommitted and undeployed. This is not completion of the async cleanup repair,
the whole branch or Phase 1. Full goal remains ACTIVE.

## Scope and identity

Root revalidated HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`, the distinct
linked-worktree gitdir/common-dir and empty superproject output (288c01).
No Git mutation or new worktree occurred.

Requirements were the complete one-task plan
`docs/superpowers/plans/2026-09-23-search-receipt-dependency-wiring.md` and its
released brief `.superpowers/sdd/search-receipt-wiring-task-1-brief.md`. Their
reviewed bytes remain preserved; execution checkboxes are resolved by this
report and the progress ledger rather than rewriting the frozen input.

The task's exact changes are two production files plus six existing tests/helpers:
required native-factory and repository constructor dependencies, exact workflow
identity, all original literal/inherited/indirect callers, native receipt fixture
construction before owner begin, per-invocation original draining, and the
answer-shell factory observer. No completion method, SQL behavior, authentication
format, legacy policy, public retry or implicit fallback was added.

Root read all eight before-relative deltas in e9388b/aa30df and re-enumerated
construction sites in c79c26. Existing assertions remain, weak-owner begin is
still in the actual child finishing task, and the genuine receipt path uses the
same bridge/repository/native factory. Probe-only callers fail on unexpected
storage use. The original whole-file before-images are retained.

Frozen final manifest:
`.superpowers/sdd/search-receipt-wiring-final-20260923T-frozen/SHA256SUMS.final`
SHA-256 `c3e71b2762ead12d7cf1feb0df0044b9e5f7582d3a4ec9d5551b78ff04244106`.

Before-relative full-context diff:
`.superpowers/sdd/search-receipt-wiring-before-relative-full-context.diff`
SHA-256 `83310cd45a988b96425de9a579d87f1e44dae8e82316bb84c8ccea9722905594`.

Final implementation report:
`.superpowers/sdd/search-receipt-wiring-implementation-report.md`
SHA-256 `857d1bbc5ec1430e38ea0cd9c42f4e36902c495bc322de12bb3fa6bd373f81c5`.

Root current-source manifest checks 2a5d81, 6909a4 and final4be2d0 all validated
all eight files. These new hashes intentionally supersede the older answer-wave
hashes only for the edited files. Older reports/manifests were not overwritten
and must not be represented as a current full-tree manifest.

## Implementation evidence and independent review

Writer report records actual constructor-contract RED ac8e9b:11fail4.38s, then
same focused GREEN c0eb70:11pass3.78s. Root baseline had249 passing affected
cases; the two new required-keyword cases account for the251 final affected run.

Writer final-byte gates, exact commands/output in its report (root complete read
6909a4):

- Five affected modules: session44094/7d061b, exit0,251pass1warning234.05s.
- Eight shared-owner regression modules:33947/503278, exit0,304pass1warning216.03s.
- Final hash comparison91c08c:exit0,no diff.
- Ruff lint29d58c and format19902f:exit0; two-source mypy a00cdd:exit0.

The writer explicitly returned every source/runtime scope after all handles
were terminal. Root did not poll or reuse its processes.

Independent `/root/receipt_wiring_task_review` read the exact frozen delta and
both manifests: source spec compliance and quality approved. Its only Important
condition was unfinished evidence/report/handback. It re-reviewed the finalized
report, resolved that condition and returned final Spec Compliance APPROVED and
Task Quality APPROVED, no remaining issues. This is task-scoped, not branch review.

## Fresh root verification after handback

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_graph.py tests/unit/search/test_status_writes.py --tb=short
```

Root launch1dcb30/session5786; terminalea2252,exit0: **30passed,1warning,10.62s**.
This covers real graph dependency identity and required arguments plus the
unchanged ownership/probe contracts, not all cleanup or lifecycle obligations.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/services/search/workflow.py tests/fixtures/search_status_owned.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_graph.py tests/integration/search/test_search_status_answer_shells.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/services/search/workflow.py tests/fixtures/search_status_owned.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_graph.py tests/integration/search/test_search_status_answer_shells.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/services/search/workflow.py
```

Root b00ad2:all checks passed;114af1:eight files already formatted;
505708:no issues in two source files. All exit0 and terminal. Existing noise is
explicitly retained: LangChain pending deprecation and mypy's unused
`LocalAuthentication` config-section note. No warning suppression or dependency
change was introduced. ROOT is sole runtime owner, with no live runtime handle.

## Parallel next-step evidence, not executed tests

Root fully read the670-line genuine-next-admission supplement in312c49/4b25db/
ccb7ca and confirmed SHA c79c26:
`ad5bac68182616476fdb356a340d9032ac7ce0f2f6005ceb300674cac41821db`.
It contains16 proposed genuine different-turn/same-household B gates and two
earlier tracker-drain gate cases. Independent source review is clean. No cases
were created as test modules, imported, collected or run.

The separate `search-receipt-completion-fault-review-adjudication.md` preserves
an exact fix to a proposed test that otherwise masks missing native recovery
with test-side `aclose`. Native terminal assertions must precede fault restoration.
The reviewer also withdrew its proposed cleanup exception-class change after
root traced the earlier body-owner guard. Both dispositions were independently
rechecked. This changes the next test construction, not production behavior.

## Mandatory remaining scope

Saved-receipt authentication/versioning and old-record handling still lack major
design approval. Automatic continuation is not approval. The completion SQL,
lexical cleanup/finish integration, same-household predecessor replacement,
all nine proof families and public read-only observer fault evidence remain.
Source-only proposed tests do not satisfy them.

The earlier wider600-case command had30 failures and related526-case command
had2 unsent-index failures. This prerequisite neither reruns nor resolves those
failures. Non-receipt/GateB, consent/profile/historical lifecycle, restart,
startup/publication/API/UI, production identity, privacy/probes, installed/home,
elapsed soaks/trials and release obligations are unchanged. No narrower goal,
completion claim, blocked audit pass or installation/robot/VPN action follows.
