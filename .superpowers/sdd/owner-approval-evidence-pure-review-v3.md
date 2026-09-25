# Approval evidence pure component — corrective review v3

## Verdict

- **Spec: Compliant.** The actor-authority-generation correction preserves the
  existing exact positive-integer source domain and adds one canonical wire form
  only where RFC 8785 cannot represent the value as a JSON integer.
- **Quality: Approved.** The change is local, readable, authenticated before
  parsing, and covered at both encoding boundaries and malformed authenticated
  input boundaries. No Critical, Important or Minor finding was identified.
- This verdict covers only the v3 two-file delta from the previously reviewed v2
  pure component. It does not establish Task2C staging/persistence/retry or any
  endpoint/composition acceptance.

## Findings

### Critical

None.

### Important

None.

### Minor

None.

## Correction evidence

- `apps/core/src/tuntun_core/services/actions/approval_evidence.py:187-193`
  now validates an actor-backed request generation as an exact `int >= 1`, matching
  the retained source/domain contract. `bool`, integer subclasses, floats, zero
  and negatives remain invalid. Actor absence still requires generation absence,
  and the memory-request branch at `:163-186` still requires generation `None`.
- `_encode` at `approval_evidence.py:371-392` special-cases exactly one field on
  exactly `ApprovalRequestEvidence`. Values below `2**53` continue down the
  unchanged integer path, preserving their prior numeric bytes. Values at or above
  `2**53` become positive ASCII decimal strings without float conversion or loss.
  Other counts, request-key versions, decision/closure records and nested values
  retain the pre-correction encoder and bounds.
- `_decode` at `approval_evidence.py:407-436` recognizes a string only for that
  same exact record/field pair. The ASCII regular expression excludes a sign,
  whitespace, leading zero, non-ASCII digits, decimal and exponent syntax, and
  the lower-bound check rejects string encodings for safe integers. Safe numeric
  input remains valid; an unsafe JSON numeric input can construct the same Python
  value but fails the byte-for-byte canonical reseal at `:487-488`. Thus each
  admitted value has one wire representation.
- The existing open order is unchanged: exact sealed-value validation and purpose-
  separated commitment recomputation/constant-time MAC comparison occur at
  `approval_evidence.py:461-470`; JSON parsing begins only at `:471`. Duplicate
  fields, floats/constants, closed field sets, the 8192-byte bound and exact
  canonical resealing remain in force.
- The test delta exercises `2**53-1`, `2**53` and `2**63-1` through actual
  seal/open and asserts the numeric-versus-decimal-string representation. Correctly
  authenticated alternate forms cover safe strings, unsafe numbers, signs,
  whitespace, leading zero, exponent/decimal syntax, non-ASCII digits and empty
  text. Constructor and frozen-bypass cases retain exact-type validation, including
  a positive high-generation bypass that is revalidated and round-trips.

## Evidence qualification

The author records behavioral RED as **3 failed, 127 passed**, followed by
**130 passed** with no warnings, plus clean Ruff/format and strict mypy. The
reported frozen hashes match the supplied v3 packet and my read-only hash check:

```text
b8742312056d59cc1081ed5d2c7e8ee8be7405c40d263d0cc3a5e1c5d991d464  apps/core/src/tuntun_core/services/actions/approval_evidence.py
950cd67842c475441f85d17fc004fffcd9efc04d563b62885b0ccc5ca48f9eec  tests/unit/actions/test_approval_evidence.py
```

Those command results are author evidence, not independent rerun claims. Per the
review brief, I did not duplicate the suite because the complete bounded delta
and frozen files left no concrete unanswered doubt. Root's fresh 130-case gate is
separate acceptance evidence.

## Scope / cannot verify here

- Task2C still owns the real retained high-generation stage, persistence and retry
  witness. This pure correction proves lossless authenticated representation, not
  that a producer supplies or storage retains the field.
- No SQL, producer chronology, cross-event resolution, endpoint, DTO, token codec,
  mutation authority or private-body behavior was added or accepted by this review.
- Previously closed v1 findings and the rest of the accepted v2 implementation
  were not reopened; inspection confirms this delta does not alter their code paths.

## Assessment

- **Spec compliance:** Approved.
- **Task quality:** Approved.
- **All v3 findings:** None.
