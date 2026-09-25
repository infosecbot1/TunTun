# Ordinary cleanup — root verification, review accepted

2026-09-23. Source/offline verification only, not full cleanup or Phase 1.

Root read the full author report3ec1592a in78d1ec. Exact dirty-baseline review
package5cab023b was independently source-reviewed under
`search-settled-cleanup-ordinary-review-brief.md`. Final reviewdd8a7250 was fully
root-read6ddb0d: Spec Compliant / Code Quality Approved, C0/I0/M1. See
`search-settled-cleanup-ordinary-acceptance.md` for the bounded acceptance.

Root found an additional post-proof CAS-loss defect during source review:
the old not-proven-unsent sentinel was swallowed even after call mutation. Same
author's real SQLCipher trigger tests reproduced both call-close and release
CAS misses (4784a8,2failed), then passed after distinct cleanup-integrity errors
(f38314,2passed). This does not change the public ordinary-cleanup interface.

## Independent terminal gate

```
.venv/bin/python -m pytest tests/integration/search/test_search_receipts.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py -q -m "not live_cloud and not reachy_hardware"
```

Root session54048: initial9462e0, progress22f9b5, terminal7a8ee1 exit0:
**44 passed, 2 warnings in 73.61s**, zero skips/setup failures. The warnings are
existing LangChain pending-deprecation and pytest provider_routes assertion-rewrite.
The frozen answered/rejected close regression ran unchanged as part of this gate.

Root static checks on the four changed paths:
Ruff session46419→b9f43b exit0; format session25210→291ae4 exit0 (4 formatted).
Production-source mypy session84857→4dbe8b exit0, one source file; existing
unused LocalAuthentication/Quartz/Security configuration note retained.
All four root sessions above are terminal; no live Python/SQL process remains.

## Frozen identities

```
0605dc6e6b161d410e6788fb4e8492c08d0184dceedd5c3e3ecf84988458bcc6  apps/core/src/tuntun_core/services/search/route_authorization.py
034ef7a66fd1133562c228714da5bb636eab6ee7ff251c3a1d7c68c0dcdd6850  tests/integration/search/test_search_revocation.py
325de716233c71ef5288434e97b38a39f328e9ba501036d58237a9c21b49aba1  tests/integration/search/test_search_route_persistence.py
2e9496f0b8a1faf61efc02a1aa2fe97972dda9d95940a9f1db4bfae35e9b6d34  tests/unit/privacy/test_route_receipts.py
2a503bf2b4a1b99f4b657a57dfd7091a90bd04e0021759b997c67549333af633  tests/integration/search/test_search_receipts.py (unchanged)
```

Fresh29a855 matched author final hashes and confirmed an empty Git index.
No commit/stage/merge/push, installed database, provider, browser or robot work.
Full profile-source destruction, pending-job integrity, verified backup contents
and the independently reproduced ledger defect remain required work. Root owns
the idle Python/SQL and Node lanes; test-preparation/review agents are source-only.
