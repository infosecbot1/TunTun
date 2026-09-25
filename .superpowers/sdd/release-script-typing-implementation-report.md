# Release-script type-contract repair — implementation handoff

Status: **PREPARED / AWAITING RUNTIME**

Date: 2026-09-23  
Branch/worktree supplied by root: `feat/live-cloud-production-composition` at
`f779ee8`, intentionally dirty and preserved.  
Authority: source-only implementation of the bounded release-script typing
repair. Root/profile_search_cleanup_implementation retains sole Python, import,
pytest, mypy, Ruff, SQL, and Node execution authority until explicit transfer.

## Requirements and evidence read

- `.superpowers/sdd/release-script-typing-implementation-brief.md`
  - SHA-256:
    `070e03f6ff1c175e00015fda25771b1c56bec535188874f59f498f322adeb1db`
- `docs/superpowers/specs/2026-09-23-release-script-type-contracts.md`
  - SHA-256:
    `e78e806af18ae386c36160f558b70838f8e78d59246f6509e1508b41cbf45e1b`
- `.superpowers/sdd/release-script-typing-diagnosis.md`
  - SHA-256:
    `4bccbca132b7a9f90ca1972e86c8210be5eb4a9c6f341b5785931ae972e8d9bb`

Root's accepted static RED is terminal `417b6d`: 19 diagnostics across the
five scripts. The delegated repair targets the 18 local typing/inference
diagnostics. The missing `jsonschema` stub diagnostic is dependency-held and
remains intentionally open. This implementation did not add an ignore,
suppression, stub, adapter, dependency/config/lock edit, or installation.

## Authenticated before-images

The six files actually edited were copied with the patch mechanism before the
first edit to
`.superpowers/sdd/release-script-typing-before/`, then authenticated with
`cmp` and SHA-256:

| File | Before SHA-256 |
|---|---|
| `scripts/record_family_stage.py` | `45efcb05cc9b58acddb5682440606a6eed67c7a0001374d5d94c430adc070673` |
| `scripts/run_acceptance.py` | `e466173cd1363e2d33abfcba5c91a1170331448d8d4eddc6da0b5f52388434c7` |
| `scripts/release_ceremony_composition.py` | `93a53e17d1e27fd79fd9ed434b9552204480a8e7473474cc05f863faabe5f6c1` |
| `scripts/approve_family_review.py` | `7c0b4757d1cb600b5d93a14de68f6d973fa666c43303c7a4011905ddd9189ae4` |
| `scripts/approve_p1r0.py` | `5e1dc1352771d2e656a22a9bc2fbf212ad7b6176a7575d09ffa952a874e79daf` |
| `tests/acceptance/test_release_action_approval.py` | `91e4030a60259ab8cdcfe66722bc662168c1c9d18d324aad5a6aff97e20f8e58` |

The five production hashes exactly matched root's delegated baselines before
editing. The second authorized test module,
`tests/acceptance/test_release_ceremony_family_actions.py`, was not needed and
was not edited.

## Prepared source changes

- Replaced the two dynamic observation keyword splats with the specified eight
  exact-int and three exact-bool keyword arguments; retained the existing
  parsers, constants, surrounding validation, and field order.
- Declared the family review collection as
  `tuple[SignedEvidence, ...]`; retained the conditional adult review append.
- Returned `canonical_mapping_bytes(payload)` directly after the existing
  copied-payload signature removal.
- Added four private local protocols and four TypeGuard predicates whose bodies
  repeat only the existing callable admission checks. Constructors still accept
  `object`, use the same ordered short-circuit admission, raise the same exact
  TypeError messages, and retain all exact result checks.
- Made the P1R0 commitment return contract `Commitment` while retaining the
  same delegated runtime call.
- Added the eight specified concrete composition builder return annotations
  through TYPE_CHECKING imports, removed only the two related verifier
  `cast(Any, ...)` wrappers, and left all unrelated repository-port casts
  unchanged.
- Typed only the three post-admission internal release action request parameters
  as `FamilyReviewApprovalRequest | P1R0ApprovalRequest`; public entry points
  remain `object`-accepting and keep exact-class checks.
- Added parameterized constructor compatibility coverage for missing and
  non-callable forms of all six required methods:
  `execute_family_review`, family `commitment`, `verify_owner`,
  `execute_p1r0`, P1R0 `commitment`, and `verify`. Each case instantiates
  the actual persisted service with the other role well-shaped and asserts the
  existing exact constructor TypeError.

No release authorization, signature bytes, async await/drain/close order,
one-shot/used-receipt behavior, request/result exact checks, schema, SQL,
secrets, Keychain, installed data, device, ceremony, or external state was
changed.

## Frozen source hashes

| File | Prepared SHA-256 |
|---|---|
| `scripts/record_family_stage.py` | `fc097920d2ca5e472f75a1a9b4afe3f063d5687191d0c7066d89777534954875` |
| `scripts/run_acceptance.py` | `3c324da0f295b75d09228652d9ed66b0f8cd14b71fb0b57070022579b9335aa4` |
| `scripts/release_ceremony_composition.py` | `c6cbb869a32d8cb84f11ed25c9691ac02cf8bed687461281493fd3fbcbfb00ea` |
| `scripts/approve_family_review.py` | `e465265f392895b8aff598d749b8f54293ccd66d6a3ad774c1f8f2c48e5770a7` |
| `scripts/approve_p1r0.py` | `1dca483c158897f4854fff48f24628b17fe4342732a577dc18c50d9f16c39863` |
| `tests/acceptance/test_release_action_approval.py` | `dad33fbdedf9ff35a166dc6b6361afbcbb4e36960d43f4de4ffa39248f1a8e84` |

The exact before-to-prepared review package is
`.superpowers/sdd/release-script-typing-review.diff`:

- 399 lines, 15,223 bytes
- SHA-256:
  `5ee7518fe50bc9622baeb9238feafdeee415e5a3d10efc27fbdc8fa2a0a5ac62`
- Authenticated by recomputing all six labeled unified diffs and piping them
  to `cmp - .superpowers/sdd/release-script-typing-review.diff`.

Source-only review found only the six owned file deltas represented in that
package. No Git staging, commit, merge, push, worktree mutation, cleanup, or
subagent action was performed. No persistent terminal session was opened, so
there is no terminal handle; all allowed shell checks were one-shot reads.

## Commands and gate state

Executed source-only command families:

- `shasum -a 256` on the brief, spec, diagnosis, before-images, prepared
  files, and review diff.
- `sed -n`, `rg -n`, `find`, `wc`, and `awk` for read-only inspection.
- `cmp` for before-image byte identity and review-package authentication.
- Labeled `diff -u` from each exact before-image to its prepared file.
- Patch operations only for the six before-images, six owned source/test
  changes, review diff, and this report.

Intentionally not executed under the sole-runtime hold:

- Python or imports
- pytest
- mypy
- Ruff format/check
- SQL or Node
- live/provider/Keychain/device/ceremony paths

The constructor cases are compatibility tests for existing behavior; they are
not claimed as a newly observed behavioral RED. The genuine TDD RED provenance
is root terminal `417b6d`. No GREEN, PASS, DONE, diagnostic count reduction, or
runtime result is claimed.

## Required runtime handoff

After root explicitly transfers sole runtime authority, run the exact focused
acceptance command from the implementation brief, Ruff format/check on the six
changed source/test paths, and strict mypy on all five scripts together. The
typing target is removal of the original 18 local diagnostics with the one
missing-`jsonschema`-stubs diagnostic still reported nonzero. Then run the two
named async lifetime tests and the relevant existing release-async tests
selected by the authorized runtime owner. Investigate and report every new
diagnostic; do not suppress it.

Until those gates are run and independently reviewed, status remains
**PREPARED / AWAITING RUNTIME**, not DONE or PASS.
