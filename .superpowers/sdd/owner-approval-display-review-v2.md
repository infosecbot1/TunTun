# Approval display Task1 corrective review v2

## Spec Compliance

**Spec compliant.** I1 and M1 are closed. The original v1 review remains applicable
to the unchanged implementation. This rereview examines the four corrective
regions in the before-relative v2 packet, not a new whole-increment approval.

- `apps/admin/src/api/owner-console-client.ts:1774`: the approval-only comparison
  adapter truncates fractions to six digits and pads shorter fractions, retaining
  the original offset before delegating to the unchanged aware comparator. This
  matches Python microsecond ordering without changing stored/displayed strings,
  public timestamp schema, or unrelated client guards. **I1 closed.**
- `tests/contract/test_owner_api_lifecycle_dtos.py:320` and
  `apps/admin/src/api/owner-console-client.test.ts:1333`: paired witnesses exercise
  equal-after-truncation creation/expiry and review/expiry rejection, valid
  one-microsecond ordering, and creation/review equality across offsets. Client
  accepted pages are compared to the original response, protecting preservation
  of the timestamp strings.
- `apps/admin/src/app.test.tsx:1090`: the stale-result negative assertion now
  targets the actual localized guardian-review heading; the fresh-row positive
  assertion remains. It can detect the regression that the obsolete raw-string
  assertion missed. **M1 closed.**

## Strengths

- The correction isolates precision adaptation to approvals and leaves the
  shared exact comparator intact; it does not narrow the public wire format.
- Tests cover both false acceptance and false rejection at submicrosecond
  collision boundaries instead of only one representative fractional timestamp.
- No generated artifact or Python DTO change is introduced by the correction.
  Root reports eight other task hashes unchanged and all twelve current hashes
  matched; the packet shows no new route or mutation authority.

## Issues

### Critical

None found.

### Important

None outstanding.

### Minor / qualification

**M2 retained:** the corrective implementer report records one inherited LangGraph
pending-deprecation warning in the 76-test Python gate. It remains disclosed and
unsuppressed, not evidence of a defect introduced by this task.

## Evidence boundaries

- Read the entire appended corrective report and the corrective packet regions,
  including full boundary matrices and the complete normalization function. No
  changed source was reread outside the packet and no outside-code check or test
  rerun was needed. No display source/test mutations were made.
- Implementer records focused RED and GREEN, 76 contract tests, 484 admin tests,
  and scoped statics; those are reported execution evidence, not independently
  rerun results. Root owns fresh independent gates.
- Cannot verify here: backend complete-evidence admission, reader current
  guardian hint preflight, actual stale-hint resolver denial, token integrity,
  and production approval-reader composition. Those remain later task gates.
- Concurrent isolated schema test handle67796 remains owned and retained; it
  neither validates nor changes this display verdict.

## Assessment

**Task quality: Approved.** The corrections close the specified decoder-parity
and stale-test defects with narrow, maintainable changes and behavioral witnesses.
