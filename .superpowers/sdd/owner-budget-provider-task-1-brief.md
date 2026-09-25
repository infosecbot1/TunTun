### Task 1: Pure review and catalog assessment

**Files:**
- Modify: `apps/core/src/tuntun_core/services/providers/review.py` (new assessment only; existing enforcement behavior unchanged).
- Create: `apps/core/src/tuntun_core/services/budget/catalog_assessment.py`.
- Create: `tests/unit/providers/test_owner_review_assessment.py`.
- Create: `tests/unit/budget/test_catalog_assessment.py`.

**Interfaces:**
```python
@dataclass(frozen=True, slots=True)
class ProviderReviewAssessment:
    state: Literal['current','missing','stale','not_yet_valid','invalid',
                   'unavailable','drifted','not_covered']
    review: ProviderReviewV1 | None
    reviewed_at: datetime | None
    next_change_at: datetime | None

def assess_openai_review(*, raw: object, updated_at: object, model: str,
                        purpose: str, observed_at: datetime,
                        runtime_identity: RuntimeProviderIdentity | None
                        ) -> ProviderReviewAssessment: ...

type CatalogEvidenceState = Literal['current','missing','stale','not_yet_valid',
                                   'ambiguous','invalid']
@dataclass(frozen=True, slots=True)
class PriceAssessment:
    state: CatalogEvidenceState
    records: tuple[PriceRecord, ...]
    next_change_at: datetime | None

@dataclass(frozen=True, slots=True)
class FxAssessment:
    state: Literal['current','missing','stale','not_yet_valid','invalid']
    record: FxRecord | None
    next_change_at: datetime | None

def assess_route_prices(catalog: PriceCatalog, *, provider: str, model: str,
                        category: str, observed_at: datetime) -> PriceAssessment: ...
def assess_fx(catalog: PriceCatalog, *, observed_at: datetime) -> FxAssessment: ...
```

- [ ] Write failing truth-table tests using existing provider fixtures or pure canonical review creation, no real systems. Example:
  ```python
  def test_absent_review_is_not_current():
      result = assess_openai_review(raw=None, updated_at=None,
          model='gpt-transcribe', purpose='cloud_stt', observed_at=NOW,
          runtime_identity=IDENTITY)
      assert (result.state, result.review, result.reviewed_at) == ('missing', None, None)
  ```
  Assert current matches existing enforcement, one-us-before/exact expiry, future,
  malformed/noncanonical JSON/timestamp, invalid hard-limit commitment, missing
  route coverage, unavailable/malformed identity versus actual mismatch, every
  metadata/null relationship and caller type errors. For prices cover all three
  real distinct source digests, missing FX separately, current schedule reuse,
  current overlap, future overlap boundary, future/latest-expired unique choice,
  ties, strict numeric types and tampered dataclass/schedule rejection.
- [ ] Run RED: `.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py -q --tb=short`. Use a runtime missing-interface assertion if needed to avoid mistaking import/typo errors for behavioral RED.
- [ ] Implement the signatures and design's precedence. Parse review with existing
  canonical `_parse_review`/storage parser, validate structure/commitment before
  temporal classification, and call existing current enforcement for the final
  current state. Do not catch cancellation/control-flow BaseException. Catalog
  assessment validates source shape then calls actual current selection. Keep
  invalid source metadata absent, and report only actual per-route schedules.
- [ ] Run GREEN and coverage:
  `.venv/bin/pytest tests/unit/providers/test_owner_review_assessment.py tests/unit/budget/test_catalog_assessment.py tests/security/test_provider_review_freshness.py tests/unit/budget/test_pricing.py -q --tb=short`.
  Run scoped Ruff check/format and strict mypy on the two production files.
- [ ] Self-review, write RED/GREEN/output/file report; root freezes incremental
  diff/hashes and obtains independent spec/quality review. No commit.

