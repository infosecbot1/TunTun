# Installed speech activation recheck implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Accept an unchanged current activation rechecked later without weakening evidence identity or freshness.
**Architecture:** Correct only the internal comparison; retain real per-read validation and truthful observation times.
**Tech Stack:** Python 3.12, pytest/pytest-asyncio, existing .venv.

## Global Constraints

- Same exact authority at a later in-validity observation passes the existing reader.
- Returned observation is the actual new time, not the admitted time.
- Expiry and changed policy, either complete evidence object, authority ID or generation remain rejection cases. Equal timestamps remain valid.
- Backwards observation relative to admission fails closed.
- Cancellation and sanitized public errors are unchanged.
- No public API, schema, provider policy or commissioning guard changes.
- No installs, network, listeners, hardware, Keychain, real DB, secrets, provider calls or git mutations. Use existing .venv and synthetic evidence only.
- Preserve all pre-existing dirty work; no commits.

## Task 1: Stable activation identity with advancing time

**Files:**
- Modify: `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py`
- Test: `tests/unit/poc/test_installed_live_cloud_production.py`
- Report: `.superpowers/sdd/ptt-activation-recheck-task-1-report.md`

**Interfaces:** Existing `_read_current_openai_speech_activation(access, *, expected=None)` and
`_same_activation(expected, actual)`; no new public interface.

- [x] Add a mutable test clock (or replace the access clock between reads) using existing
  `_policy`, `_speech_pair`, `_PairStore`, `_Guard`, `_pair_access` fixtures.
  The core regression should be:

```python
policy = _policy()
stt, tts = _speech_pair(policy)
store = _PairStore((encode_cloud_stt_activation_evidence(stt),
                    encode_cloud_tts_activation_evidence(tts)))
access = _pair_access(_Guard(policy, policy, policy, policy), store)
expected = await _read_current_openai_speech_activation(access)
class LaterClock:
    def now(self) -> datetime:
        return NOW + timedelta(seconds=1)
access = replace(access, clock=cast(Any, LaterClock()))
actual = await _read_current_openai_speech_activation(access, expected=expected)
assert actual.observed_at == NOW + timedelta(seconds=1)
assert actual.authority_id == expected.authority_id
assert actual.stt == expected.stt
assert actual.tts == expected.tts
assert store.reads == 2
```

- [x] Run the new regression alone using `.venv/bin/python -m pytest -q <file>::<test>`.
  Record the expected PermissionError before production edits.
- [x] Change only the comparator:

```python
return (
    type(expected) is type(actual) is _CurrentOpenAISpeechActivation
    and hmac.compare_digest(expected.authority_id, actual.authority_id)
    and expected.generation == actual.generation
    and expected.policy == actual.policy
    and expected.stt == actual.stt
    and expected.tts == actual.tts
    and actual.observed_at >= expected.observed_at
)
```

- [x] Add focused cases using the same reader fixture for equal-time and backwards
  time (one second before admission but still after issued_at, achieved by admitting
  at NOW+2 seconds), receipt expiry NOW+5 minutes, and valid replacement pair or
  policy. For complete comparison coverage use dataclasses.replace on a valid
  activation with each authority field changed individually:

```python
for changed in (
    replace(current, authority_id="openai-speech:" + "0" * 64),
    replace(current, generation=current.generation + 1),
    replace(current, policy=replace(current.policy, review_version=8)),
    replace(current, stt=replace(current.stt, request_capture_sha256_b64=_sha(7))),
    replace(current, tts=replace(current.tts, pcm_capture_sha256_b64=_sha(8))),
):
    assert not installed_production._same_activation(current, changed)
```

  Prefer parametrized tests with explicit IDs; do not stub the comparator, current
  activation construction, or reader.
- [x] Run the entire changed test module and adjacent admission/composer/context/resource
  modules; record exact terminal outcome. Run Ruff check and format check over both
  changed files. Do not install or suppress inherited warnings.
- [x] Self-review diff, save RED/GREEN commands/results and any limitations to the report.
- [x] Root builds an unstaged review package and dispatches independent task review;
  resolve Critical/Important findings, then independently rerun scoped matrix.
- [x] Update checkpoint/ledger and preserve HEAD/index. No commit step is authorized.

## Self-review

The design invariants map to the regression, guard cases and explicit-field comparator.
No dependency, schema, installed state, or public contract changes are required.
The existing linked worktree is used. The independent direct-container coverage
investigation remains separate; this plan does not claim it is complete.
