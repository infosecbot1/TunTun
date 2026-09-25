# Task 1 report: stable activation identity with advancing time

## Status

DONE

## Root cause and repair

`_read_current_openai_speech_activation` truthfully stamps each read with the current
clock. `_same_activation` compared the complete frozen dataclass, so an unchanged,
still-valid activation observed one second later failed only because `observed_at`
was different.

The production repair changes only `_same_activation`: it compares the authority ID
in constant time, then generation, policy, complete STT evidence, and complete TTS
evidence explicitly, and accepts only `actual.observed_at >= expected.observed_at`.

## TDD evidence

### RED

Production code was unchanged when this command ran:

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_installed_live_cloud_production.py::test_current_activation_recheck_accepts_same_authority_with_advancing_clock
```

Exact result:

```text
F                                                                        [100%]
=================================== FAILURES ===================================
_ test_current_activation_recheck_accepts_same_authority_with_advancing_clock __

    @pytest.mark.asyncio
    async def test_current_activation_recheck_accepts_same_authority_with_advancing_clock() -> None:
        policy = _policy()
        stt, tts = _speech_pair(policy)
        store = _PairStore(
            (
                encode_cloud_stt_activation_evidence(stt),
                encode_cloud_tts_activation_evidence(tts),
            )
        )
        access = _pair_access(_Guard(policy, policy, policy, policy), store)
        expected = await _read_current_openai_speech_activation(access)

        class LaterClock:
            def now(self) -> datetime:
                return NOW + timedelta(seconds=1)

        access = replace(access, clock=cast(Any, LaterClock()))
>       actual = await _read_current_openai_speech_activation(access, expected=expected)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_installed_live_cloud_production.py:322:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

access = _InstalledAccess()

    async def _read_current_openai_speech_activation(
        access: _InstalledAccess,
        *,
        expected: _CurrentOpenAISpeechActivation | None = None,
    ) -> _CurrentOpenAISpeechActivation:
        try:
            if type(access) is not _InstalledAccess:
                raise TypeError(_EVIDENCE_UNAVAILABLE)
            policy_before = await access.policy_guard.require_current()
            pair = await access.evidence_store.read_current_openai_speech_pair()
            if type(pair) is not tuple or len(pair) != 2:
                raise PermissionError(_EVIDENCE_UNAVAILABLE)
            stt = parse_cloud_stt_activation_evidence(pair[0])
            tts = parse_cloud_tts_activation_evidence(pair[1])
            current = _current_openai_speech_activation(
                policy_before,
                stt,
                tts,
                observed_at=access.clock.now(),
            )
            policy_after = await access.policy_guard.require_current()
            if policy_after != policy_before:
                raise PermissionError(_EVIDENCE_UNAVAILABLE)
            if expected is not None and not _same_activation(expected, current):
                raise PermissionError(_EVIDENCE_UNAVAILABLE)
            return current
        except asyncio.CancelledError:
            raise
        except Exception:
>           raise PermissionError(_EVIDENCE_UNAVAILABLE) from None
E           PermissionError: installed_live_cloud_evidence_unavailable

apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:325: PermissionError
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/unit/poc/test_installed_live_cloud_production.py::test_current_activation_recheck_accepts_same_authority_with_advancing_clock
1 failed, 1 warning in 0.38s
```

Exit code: `1`. The failure was the required `PermissionError` at the second reader
call, not a fixture or collection error.

### GREEN

After the comparator-only production change:

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_installed_live_cloud_production.py::test_current_activation_recheck_accepts_same_authority_with_advancing_clock
```

Exact result:

```text
.                                                                        [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1 passed, 1 warning in 0.23s
```

Exit code: `0`.

## Guard and scoped verification

Focused new coverage:

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_installed_live_cloud_production.py -k 'activation_recheck or same_activation_rejects_each_changed_authority_field'
.......                                                                  [100%]
7 passed, 20 deselected, 1 warning in 0.34s
```

Changed test module:

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_installed_live_cloud_production.py
...........................                                              [100%]
27 passed, 1 warning in 0.51s
```

Changed module plus adjacent admission/composer/context/resource modules:

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_installed_live_cloud_production.py tests/unit/poc/test_installed_live_cloud_admission.py tests/unit/poc/test_installed_live_cloud_composer_state.py tests/unit/poc/test_installed_live_cloud_context.py tests/unit/poc/test_live_cloud_resource_bundle.py
........................................................................ [ 69%]
................................                                         [100%]
104 passed, 1 warning in 1.57s
```

Static checks:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/unit/poc/test_installed_live_cloud_production.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/unit/poc/test_installed_live_cloud_production.py
2 files already formatted

git diff --check -- apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/unit/poc/test_installed_live_cloud_production.py
```

All three commands exited `0`; `git diff --check` produced no output.

Final fresh verification after self-review and report creation repeated the five-module
pytest command and both Ruff commands. Results were `104 passed, 1 warning in 0.91s`,
`All checks passed!`, and `2 files already formatted`; every command exited `0`.

## Changed files

- `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py`
- `tests/unit/poc/test_installed_live_cloud_production.py`
- `.superpowers/sdd/ptt-activation-recheck-task-1-report.md`

## Self-review

- The production diff is limited to the prescribed comparator.
- The advancing-clock regression reads the same atomic pair twice, preserves the
  authority ID and both complete evidence objects, returns the truthful later time,
  and confirms two store reads.
- Equal time is accepted; a one-second rollback after issuance but before the
  admission observation is rejected; the exact five-minute receipt boundary is
  rejected.
- Valid replacement evidence pairs and valid replacement policies are rejected
  through the real reader.
- Direct comparator coverage changes authority ID, generation, policy, STT evidence,
  and TTS evidence individually.
- No public interface, schema, dependency, installed state, or provider policy was
  changed. No network, real database, Keychain, secret, provider, hardware, listener,
  install, commit, index, or other git mutation was used.

## Limitations and handoff

- Pytest consistently emits one inherited LangGraph pending-deprecation warning; it
  was neither introduced nor suppressed.
- Verification uses synthetic unit evidence only. It does not claim physical
  first-play readiness or complete direct-container rehearsal coverage.
- The root task owns the unstaged review package, independent review, checkpoint,
  ledger, and any post-review rerun. Those were intentionally not performed here.
