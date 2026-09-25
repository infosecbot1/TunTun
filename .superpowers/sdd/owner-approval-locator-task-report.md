# Owner approval locator Task4B report

## Status

Implementation and the bounded v2 test-evidence correction are complete. All
three owned paths are frozen pending independent v2 review; both production files
have remained byte-for-byte frozen since the v1 source handoff.

## Behavioral RED

Command:

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_locator_compatibility.py::test_real_builder_prepares_pending_child_from_stateless_token -q --tb=short
```

Terminal handle: `15331` (chunks `5103db`, `912ef5`, `fd509e`, `a3e5a2`,
`61403b`, `e23e3d`, `ba3e91`, final chunk `6c69cb`).

Result: exit `1`; `2 failed, 1 warning in 25.52s`.

Both parameterized variants reached the actual production builder/mapper and
failed at the expected unchanged legacy resolver boundary:

```text
apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py:156
PermissionError: memory_approval_locator_unavailable
```

The failures were:

- `MemoryApproveIntent`
- `MemoryRejectIntent`

This is the required behavioral RED: a correctly sealed `appr_r1_` request token
is currently treated as a legacy locator and cannot be resolved. There was no
import, collection, fixture, crypto, staging, authority, or cleanup failure to
repair in the new test module.

The one warning is the inherited `LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py:17` about the future default for
`allowed_objects`.

## Frozen hashes after RED

```text
41f083f0f9e0e6808074aa3dfbf17bd09cd9549218d9ba9268363b9494151ecd  tests/integration/storage/test_owner_approval_locator_compatibility.py
6e9ae61551b2e217dd55b56e18f56560d03c79727cf249b1f6b319d9d6412a3b  apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
a4ac2b8c2ae8f3334993bf2a0cf42b06673d51dd51e15d47618fd9f98b4a2ca8  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
```

The two production hashes match the exact brief beforecopies. The new test file
was not changed during this RED-only release.

## Remaining work

Implementation and all author gates are now complete. Full Task4 acceptance still
awaits independent review and root verification. The separately accepted codec
invalid-version coverage remains the version-shape witness; this test module does
not fabricate a version-2 database transition.

## Minimal implementation

- `SqlMemoryApprovalLocatorService` now requires an `OwnerApprovalTokenCipher`.
- An exact `appr_r1_` prefix is authenticated and opened before legacy digest or
  locator-table access. It admits only memory/version-1/pending-at-issuance tokens
  with a non-null UUID target.
- The authenticated target is compared in the initial proposal metadata gate,
  before profile, guardian, consent, or private proposal body loading.
- Existing current guardian, consent, captured authority, commitment, proposal,
  replacement-target, and owner checks remain in the shared `_load_current` path.
- Token and session expiries are checked again from a fresh clock reading after
  all awaited admission work; the authenticated token expiry is returned as the
  locator expiry. No await follows this final check before return.
- Legacy issuance and resolution remain on the original digest/HMAC/table path.
- The sole real builder constructs the mandatory cipher from the existing action
  parameter root/key ID and the exact household ID; it does not create another
  authority service or change factory ownership.

## Focused GREEN and fixture correction

Focused GREEN command (handle `94348`, chunks `b6db0f`, `b3dfe9`):

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_locator_compatibility.py::test_real_builder_prepares_pending_child_from_stateless_token -q --tb=short
```

Result: exit `0`; `2 passed, 1 warning in 4.40s`.

The first complete compatibility-module run (handle `19192`, terminal chunk
`cdbd50`) produced `25 passed, 1 failed, 1 warning in 75.59s`. The only failure
was a genuine new-test fixture error: the synthetic expired proposal supplied
`decided_at` but omitted the non-null `decided_by_subject_id` required by the real
database check constraint. No production change was made for this failure.

The fixture was corrected to set status `expired`, the current UTC decision time,
and the current owner/guardian subject as `decided_by_subject_id`. The affected
case then passed on handle `60751` (`1 passed, 1 warning in 2.06s`).

The complete module rerun (handle `46128`, chunks `98028a`, `2c9c0e`, `b147c3`,
`ef1f10`) completed exit `0`: `26 passed, 1 warning in 65.41s`.

## Behavioral witness inventory

- Real pending child proposal preparation succeeds for both approve and reject,
  preserving the real proposal review, passkey assurance floor, child target, and
  authenticated token expiry.
- Real legacy `issue` and preparation remain supported.
- An authenticated wrong target is rejected before the profile, guardian, and
  private body loader sentinels or body SQL; the positive control reaches all
  three stages.
- Authenticated substitutions cover wrong key, key ID, household, owner, session,
  owner/profile/session generations, namespace, absent target, and history-at-
  issuance.
- Current-state denial witnesses use the real approve/reject mutation flow; the
  structurally valid expired row described above; deletion of the captured child
  authority; the real consent revocation service; a changed guardian/generation;
  and a revoked admin session. Non-guardian owner/adult attempts also deny.
- SQL observation proves a real legacy issuance inserts a locator. Direct
  new-token resolution performs no locator or approval request/event evidence
  table statement. Preparation separately performs no locator statement or
  `issue` call and is positively observed staging its legitimate action approval
  request evidence; it is not claimed to be read-only.
- Malformed new-prefix input never reaches legacy locator SQL.
- A real awaited profile admission delay advances the deterministic clock to the
  token deadline and is rejected by the final fresh-clock check.

## Static verification

Command (handle `89177`, chunks `7cfd29`, `d8c6ec`):

```sh
.venv/bin/ruff format tests/integration/storage/test_owner_approval_locator_compatibility.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py && \
.venv/bin/ruff check tests/integration/storage/test_owner_approval_locator_compatibility.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py && \
.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_locator_compatibility.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py && \
.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py
```

Result: exit `0`; two files were formatted, Ruff checks passed, all three files
were then confirmed formatted, and strict mypy reported no issues in the two
source files. Mypy emitted only the existing configuration note:
`unused section(s): module = ['LocalAuthentication']`.

## Final compatibility gate

Command (handle `64120`; chunks `282df6`, `9761e6`, `58c944`, `8bf081`,
`9ced9f`, `19b39b`, `c88738`, `fdd74e`, `957665`, `bac334`):

```sh
.venv/bin/pytest tests/unit/api/test_owner_approval_tokens.py tests/integration/storage/test_owner_approval_locator_compatibility.py tests/integration/storage/test_child_memory_approval_locator_migration.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/memory/test_child_memory_end_to_end.py -q --tb=short
```

Result: exit `0`; `171 passed, 1 warning in 300.62s`.

Every pytest run reported the same inherited `LangChainPendingDeprecationWarning`
from `langgraph/checkpoint/base/__init__.py:17`; there were no new warnings.

## Final three-path manifest and hashes

```text
d7913082f18df94103ee16591ea6791b307d41cb560561654b237b7baea0f14d  tests/integration/storage/test_owner_approval_locator_compatibility.py
c16b2d394ecb7029a42f5f592aa8ecbd10072e45556cf3e58759e3b31c8be9f7  apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
79a28a1d8494382c9af3f1ecd72c3dab3ee053a11edf93dc93b50973350f495b  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
```

The two production beforecopy hashes were recorded in the brief as
`6e9ae615...` and `a4ac2b8c...`; only the scoped resolver and mandatory cipher
construction/injection changed. The new test path had no beforecopy because it
was absent at baseline.

## Self-review and concerns

The new prefix cannot fall back to the legacy path, the target gate precedes all
sensitive loaders, legacy behavior uses the unchanged branch, and the post-await
expiry check is the final operation before synchronous result construction. No
private commitment fields, authority policy, schema, reader/history binding,
retention, or mutation authorization were changed.

No unresolved implementation concern was found. The inherited LangGraph warning
and the strict-mypy configuration note are disclosed above.

## Independent review v1 correction

Review I1 identified that the original expiry test called full mutation
preparation, whose unchanged downstream validator independently rejects an
already-expired action draft. That witness therefore did not isolate the
resolver's final fresh-clock fence. Review M1 also identified that the original
observer covered only the locator table while the report described broader
evidence-table behavior. Root verified both findings; no production defect or
production edit was requested.

The corrected expiry test calls the actual
`SqlMemoryApprovalLocatorService.resolve_in_uow` through the real harness and a
genuine owned UoW. It explicitly rolls the UoW back in `finally`. Its positive
control resolves immediately before the deadline and proves the authenticated
token expiry is returned. Its second call advances the deterministic clock to
the exact deadline inside the real awaited profile-admission stage and observes
resolver-specific `PermissionError`, without invoking mapping or staging.

The corrected SQL witness observes the exact locator plus memory/action approval
request/event evidence table names. Real legacy issuance proves the locator
observer sees an INSERT; explicit real SELECTs prove every evidence-table filter
is live. After clearing those positive controls, direct stateless resolution
produces no tracked statement. A separate preparation test proves it performs no
locator statement or `issue` call while positively observing the legitimate
`action_approval_request_evidence` INSERT.

Focused correction command (handle `78813`, chunks `d2f188`, `ba57e4`):

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_locator_compatibility.py::test_direct_new_token_resolution_writes_no_locator_or_approval_evidence tests/integration/storage/test_owner_approval_locator_compatibility.py::test_new_token_preparation_never_issues_or_touches_legacy_locator_rows tests/integration/storage/test_owner_approval_locator_compatibility.py::test_direct_resolver_rechecks_expiry_after_awaited_admission -q --tb=short
```

Result: exit `0`; `3 passed, 1 inherited warning in 14.33s`.

The first complete corrected-module run used handle `52150` (chunks `1b4c9f`,
`d27407`) and completed exit `0`: `27 passed, 1 inherited warning in 56.86s`.

Test-only formatting and lint command (chunk `f86021`):

```sh
.venv/bin/ruff format tests/integration/storage/test_owner_approval_locator_compatibility.py && \
.venv/bin/ruff check tests/integration/storage/test_owner_approval_locator_compatibility.py && \
.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_locator_compatibility.py
```

Result: exit `0`; one file formatted, Ruff passed, and the final file was already
formatted.

The complete module was rerun on the final formatted bytes with handle `68726`
(chunks `db7b9b`, `be3929`, `bb9235`, `2e3c8b`): exit `0`, `27 passed, 1
inherited warning in 64.51s`.

No five-module gate was duplicated after this test-only correction. The prior
author gate remained `171 passed`, and root independently reported its frozen-
production gate `80964` terminal with `171 passed, 1 inherited warning in
253.31s`, strict mypy passed, and three-file Ruff/format passed before releasing
the correction.

Final v2 hashes:

```text
d7913082f18df94103ee16591ea6791b307d41cb560561654b237b7baea0f14d  tests/integration/storage/test_owner_approval_locator_compatibility.py
c16b2d394ecb7029a42f5f592aa8ecbd10072e45556cf3e58759e3b31c8be9f7  apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
79a28a1d8494382c9af3f1ecd72c3dab3ee053a11edf93dc93b50973350f495b  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
```

The two production hashes exactly match the v1 freeze. The inherited LangGraph
warning is unchanged. No concern remains from I1 or M1.
