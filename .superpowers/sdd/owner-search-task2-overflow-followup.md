# Task2 minor M2 — staged direct projector overflow tests

Independent follow-up reviewee25a1ad fully root-readba14c6: Spec and Quality
approved C0/I0/M0, exact patch/before/after hashes matched. M2 is CLOSED after
actual4-case verification and this review. Whole-Search review still includes
the amended test; no further M2 implementation is pending.

PROMOTED AND VERIFIED after Task3 runtime release. Root preserved the exact prior
test as owner-search-task2-overflow-before.py (886e6265), then promoted the patch.
Amended test SHA84c091e8; Ruff check/format9729a6 passed. Root whole175-storage plus
29-pure/catalog/dependency aggregate63886 ->2c3f04 passed204tests,1 known warning.
All4 new overflow cases passed. No production source changed. The old Task2
manifest remains historical for this amended test; final Search review includes
the follow-up. No fresh TDD RED was claimed for post-implementation coverage.

The adjacent apply_patch payload adds four direct pure-projector checks: seventeen
profiles and257 backups, each with a no-match query and normalized-empty query.
All input record constructors remain real, IDs distinct, labels valid and backup
handles distinct72-character Base32 payloads. Thus neither duplicate identity nor
an invalid row can satisfy the intended ValueError oracle accidentally. Removing
the respective bound would return an empty view, not trigger another validation.
The empty query additionally witnesses that bounds are enforced before the early
empty-projection return. No production behavior or contract change is proposed.

Base tests/unit/api/test_owner_search_projection.py:
886e62658b368f1ba47ebbb242053d8ae54db3d54fbafc5e171375f29871f562.
Root inspected helpers, existing limit matrix and exact guard messages8ce071.
This is post-implementation coverage for existing branches, not a new TDD RED claim.
Promote only after explicit runtime handoff; run the full pure projection/catalog/
dependency-direction gate and scoped Ruff check/format, record updated hashes,
and include this diff in final independent Search review. Until then M2 is OPEN.
M1 upstream warning remains visible and unrelated configuration stays unchanged.
