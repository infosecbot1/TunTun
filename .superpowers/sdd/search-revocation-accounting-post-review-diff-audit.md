# Accounting post-review diff audit — 2026-09-23

Root read the post-review report completely (7e2adf) and independently compared
every section of frozen delta `b29526da3da985bccfcb6098017ddc33a602cbb09888bca537c0e2d27a8e9d25`
against read-only `diff -u` output with the artifact's exact labels and references.
Ten sections matched; zero mismatches. Only trailing final whitespace was
normalized for comparison. This verifies reference/current diff reproducibility,
not runtime behavior or otherwise missing historical provenance.

Classification: six captured baselines, two accepted-hash-verified reconstructed
baselines, one new file, and one explicitly older-reference-only comparison.
The older reference is not silently counted as an exact immediate task baseline.

| Path | Reference classification | Match |
| --- | --- | --- |
| `apps/core/src/tuntun_core/services/budget/guard.py` | exact-captured | yes |
| `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py` | exact-captured | yes |
| `tests/integration/search/test_search_revocation_accounting.py` | exact-captured | yes |
| `tests/integration/search/test_search_receipts.py` | accepted-hash-reconstructed | yes |
| `tests/integration/search/test_search_revocation.py` | accepted-hash-reconstructed | yes |
| `tests/integration/identity/test_local_authentication.py` | exact-captured | yes |
| `tests/integration/storage/test_enrolled_face_templates.py` | exact-captured | yes |
| `tests/security/test_persisted_suppression_receipts.py` | exact-captured | yes |
| `tests/integration/storage/test_release_partial_runtime_lifetime.py` | older-reference-only | yes |
| `tests/integration/search/test_search_revocation_successful_replay.py` | new | yes |

Independent reviewer read all3291 delta lines and approved SOURCE only,
C0/I0/M0, closing both earlier Important findings. Root read its complete report
(f626e9): `search-revocation-accounting-post-review-independent-review.md`,
SHA-256 `e4e038f236978ccc4ef5f1140c2c938a0b34488a589233ac81ba60aaa4f8f264`.
Original diffc03051cc/report9804ebfe were independently rehashed unchanged7e2adf.

Root source262d2a confirms full-target snapshots, bound sent/claim-begun
parameterization, FK restoration, and JSON-mode parsing for the signed tamper.
All reported test counts remain author observations until explicit runtime-lane
transfer and root verification. A51792 was last confirmed live by its owner;
no observation timeout authorizes a replacement process.

Identity-support and release-lifetime attribution limits remain disclosed.
The unrelated-monthly-total replay case does not cross a cap; source inspection
supports absence of cap recomputation, not an exhaustive behavioral threshold test.
Full accounting acceptance and all later Phase1 requirements remain outstanding.

