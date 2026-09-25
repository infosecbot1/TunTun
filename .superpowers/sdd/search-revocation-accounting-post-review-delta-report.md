# Search revocation accounting post-review delta report

Status: production and focused regression sources are frozen for independent review.
The final A/B caller reruns remain pending. This is not root acceptance or runtime-lane
return. The original review diff and report remain unchanged at SHA-256
`c03051ccf36a2796c6f56747f1b2e350e5a0e35481c75a12acf74e24b7ceb6ea` and
`9804ebfe10c794c4c91c3c4efdd2abe209b70475b9df06e27917cf6a7434c784`.

## Review corrections

- `BudgetGuard.settle_in_transaction` now verifies the complete provider-call to
  reservation identity tuple before any conservative call mutation, reservation
  settlement or ledger insertion.
- `BudgetGuard.require_releasable_in_transaction` verifies an exact sole claim-begun
  provider call, complete reservation binding, empty usage/terminal charge fields,
  zero ledger rows, and authentic pricing. It returns the exact primitive call ID.
- The revocation finalizer compares that proof to the retained route call before release
  writes. Pricing quarantine is translated to `ProviderRevocationEvidenceQuarantined`,
  so the direct owner rolls back/exits before detached freeze and the bound facade
  surfaces the same request/reason to its outer owner.
- Negative tests snapshot the complete target route, consume marker, call, reservation
  and ledger chain and restore disabled foreign keys in `finally`. The bound-owner
  quarantine proof covers both sent and initial claim-begun pricing corruption.
- The successful terminal replay characterization covers exact and conservative signed
  receipts, read-only replay after unrelated monthly totals change, tampered receipt
  rejection and coherent route/call binding rejection.
- Three caller fixture corrections select existing full-head SQLCipher fixtures or
  compare the actual schema revision before/after. The release partial-runtime test now
  patches the services-only builder actually used by its script.

## TDD and focused runtime evidence

- Review-finding RED:
  `.venv/bin/python -m pytest 'tests/integration/search/test_search_revocation_accounting.py::test_initial_conservative_settlement_rejects_call_reservation_binding_corruption' 'tests/integration/search/test_search_revocation_accounting.py::test_initial_unsent_release_pricing_quarantine_rolls_back_before_freeze' -q -m 'not live_cloud and not reachy_hardware' --tb=short`
  — chunk `f4a725`, exit 1: both tests failed with `DID NOT RAISE`.
- Review-finding GREEN: the same command — chunk `aaa9e8`, exit 0: 2 passed,
  1 known warning in 0.98s.
- Accounting plus successful-terminal replay:
  `.venv/bin/python -m pytest tests/integration/search/test_search_revocation_accounting.py tests/integration/search/test_search_revocation_successful_replay.py -q -m 'not live_cloud and not reachy_hardware' --tb=short`
  — chunk `3c4e7d`, exit 0: 20 passed, 1 known warning in 8.86s.
  The replay module's first run (chunk `585ec3`) had 4 passes and one test-construction
  failure: strict Python validation was incorrectly applied to JSON UUID/datetime values.
  Replacing it with the contract's JSON parser preserved the intended signed-receipt
  tamper and made the combined gate green; this was a test correction, not a production
  behavior change.
- Accounting plus accepted ordinary cleanup:
  `.venv/bin/python -m pytest tests/integration/search/test_search_revocation_accounting.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_revocation.py tests/unit/privacy/test_route_receipts.py -q -m 'not live_cloud and not reachy_hardware' --tb=short`
  — chunk `1b2125`, exit 0: 51 passed, 1 known warning in 11.26s.
- Identity/composition:
  `.venv/bin/python -m pytest tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_production_container_wiring.py -q -m 'not live_cloud and not reachy_hardware' --tb=short`
  — session `86125`, terminal chunk `6e96db`, exit 0: 89 passed, 1 known warning
  in 31.61s.
- Corrected fixture cases:
  `.venv/bin/python -m pytest 'tests/integration/identity/test_local_authentication.py::test_subject_revocation_closes_local_auth_authorities' 'tests/integration/storage/test_enrolled_face_templates.py::test_reader_scope_filters_and_operations_do_not_write' tests/security/test_persisted_suppression_receipts.py -q -m 'not live_cloud and not reachy_hardware' --tb=short`
  — chunk `f0b2d2`, exit 0: 21 passed, 1 known warning in 19.36s.
- Release script lifetimes initially failed because four cases patched the removed full
  identity builder (chunk `db982e`: exit 1, 4 failed/9 passed). After the one-line seam
  correction, the same two-module command ended at chunk `fcbb93`, exit 0: 13 passed,
  1 known warning in 1.66s.
- Ruff check for all delta tests ended at chunk `1301af`, exit 0. Mypy for the two
  corrected production files ended at chunk `7c547b`, exit 0.

The warning is the known LangChain pending-deprecation warning.

## Exact diff and hashes

The cumulative post-review diff is
`.superpowers/sdd/search-revocation-accounting-post-review-delta.diff`, SHA-256
`b29526da3da985bccfcb6098017ddc33a602cbb09888bca537c0e2d27a8e9d25`.
It is cumulative against exact dirty baselines for the principal and A/B files so the
independent reviewer need not reconstruct the frozen intermediate bytes.

- guard: `6c99a82e57151f59dce1a28e149005b84112fffde7dd20501f1d5002f5797f42`
  -> `0e7e5e9701a73365f1241e33c285c79fc87f5405a75d63474fe4fed2bcdd48b5`
- identity repositories:
  `bedebc06c89d88396fd1fded9a3e2b7cc5a90c357ba9ee9138aa205f8f66bcee`
  -> `e9bc99be0288b532cc5d96931cd2ba6584e60140db9cd1a58c8f8d3195ca3251`
- accounting regression:
  `c2a970e24f666f72906e3fd18f310adc018ca5f40e1e97ce9684ef413b90a5ef`
  -> `5afe49473678518d85c69c115d1b9b5ad4810669b4c1c764acd02327144802c3`
- accepted receipt regression, reconstructed and accepted-hash verified:
  `2a503bf2b4a1b99f4b657a57dfd7091a90bd04e0021759b997c67549333af633`
  -> `3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0`
- accepted revocation regression, reconstructed and accepted-hash verified:
  `034ef7a66fd1133562c228714da5bb636eab6ee7ff251c3a1d7c68c0dcdd6850`
  -> `c90c486e9984c285cfabe88ddb35cf869009dac5649ef39bcdbd8c60564664d2`
- local authentication:
  `1b13dcef19974b752e6054a5dc84f6643c014a8f5af611b4e238faeb028aefc1`
  -> `4e8786b87dcf29ca1c4cd27a3206a8243fdedfff73b5bef584b62e06a4720ae9`
- enrolled faces:
  `a858ee51234e0b94dd2eb56963ba5c118e596ecd7dc602628691985176698e77`
  -> `168ae1b2ab9a62f7c01a4dd09af53180b995f09977ad9f21be294f179d54333a`
- persisted suppression:
  `cb015c9edc979a19d220b54ad7218506b5249ea9c9c91da843dc94160c4cd83f`
  -> `bd59435ee350c8f6f100848cf2592f70a5741103d8f10be8d62ca83cad86f3a8`
- successful replay is new at
  `6235c90039ab0929c34297d286b08e732d4f0f0b90a22348cdb5c507b727017a`.

No exact immediate pre-accounting copy of
`tests/integration/storage/test_release_partial_runtime_lifetime.py` was captured. The
diff labels an older immutable reference
`.superpowers/sdd/backup-view-before/tests/integration/storage/test_release_partial_runtime_lifetime.py`
at SHA-256 `f273a80d5145d323acab0e6134e524b589ee46cbdde512a5b3dc6b8f1b7397ae`;
it differs from current SHA-256
`ac471020833c46093ad546a906ed8e069a6bf06b003980ace3b41b14e8b4bc65`
only by the concrete one-line builder-name correction. This is an older-reference
comparison, not an exact immediate dirty-baseline claim.

## Pending runtime

The final explicit A/B caller reruns and final all-owned Ruff/static gate remain pending.
No runtime is live at this freeze point.
