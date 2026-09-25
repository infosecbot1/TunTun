# Privacy view validation task 1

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


### Task 1: Backend timeline contract

**Files:**
- Modify: apps/core/src/tuntun_core/api/operational_dtos.py
- Create: tests/contract/test_privacy_effect_evidence.py

**Interfaces:** Preserve PrivacyEffectStatusView and PrivacyView. Add only validation behavior; no new public API.

- [ ] Write parameterized failing tests using the real PrivacyEffectStatusView.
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

- [ ] Run RED: .venv/bin/pytest tests/contract/test_privacy_effect_evidence.py -q.
  Confirm behavioral assertion failures (not collection/import errors).
- [ ] Add `from datetime import datetime, timezone` and a private comparison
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

- [ ] Run GREEN and regressions:
  .venv/bin/pytest tests/contract/test_privacy_effect_evidence.py tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_api_contract.py -q.
  Run scoped Ruff/format and mypy for production operational_dtos.py.
- [ ] Self-review and report to .superpowers/sdd/privacy-view-validation-task-1-report.md;
  include exact RED/GREEN commands, results, final file hashes and concerns. No commit.
- [ ] Independent spec/quality review; resolve findings and preserve review evidence.
