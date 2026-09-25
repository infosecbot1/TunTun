# Profile-search archive tests — root source review

2026-09-23. SOURCE-PREPARED ONLY, not execution or backup/deletion acceptance.

Root read the full 423-line initial dirty-before diff c1a829/bfb5ab, authentic
producer/report details, and existing target inventory/key/factory interfaces.
Root found that returning a custom frozen accounting dataclass through run_sync
would reconstruct it into a different module-owned record type (repository
facade source f12abc), breaking equality with a directly constructed archive
record. The same author corrected the worker return to plain nested tuples;
all complete row values remain compared. Root read corrected source/report and
independently verified all four hashes and exact diff byte-match in 82c10f.

Frozen source: tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py
SHA-256 2059af3497456afae5b455bb0743fb4c3aa7f74c59bb7fc3e6db9ba72e8919af

Immutable original: profile-search-archive-before/test_delete_backup_no_resurrection.py
SHA-256 a09d37d0967174f8626398ebdaaf2bd255772a7ea2308477d6fbf57ad15e3a12

Exact dirty-before diff: profile-search-archive-test-preparation.diff
SHA-256 98acc34a617c98bfc8c9bec631b904b95302e24c9d96fcaa3b9c5a3ece6de6b5

Report: profile-search-archive-test-preparation-report.md
SHA-256 39046c4303f869a5b5cc6d469074aec73d600ea3b73ead86d69a1a1b01679e91

The existing four crash-boundary cases and the creating-row adoption case now
prepare an additional genuine target-owned settled search chain before deletion.
The helper uses lifecycle keys/clock/configuration, real reservation, consumed
route/call, signed usage, settlement and receipt store. Existing unrelated raw
unsent inventory is preserved; it is not relabeled as genuine settled evidence.
After BackupReader verification, the actual decrypted scratch SQLCipher snapshot
is queried for exact route/receipt/marker absence and unchanged exact accounting
rows. Existing active-profile and physical old-archive assertions remain.

Missing prerequisite: exact production profile search destruction plus required
source-integrity guard. No runtime/import/static/SQL/process-kill verification
was performed by root or author. The future owner must establish intended
behavioral RED/GREEN and inspect all crash-boundary outcomes; a prepared test is
not a passing test. Keep this module out of premature accounting gate expansion.
Archive production, migration, Git and installed/live state were not changed.
