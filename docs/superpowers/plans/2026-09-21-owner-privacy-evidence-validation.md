# Owner Privacy Evidence Validation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Reject contradictory Privacy evidence on both server and browser without changing the public wire shape.
**Architecture:** Strengthen the existing backend model validator and the existing browser decoder with the same selected evidence rules. Keep production observation and reader work separate and explicitly unfinished.
**Tech Stack:** Existing Python/Pydantic/pytest/Ruff/mypy and TypeScript/Vitest/ESLint/Vite; no new dependency.

## Global Constraints

- Public fields, enum values, routes and generation range 0..9007199254740991 stay unchanged.
- Present transition times are chronological as absolute UTC instants, including timezone folds; equal instants are valid.
- Positive states require exact presence patterns; unverified retains any chronological subset.
- A present deadline is at or after revocation; it does not cap a real late acknowledgement.
- Browser state/ACK invariants match existing Python PrivacyView exactly.
- Browser aware timestamp ordering preserves fractions and timezone offsets.
- DisplayText is 1..256 Unicode code points, canonical spacing, no category C.
- No new updated_at meaning, physical-verification inference, or absent-capability policy.
- Preserve dirty user work; edits only via apply_patch. No Git writes or worktree creation.
- No network, installs, listeners, browser, hardware, production DB, keys or credentials.
- Existing offline runtimes and synthetic fixtures only. Record RED before production changes.
- Tasks 1 and 2 may run in parallel under user-requested parallelism: their files are disjoint.

---

### Task 1: Backend timeline contract

**Files:**
- Modify: apps/core/src/tuntun_core/api/operational_dtos.py
- Create: tests/contract/test_privacy_effect_evidence.py

**Interfaces:** Preserve PrivacyEffectStatusView and PrivacyView. Add only validation behavior; no new public API.

- [x] Write parameterized failing tests using the real PrivacyEffectStatusView.
  A canonical payload uses effect_id=p1.conversation_capture, privacy_generation=1,
  controller=core, reason_code=privacy_shield, safe_message_id=privacy.effect.conversation_capture,
  and datetime(2026,9,21,tzinfo=UTC). Cover every state/presence combination and
  chronology/deadline cases stated in the design, including aware offset equality.
  Core failing witness:

```python
def test_acknowledgement_cannot_precede_request():
    with pytest.raises(ValidationError):
        PrivacyEffectStatusView(
            effect_id="p1.conversation_capture", privacy_generation=1,
            state="acknowledged", authority_revoked_at=NOW,
            stop_requested_at=NOW + timedelta(microseconds=1),
            acknowledged_at=NOW, controller="core", reason_code="privacy_shield",
            safe_message_id="privacy.effect.conversation_capture",
        )
```

- [x] Run RED: .venv/bin/pytest tests/contract/test_privacy_effect_evidence.py -q.
  Confirm behavioral assertion failures (not collection/import errors).
- [x] Add `from datetime import datetime, timezone` and a private comparison
  helper. Fixed-offset copies avoid same-zone DST wall-time comparison and
  datetime underflow/overflow at the year boundaries; preserve original fields.
  Add DST-fold and minimum/maximum aware date tests for both transitions/deadlines.

```python
def _fixed_offset_datetime(value: datetime) -> datetime:
    offset = value.utcoffset()
    if offset is None:
        raise ValueError("privacy effect timestamps must be aware")
    return value.replace(tzinfo=timezone(offset))
```

  Replace truthful_effect_progress's incomplete presence check with:

```python
        ordered = tuple(
            _fixed_offset_datetime(value)
            for value in (
                self.authority_revoked_at,
                self.stop_requested_at,
                self.acknowledged_at,
                self.physically_verified_at,
            )
            if value is not None
        )
        if ordered != tuple(sorted(ordered)):
            raise ValueError("privacy effect timestamps must be chronological")
        required = {
            "authority_revoked": (False, False, False),
            "stop_requested": (True, False, False),
            "acknowledged": (True, True, False),
            "physically_verified": (True, True, True),
        }.get(self.state)
        present = (
            self.stop_requested_at is not None,
            self.acknowledged_at is not None,
            self.physically_verified_at is not None,
        )
        if required is not None and present != required:
            raise ValueError("privacy effect state and evidence must agree")
        if (
            self.deadline_at is not None
            and _fixed_offset_datetime(self.deadline_at)
            < _fixed_offset_datetime(self.authority_revoked_at)
        ):
            raise ValueError("privacy effect deadline cannot precede revocation")
        return self
```

- [x] Run GREEN and regressions:
  .venv/bin/pytest tests/contract/test_privacy_effect_evidence.py tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_api_contract.py -q.
  Run scoped Ruff/format and mypy for production operational_dtos.py.
- [x] Self-review and report to .superpowers/sdd/privacy-view-validation-task-1-report.md;
  include exact RED/GREEN commands, results, final file hashes and concerns. No commit.
- [x] Independent spec/quality review; resolve findings and preserve review evidence.

### Task 2: Browser decoder parity and exact time handling

**Files:**
- Modify: apps/admin/src/api/owner-console-client.ts
- Create: apps/admin/src/api/privacy-evidence-validation.test.ts

**Interfaces:** Preserve createAdminApiClient and isCanonicalPrivacyEffectRegistry
exports and generated public types. Reuse isAwareRfc3339Timestamp and
compareAwareRfc3339Timestamps; do not alter unrelated timestamp helpers.

- [x] Write failing tests against the real client read("privacy"), real
  activatePrivacyShield(), and exported isCanonicalPrivacyEffectRegistry.
  Reuse session/proof/response setup patterns from owner-console-client.test.ts
  with no listener. Test all design acceptance/rejection cases. Core witness:

```typescript
const value = canonicalActivePrivacy();
value.edge_acknowledged = false;
await expect(clientReturning(value).read("privacy")).rejects.toThrow(
  "privacy response is invalid",
);
```

  Define canonicalActivePrivacy() and clientReturning() locally in the new test;
  do not import another test module. Exercise activation rejection too.
- [x] Run RED from apps/admin:
  node ../../node_modules/vitest/vitest.mjs run src/api/privacy-evidence-validation.test.ts --reporter=dot.
- [x] Implement locally scoped helpers and decoder checks. Required algorithm:

```typescript
const present = [
  value.stop_requested_at !== null,
  value.acknowledged_at !== null,
  value.physically_verified_at !== null,
];
const patterns: Record<string, readonly boolean[]> = {
  authority_revoked: [false, false, false],
  stop_requested: [true, false, false],
  acknowledged: [true, true, false],
  physically_verified: [true, true, true],
};
const required = patterns[String(value.state)];
if (required && present.some((item, index) => item !== required[index])) return false;
// After all non-null times have passed isAwareRfc3339Timestamp:
const ordered = [
  value.authority_revoked_at, value.stop_requested_at,
  value.acknowledged_at, value.physically_verified_at,
].filter((item): item is string => typeof item === "string");
if (ordered.some((item, index) => index > 0 &&
  compareAwareRfc3339Timestamps(ordered[index - 1], item) > 0)) return false;
if (typeof value.deadline_at === "string" &&
  compareAwareRfc3339Timestamps(value.deadline_at, ordered[0]) < 0) return false;
```

  Use enumHas on actual string values, not String coercion. Privacy-only text
  helper checks Array.from(value).length, value.trim() equality, Unicode
  category C and non-ASCII-space Unicode whitespace.
  Add canonical nine-ACK tuple in existing registry section; require exact
  canonical subset with no unknowns or duplicates. Implement four shield-state
  branches exactly as the design/current Python model specifies. Validate
  updated_at as aware RFC3339 but do not relate it to effect times.
- [x] Run GREEN plus owner-console-client.test.ts; run all admin Vitest once,
  whole admin tsc, and scoped ESLint with existing local executable JS paths.
  Report any pre-existing issue without suppressing it or broad rewrites.
- [x] Self-review and report to .superpowers/sdd/privacy-view-validation-task-2-report.md;
  include exact RED/GREEN commands, results, final file hashes and concerns. No commit.
- [x] Independent spec/quality review; resolve findings and preserve review evidence.

### Task 3: Root integration and acceptance

**Files:** Only focused review/evidence/checkpoint documents, plus fixes assigned
back to the original task owner if a concrete problem appears.

- [x] Read both reports and frozen diffs against the captured before-copies.
- [x] Run connected backend contract/route regression gates and full admin tests.
- [x] Run Ruff/format/mypy, tsc/ESLint, existing artifact-consistency checks, and
  Vite build to a fresh private temporary output directory without installing.
- [x] Obtain independent final review of the whole bounded increment.
- [x] Verify unchanged HEAD/index, accepted global-privacy hashes, exact before
  preservation and authorized file list; record terminal tool handles and hashes.
- [x] Close only this validation increment in the progress ledger. Owner Privacy
  runtime producer/reader/composition/UI and full Phase 1 remain active.

## Plan self-review

All validation requirements have both task coverage and positive/negative tests.
The tasks touch disjoint production files and new dedicated test modules.
No public schema generation change is expected. Task 3 checks that assumption.
Standing no-Git/no-install authority overrides skill commit/setup menu defaults.
