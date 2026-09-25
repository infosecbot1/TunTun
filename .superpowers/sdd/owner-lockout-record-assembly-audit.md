# Owner-lockout neutral-record assembly audit

2026-09-24. Source-only audit of the frozen main plan
`docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md`, SHA-256
`a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`, and
record/scope/capacity appendix `149507aa2f013cd09cb7586816b73f3ae7dcf9388d6263332887a375fde5e9a5`.
Read the complete record-target blocks, historical records/schema preflight,
appendix's record fixture/linkage and overflow boundaries, and actual imported
APIs. No Python, imports, tests, native work, Git, network or production edits.
This audit owns only this Markdown and does not review a concurrently assembled
production afterimage or claim a runtime result.

## Assembly disposition

No concrete current-API conflict found in the complete neutral-record recipe.
It comprises **five code blocks**, not only the first strict-payload and aggregate
sections. Include the late provenance projection and qualification reader. The
snapshot/receipt helpers are required additions to the generic MAC/shape parser,
not optional adapter validation. There is no second replacement definition of
these record symbols in frozen `a7e728f0`; do not leave duplicate historical
versions in the resulting module.

| Assembly order | Exact main-plan code lines | Required content / boundary |
| --- | --- | --- |
| 1 | 1057–1589 | Imports; validators/type aliases; `StrictRecord`; complete scope and all reservation/candidate/factor/replacement/login/qualification records; frozen counts/intent; retirement kind/member/snapshot/receipt/selection; `parse_record`; conservative `require_retirement_capacity`; authenticated scalar projection; commitment protocol and the complete authenticator, including `parameter_commitment`. Stop before adapter facade registration at 1608. |
| 2 | 1688–1947 | Add `dataclass` and `canonical_bytes` imports at module top; `RunState`, exact `_RUN_COLUMNS`, `replacement_parameters`, `OwnerLockoutRun`, pending-time check, immutable view, `run_view`, `run_columns`, complete cross-phase linkage and `parse_run_columns`. |
| 3 | 1967–2008 | Add neutral `OwnershipIntent` import; `scope_from_authenticated_installation` with both exact domain-separated canonical source/installation commitments, enforced-null setup ID and explicit composition provenance. It does not verify files or acquire authority. |
| 4 | 2537–2630 | `_require_projection`, `parse_snapshot_columns`, strengthened `parse_receipt_columns` with mandatory keyword-only `allowed_run_owned_locators`. Include the whole receipt membership/immutable/version/lifecycle loop, not only MAC/projection checks. |
| 5 | 2649–2708 | `parse_qualification_columns`: authenticate qualification and login rows in their separate domains; exact projections and scope/run/replacement/factor/retirement/time/proof-key links. Historical reader only, not Task 4 login/DPoP production. |

Function definitions may move for normal organization, but prerequisites must
remain available when called. Consolidate imports rather than embedding them
between definitions. The first block already contains
`OwnerLockoutRecordAuthenticator.parameter_commitment`; aggregate-section prose
does not require redefining that class or adding a duplicate method.

## Exact imports to retain

Standard library: `base64`, `hashlib`, `hmac`, `Mapping` from
`collections.abc`, `dataclass`, `datetime`, `timedelta`, and
`Annotated`, `Literal`, `Protocol`, `TypeVar`, `UUID`.

External/neutral dependencies:

```python
from pydantic import (
    AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator,
)
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import (
    Commitment, canonical_bytes, canonical_mapping_bytes, parse_bounded_json_value,
)
from tuntun_core.services.auth.dpop import (
    _public_key_from_canonical_jwk, canonicalize_p256_jwk_json,
)
from tuntun_core.services.auth.owner_lockout_proof import OwnerLockoutProofScope
from tuntun_core.services.auth.persistence import WebAuthnCredentialRecord
from tuntun_core.services.identity.installation_ownership import OwnershipIntent
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
```

Do **not** copy adjacent `owner_auth_repository_facades`, neutral UoW ports,
challenge/factor verifiers, SQL projection/epoch/repository implementations,
installed-context readers, lease or committer into this module. In particular,
do not import `PrivateCommitmentService` or identity `runtime` here: the records
module consumes the existing `PrivateCommitmentsPort`; configured composition
supplies the concrete service. The historical preflight explicitly identifies
that dependency-cycle risk.

## Later strictness that must survive assembly

- Frozen `RetirementCounts` has exactly eleven fields, aggregate <=4096 and
  `from_members`; do not regress to the earlier mutable dictionary draft.
  Snapshot parser compares these counts, complete scope/run/recovery generation,
  canonical snapshot commitment and SQL `member_count`, then checks conservative
  capacity again.
- `VersionOne` uses the **before** exact-int validator; reservation validates
  curve membership after public-only canonical JWK validation. `MAX_GENERATION`
  is `9007199254740991`, not SQL's independent signed-int64 ceiling.
- `RetirementMember` has per-kind canonical locator, version-null and lifecycle
  rules. `RetirementReceipt.exact_member_pair` only validates structural matching;
  the later authenticated receipt parser additionally requires six exact
  run-owned locators, no overlap with prior frozen members, unchanged prior
  members/immutable commitments, correct increments for canonical credentials
  and admin sessions, and exact per-kind resulting lifecycle. Both layers are
  necessary; neither replaces the other.
- `parse_run_columns` validates exact key inventory, MAC, bounded canonical
  phases/binding, state/revision/null groups, strict typed scalar projection and
  candidate/binding/factor/replacement linkage. Candidate expiry must remain
  within reservation expiry. Appendix's corrected expiry test reauthenticates
  the changed reservation commitment so this deadline check is actually reached.
- `finish_proof_scope` hashes only immutable reservation/candidate/binding/factor
  content, not mutable run state/revision or the eventual replacement receipt.
  It constructs the already accepted proof scope; do not copy the earlier proof
  implementation or obsolete proof tests from main lines 852–1043.
- `parse_run_columns` alone does **not** prove snapshot/receipt/qualification
  membership. Its bound repository caller must call the late authenticated
  readers before returning authority. Including the qualification payload and
  reader does not authorize producing that terminal state.

## Actual API checks and scope exclusions

The existing DPoP helpers accept bytes and provide separate canonical-public-key
and P-256-point checks, exactly as used. Existing `WebAuthnCredentialRecord`
fields match `canonical_record`; that method requires the full reservation,
not `run.scope`. Existing `ActionBinding` derives from `ContractModel`, so
`canonical_bytes(binding)` is valid; `StrictRecord` instead correctly uses
`canonical_mapping_bytes` for its own canonical representation. The accepted
proof scope accepts exact UUID, 32-byte immutable commitment and canonical key
bytes in the supplied constructor order. The concrete private commitment
service exposes `commit_private(purpose, payload) -> Commitment`, matching the
neutral protocol without importing the concrete runtime.

Actual bounded JSON API supports the explicit 1MiB/12-depth/16,384-container/
65,536-token settings. Its `ContractParseError` derives from `ValueError`, so
capacity's planned translation catches actual parser exhaustion. Normal record
parsing deliberately retains strict parser/Pydantic errors; this audit does not
invent a new blanket exception-normalization policy.

The appendix's narrow overflow preflight at 649–663 belongs only in
`services/auth/owner_lockout.py`, immediately after real authenticated SQL-linked
selection and before final factor/challenge consumption or retirement. It adds
no new records-module function and does not replace receipt-version validation
or SQL's defensive overflow checks. Native fixture/support additions and the
eleven SQL tests likewise do not belong in this pure module.

## Checkpoints for ROOT's independent verification

Staged pure tests remain unchanged checkpoints:
`tests/unit/auth/test_owner_lockout_records.py`
`68a660c7da98371b110f835275492bca4ae06a964c80e341c920fad5f4517587` and
`tests/unit/auth/test_owner_lockout_record_links.py`
`bca2943ec08fdf1c78031697eb0a42aebe3fa32e43d6201adf61185955ff03f9`.
They are the accepted finite 10+30 case scope, not proof of every repository or
historical qualification path. Preserve existing proof implementation
`47e68933620829a4d0629b26ac0130261c1a94d86fa506f4cdae8d88a5093ff9`.
ROOT owns RED/GREEN, type/lint checks and the actual-source afterimage review.
Annotation/narrowing fixes required by those checks must preserve the strict
boundaries above; this source audit makes no claim that unexecuted draft typing
already passes a checker.
