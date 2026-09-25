# Owner Search Task2 root verification — ACCEPTED

M2 closeout: four direct overflow cases added at pure-test hash84c091e8, previous
886e6265 preserved. Root204-test union2c3f04 and scoped Ruff9729a6 pass; independent
follow-up reviewee25a1ad (root-readba14c6) C0/I0/M0. M2 closed, no production change.
Original manifest below is historical for that one amended test. M1 warning stays
visible. Final Search manifest/review will cover the new test bytes.

2026-09-22 acceptance update: independent review c20d3399 was read in full by
root (ebbd84): Spec PASS C0/I0/M0; Quality approved C0/I0/M2. Fresh source manifest
check7eb8ba matches all four reviewed files. Prior independently observed terminal
runtime gates below therefore still cover these exact bytes. No reviewer runtime
rerun was required. Task2 is accepted and frozen; Task3 may be released.

Minor follow-ups remain explicit for the final whole-Search review: M1 is the
unchanged third-party LangGraph warning, which remains visible rather than being
suppressed; M2 requests direct pure-projector 17-profile/257-backup overflow tests.
Task3 independently requires real-storage overflow tests at both bounds; those do
not silently discharge the pure-projector follow-up. Neither minor finding changes
the clean spec verdict or authorizes unrelated dependency/config edits.

The remaining paragraphs record the original gate observation chronologically.

2026-09-22. Root read the complete author report5bb343 (SHA ebb22858), all 300
service lines and 34 bootstrap lines e72c80, and the expected-label helper correction.
The four source/test hashes matched the author manifest d13782. Source is frozen.
The before-relative packet contains all four new files, not the branch-wide diff.

After the author's explicit terminal lane release, root independently ran:

```sh
.venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/contract/test_dependency_direction.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-search-task2-root-mypy.rpWoqJ apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py
```

- Pytest59432/2ec0ba -> b99cee exit0:25 passed,1 warning in0.83s.
- Ruff720907 exit0:All checks passed.
- Format2f5d54 exit0:4 files already formatted.
- Mypy88710/e9af98 ->187756 exit0:Success,2 source files. Existing unused-module
  pyproject note for LocalAuthentication/Quartz/Security retained. Cache was newly
  allocated by mktemp8a18d6; no cache or output directory was reused/destructively emptied.
- Pytest warning is the existing installed LangGraph pending deprecation, unchanged.

All root runtime handles are terminal. Independent Task2 spec/quality review is
active; no Task2 acceptance or Task3 release yet. Task1's exact connected503 RED
remains frozen untilTask4. Source-only review of the first two Task3 draft tests
90f8f3bc was fully root-read8edfec and is C0/I0/M0, not runtime evidence.

Concrete cross-task observation: shared ContractModel NFC-normalizes mapping
strings. The existing exact-profile-label requirement must survive Task3's final
strict reconstruction and HTTP serialization. Root added this known integration
fact to the unreleased Task3 brief; no shared DTO or production source was changed.
