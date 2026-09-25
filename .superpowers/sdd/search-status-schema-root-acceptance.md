# Search Status schema — bounded source/offline acceptance

2026-09-23. ACCEPTED: actual0023 schema and source-level package/caller wiring.
This does NOT accept a built wheel, full Task3, SearchStatus availability, home
readiness or Phase1. Those obligations remain required, not reduced in scope.

## Requirements delivered

The accepted blueprint b5f415f9 section2 schema is now implemented: four tables,
two partial ordering indexes, exactly one incomplete coverage singleton and no
projection/index rows. UUID BLOB/nonzero/length, timestamp byte shape, integer,
state, context minimization, new/legacy NULL discrimination, keys/FK and reserved
NULL audit slot match the accepted design. Migration never rewrites, backfills,
blesses or deletes historical source rows. Downgrade removes only owned schema.
SQL shape does not prove authentic sources, legal producer transitions or calendar
round trips; the repository must supply those guarantees later.

Actual file/revision0023_search_status_lifecycle corrects original blueprint
naming only, under root brief f3c5115d. Parent0022 remains unchanged9eed68e3.
The independent review found the original name violated the real strict release
verifier. Root verified it; source re-review060eea1a (FULLrootread156892) closes I1
C0/I0/M0. No production graph gate was weakened. Exact inverse checks prove the
three v2 payloads differ only in authorized naming tokens from reviewed originals.

Historical0022 tests now explicitly upgrade to their historical_HEAD. Moving-head
callers require0023 and exact64table set; old foundation assertions/triggers and
experimental-search semantics remain. Deploy graph expectation now uses0023.
Wheel force-includes and smoke recipe include pre-existing omitted0022 plus0023,
exact4 status tables/incomplete marker/empty projections. Dependency lists and
build/install steps are unchanged. Actual built-wheel proof remains unverified.

## Review and evidence

Original DDL/test reviewa55d7df9; caller review77d1f478 and corrected integrated
review060eea1a, all independently root-read. Preparation reportc3d5a66e and five
frozen payloads af5291d3/8fd360ee/b597bd32/f4be9537/fd6063db remain immutable.
Root rechecked full graph and exact before-images immediately before adoption.
Both genuine test-first failures and final commands are recorded in
schema-release-root-verification.md. Final combined705 pass1warning includes
all new schema tests, both full affected migration modules, package wiring,
positive/negative graph and synthetic install/upgrade gates, plus release async.

Schema6 Python files Ruff/checkformat pass; migration strict mypy pass. Root
formatting before-images and diff08a64677 preserved; full AST comparison3/3 equal.
Final8manifest unchanged across combined gate. SQLCipher encryption backup,
round-trip/transactionalDDL failure, source/schema preservation and all positive/
negative data-shape constraints run against actual private synthetic databases.

## Remaining work and ownership

No repository installation/coverage-complete marker, start/CAS/source binding,
mandatory producer fence, startup/cleanup terminalization, read/API/UI or genuine
GateB audit evidence is supplied by this schema. Never claim Task3 complete from
schema tests. Future repository persistence module still must not be broadly
collected before its actual dependencies exist.

Root remains sole Python/SQL; all root handles terminal. Source-only agents have
returned. Build tool availability probe found hatchling absent in existing .venv;
no install/workaround or actual wheel claim. Original profile20manifest and
accounting sources preserved. All Git/external/installed/majorpolicy holds persist.
FullPhase1 remains ACTIVE; next engineering step is authentic repository/source
verification and its accepted mandatory producer ownership integration.
