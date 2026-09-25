# Owner Search Task 2 implementation report

Status: **DONE** for Task 2's pure catalog/projection boundary only. This does not
claim the whole Owner Search feature or Phase 1 complete. No commit was created.

## Changed files

- `apps/core/src/tuntun_core/services/owner_search.py`
- `apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py`
- `tests/unit/api/test_owner_search_projection.py`
- `tests/contract/test_owner_search_catalog.py`
- `.superpowers/sdd/owner-search-task2-scaffold-before/before-copy.sha256`
- `.superpowers/sdd/owner-search-task2-scaffold-before/owner_search.py`
- `.superpowers/sdd/owner-search-task2-scaffold-before/owner_search_catalog.py`
- `.superpowers/sdd/owner-search-task2-scaffold-before/red-output.txt`
- `.superpowers/sdd/owner-search-task2-implementation-report.md`

The accepted staged tests were promoted from projection draft SHA-256
`a5fb634120f72144c84ab7a32226f582f4c3888fd7ae5ee648c111db26927d27`
and catalog draft SHA-256
`cfd7176182a1a63b823e652929f341ef0b4d8e889986b2e049170c35c670132c`.
Only obsolete `UNEXECUTED` staging docstrings were removed on promotion; Ruff later
applied formatting. The one fixture correction described below was separated from
the qualifying behavioral RED.

## Before-copy and exact scaffold evidence

All four Task 2 paths were absent at release. The frozen 13-file Owner Search
before-copy manifest was recomputed after release and every hash matched; the exact
result is preserved in `before-copy.sha256`.

- before-copy evidence SHA-256:
  `af74f1215f2320d235f6c067417987869f3f26379549cf64dc2bfde234aa1ed8`
- scaffold `owner_search.py` SHA-256:
  `8a170b73bca41f273a2ac4cdd7ef9438baa40f290a7113b6c70b1384326adf1e`
- scaffold `owner_search_catalog.py` SHA-256:
  `28a1a38c0265504df047d309ff105c39d01534a2ae7af01dfda82fac0fb992f7`
- preserved full initial RED output SHA-256:
  `11c8c56934709e48cf59436cb9aedfd25e140bad6f87c8c12207c152425aa782`

The scaffold contained the exact public signatures, frozen/slotted records with
strict scalar/container/corpus validation, the canonical twelve-route catalog,
an OpenAI-only builder, and the required empty projector. It contained no source
matching implementation.

## TDD and verification ledger

### Qualifying behavioral RED

Command:

`.venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py -q --tb=short`

Handle `chunk_id=20d735`; terminal exit `1`; **15 failed, 8 passed, 1 warning in
0.45s**. Collection and setup succeeded. Failures were concrete route/profile/
provider/backup matching, order, IDs, labels, truncation, and Qwen-membership
assertions. Warning: third-party `LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py:17`. Full output is preserved in
`red-output.txt`.

### Fixture correction separated from RED

The first implementation run, handle `chunk_id=471733`, exited `1` with one
failure and 22 passes: strict `OwnerSearchResultView.model_validate` NFC-normalized
the expected decomposed label, contradicting the test's following byte-identity
assertion. A first production-side preservation adjustment left expected-object
equality failing (`chunk_id=14392b`, exit `1`, one failure and 22 passes). The test
helper was then corrected to strict-validate the DTO and restore the already
validated original label through `model_copy`, exactly as its byte-fidelity oracle
requires. No expected result, order, ID, target, or production behavior was weakened.
The corrected pure/contract run `chunk_id=1e5246` exited `0`: **23 passed, 1 warning
in 0.34s**. The warning was the same third-party pending-deprecation warning.

### Final GREEN including dependency direction

Command:

`.venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/contract/test_dependency_direction.py -q --tb=short`

Handle `chunk_id=a3c60e`; terminal exit `0`; **25 passed, 1 warning in 0.92s**.
Warning: the same third-party `LangChainPendingDeprecationWarning`; no test warning
originated from the four Task 2 files.

### Final scoped statics

Command:

`.venv/bin/ruff format --check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py`

Handle `chunk_id=428b91`; terminal exit `0`; `4 files already formatted`; no warning.

Command:

`.venv/bin/ruff check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py`

Handle `chunk_id=8c37b9`; terminal exit `0`; `All checks passed!`; no warning.

Command (the specified strict command with a fresh task-owned cache):

`MYPY_CACHE_DIR=/private/tmp/owner-search-task2-mypy-final.sKKBQC .venv/bin/mypy --strict apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py`

Handle `chunk_id=52d9aa`; terminal exit `0`; `Success: no issues found in 2 source
files`. Note: mypy reported the pre-existing pyproject unused-module-section note
for `LocalAuthentication`, `Quartz`, and `Security`; no Task 2 issue or warning.

During convergence, the initial format check (`chunk_id=719409`) correctly found
three unformatted promoted/new files; scoped Ruff formatting (`chunk_id=d083ad`)
reformatted them. The first lint (`chunk_id=2dc54f`) found the staged test's B010
`setattr` idiom; an equivalent direct frozen-field assignment corrected it. The
first strict mypy (`chunk_id=42af81`) found two missing `TypeAdapter[str]`
annotations and one redundant cast; they were corrected, and pre-final strict mypy
`chunk_id=984834` passed.

## Final hashes

- `apps/core/src/tuntun_core/services/owner_search.py`:
  `6fb65f5931bdc5bfca86c8659bad3619452eeb11eea4e125850f4b19f4dd5d8f`
- `apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py`:
  `6b9fcc05e46db26d5752545d5575bf9a695aea2e592cb8fdba35161dea511ae6`
- `tests/unit/api/test_owner_search_projection.py`:
  `886e62658b368f1ba47ebbb242053d8ae54db3d54fbafc5e171375f29871f562`
- `tests/contract/test_owner_search_catalog.py`:
  `a807f146727c3a10465cd14cc2f527b42e292e75076da3d219d996484e0872e1`

## Self-review

- Canonical route triples are defined once in the pure service module; bootstrap
  imports them and builds one immutable frozen-record tuple. There is no reverse
  bootstrap dependency or duplicate production label table.
- Catalog validation requires exact route order/labels and only canonical OpenAI or
  OpenAI/Qwen provider tuples. Bootstrap strictly reconstructs the exact defaults
  model before reading it, and Qwen membership depends only on row presence.
- The projector accepts only filters, catalog, profiles, and backups. It has no SQL,
  crypto, clock, environment, global-state, adapter, device, provider-health,
  approval, memory-body, provenance, evidence, or secret input/access.
- Exact record/container types, profile/backup bounds, duplicate logical identities,
  existing label constraints, and the current 81-character `backh_v1` handle shape
  fail closed. The complete validated corpus is normalized/matched before tier-3
  removal, logical deduplication, deterministic sorting, `limit + 1`, and truncation.
- Ordering is exactly tier, source (`route < profile < provider < backup`), normalized
  returned label, and logical identity. Result IDs, targets, English route labels,
  provider names, exact stored labels, and null descriptions match the fixed table.
- Strict DTO validation occurs before `model_copy` restores an already independently
  validated label's original Unicode byte sequence; this is required because the
  shared contract base otherwise NFC-normalizes display strings and would violate
  the explicit label-identity requirement.
- Dependency-direction regression passed. The frozen 13-file source baseline remains
  unchanged after implementation.

## Limitations and runtime release

This task implements and verifies only the pure catalog/projector boundary. It does
not bind the production reader, modify or run the Task 1 HTTP test, exercise SQL,
tokens/codec, authorization/UoW cleanup, browser/listener E2E, live providers,
devices, credentials, VPN, or a real database. Those remain later gates.

All Python/SQL runtime handles opened by this Task 2 owner are terminal. No SQL
runtime was opened. The sole Python/SQL runtime lane is explicitly **RELEASED**.
