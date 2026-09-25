# Owned route regression checkpoint — Task 1 report

2026-09-23. Tests-only RED checkpoint installed. This is not completion of the
owned route-removal repair or Phase 1. Independent specification/code-quality
review is still required; this report is the writer's handback, not that review.

## Authority and scope

Root transferred exclusive ownership of the two test files and all Python/
pytest/static runtime after the source-only interface packet was saved. I read
the complete Task 1 brief, both exact code appendices, and adopted spec. I used
the writing-plans skill for the interface packet, test-driven-development for
this released RED checkpoint, and verification-before-completion for handback.

Changed test sources only:

- `tests/integration/search/test_search_route_persistence.py`: added Appendix A
  imports/helpers and replaced only the two lifecycle test functions (three
  executions). `_real_route` and all other functions are unchanged.
- `tests/integration/search/test_search_owned_route_entry_faults.py`: new file,
  concatenating Appendix B's five Python blocks in order (four test executions).

No production or fixture source edits. No dependencies, Git writes, network,
installed state, credentials, provider/robot/native capture or VPN actions. All
pre-existing dirty edits were preserved. No source edits outside these two test
files and the explicitly assigned `.superpowers/sdd/` artifacts were made.

## Preservation and exact code adaptations

The existing persistence file was already dirty before this task. Its complete
before-image is:

`.superpowers/sdd/search-owned-route-regression-before/test_search_route_persistence.py`

The new fault module did not exist, and the four fault test names were absent
from `tests/integration/search` before creation. Its diff therefore uses
`/dev/null` as the before-side. No absent source was overwritten.

Task-relative diff:

`.superpowers/sdd/search-owned-route-regression-task-1.diff` — 915 lines.

The exact code appendices were extracted into the named test sources with
`apply_patch`. Allowed formatting adaptations only:

- Ruff formatted both files and expanded the long import.
- Two identical SQL string literals were split into adjacent literals to meet
  the 100-character limit. Their runtime string value is unchanged.
- No assertion, ownership check, fault hook, candidate/source selection, exception
  identity, fallback or recovery behavior was changed from the approved packet.

Read-only string comparisons verified that the persistence module's entire
existing section from `pytest_plugins` through its first unaffected test, and
the entire suffix beginning at `test_persist_rejects_route_budget_attempt_mismatch`
through `_real_route`, remain byte-for-byte equal to the preserved before-image.
This covers its four unaffected executions and unchanged real native producer.

## Verification results

All commands ran in the linked `live-cloud-production-composition` worktree.

| Command/result | Terminal evidence |
| --- | --- |
| Initial `ruff check` of both files | Chunk `cb5d12`, exit 1: import wrapping and E501 widths in exact draft code |
| `ruff format` of both files | Chunk `08ae62`, exit 0: two files reformatted |
| Intermediate `ruff check` | Chunk `af3f06`, exit 1: only two remaining SQL-literal E501 widths |
| First exact pytest selection | Session `93094`, final chunk `4697ce`, exit 1: **7 failed, 4 passed, 1 warning in 5.70s** |
| Final `ruff check` after adjacent-literal wrapping | Chunk `c41cbb`, exit 0: **All checks passed** |
| Final `ruff format --check` | Chunk `ca53ca`, exit 0: **2 files already formatted** |
| Final exact pytest selection | Session `51901`, final chunk `9e4cd9`, exit 1: **7 failed, 4 passed, 1 warning in 6.46s** |
| Read-only `git diff --check -- tests/integration/search/test_search_route_persistence.py` | Chunk `c30a33`, exit 0, no whitespace output |

Exact native command, unchanged from the brief:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

All seven failures are exactly `AssertionError: mandatory owned route lifecycle
is missing`, from `callable(None)`. The two unsent cases and sent case fail in
`test_search_route_persistence.py:587`; the four native fault cases fail in
`test_search_owned_route_entry_faults.py:130`. These checks precede cleanup-task
creation and fault installation. There were no collection/import failures,
timeouts, or other failure classes. The single warning is the inherited
`LangChainPendingDeprecationWarning` about `allowed_objects` in
`langgraph/checkpoint/base/__init__.py:17`.

The four unaffected persistence executions passed. No deeper owned-cleanup,
retention, native fault/recovery, cursor, finance or outbox assertion has yet
executed past the mandatory method check. The RED result proves only that this
required production entry point is absent; it is not fault-path validation or
a GREEN claim.

## Final SHA-256 values

| Artifact | SHA-256 |
| --- | --- |
| Preserved persistence before-image | `99c7d8a1653902629e8f4077e1a31878a47bb81b057f3ff299bb0bc51c055d4c` |
| `test_search_route_persistence.py` | `00b437d19205864c1befdcee31925c1f680317bdb82185596ac0b07ddf6ecf2f` |
| `test_search_owned_route_entry_faults.py` | `f1ed352f0241e7a256cd749c17bbd9907b94ddeed2c6480189f94b4ba73d9685` |
| Task-relative diff | `3ac51b64cdcff6e991eab372c82418dd6ffffecc1847f4a3ae6cf18ea2864c82` |
| Exact Task 1 brief read | `1a8239e5a1fee43f7d76973db33e64ee097b45cfecf64f88ecf37eabd1582b1d` |
| Source-only interface migration packet | `2765a508d5e141441eb2ffbba3630fbf9685f99d7437d6d0900f661310f39913` |

The separate interface packet is
`.superpowers/sdd/search-unsent-owned-interface-migration-preparation.md`.
It proposes workflow-local protocols/mandatory route constructor validation,
strict fixture failures, order-only doubles, five actual-owned handoff observers,
five scripted owned dispatch sites, and exact composition identity assertions.
It explicitly preserves citations and standalone unowned `_direct` tests. None
of its proposed production/fixture changes has been applied or runtime-claimed.

## Handoff

All runtime command sessions started by this task are terminal. Exclusive runtime
and two-test-file write ownership return to root at this handback; I will not run
further commands or edit these test files without a fresh assignment.

Root must assign independent spec and code-quality review of the task-relative
diff, then run its own verification as appropriate. The full production plan and
remaining adopted-spec adversarial cases remain required and unreleased by this
test-only checkpoint. No commit, merge, branch-finishing action or production
completion is claimed.
