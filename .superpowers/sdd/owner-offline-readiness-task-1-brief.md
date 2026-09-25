### Task 1: Shared noncapturing initializer and exact recognizer inspection

**Files:** modify `apps/core/src/tuntun_core/offline/local_asr.py`,
`tests/unit/offline/test_local_asr.py`, `tests/unit/offline/test_local_asr_defensive.py`;
create `tests/unit/offline/test_local_asr_readiness.py`.

**Interfaces:**
```python
def LocalAsrRecognizer.inspect_readiness(self) -> bool: ...
def VoskZipLocalAsrDecoder.verify_initialization(self, model: ActivatedModelPort) -> None: ...
@contextlib.contextmanager
def VoskZipLocalAsrDecoder._initialized_recognizer(
    self, model: ActivatedModelPort
) -> Iterator[_VoskRecognizer]: ...
```

- [ ] RED: add the unsupported-decoder test below. Use the real Vosk decoder with only the native loader mocked and tiny private ZIPs for positive/failure tests. Prove acquire-both-before-init, both configured-rate constructors, zero SetWords/audio/FinalResult/recognize calls, partial acquisition cleanup, first/second Model/Kaldi failure, all reverse closes attempted, temp cleanup failure and primary+cleanup failure. Add runtime distribution mismatch/missing tests without importing installed Vosk. Async direct inspection must reject before activation.

```python
def test_custom_decoder_has_no_initialization_evidence():
    class Registry:
        def require_activated(self, model_id, purpose):
            raise AssertionError("unsupported decoder must not activate")
    def decode(model, audio):
        raise AssertionError("readiness must not decode")
    recognizer = LocalAsrRecognizer(Registry(), decode)
    assert recognizer.inspect_readiness() is False
```

- [ ] Run `.venv/bin/pytest tests/unit/offline/test_local_asr_readiness.py -q --tb=short`; record missing-method/behavior RED, then implement. Shared initializer performs existing archive selection/import/extraction/native construction; both methods enter it. Keep optional SetWords/audio exclusively in `__call__`, releasing the caller's local recognizer reference in finally before context exit. Inspection rejects a running event loop, returns False for unsupported exact decoder before side effects, acquires both leases, initializes both, attempts every reverse close, preserves primary failure and returns True only after cleanup. Exact version check belongs in shared `_load_vosk_runtime`, not a separate probe loader.
- [ ] GREEN/regression: `.venv/bin/pytest tests/unit/offline/test_local_asr.py tests/unit/offline/test_local_asr_defensive.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short`; Ruff check/format and strict mypy on local_asr. Adapt runtime-import fakes for version metadata without weakening recognition assertions. Record commands/output/limits in `.superpowers/sdd/owner-offline-readiness-task-1-report.md`; freeze for independent spec/quality review.

