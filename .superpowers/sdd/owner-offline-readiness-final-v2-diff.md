# owner-offline-readiness incremental review final-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/offline/local_asr.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/offline/local_asr.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/offline/local_asr.py
index 6b4e553..86aa849 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/offline/local_asr.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/offline/local_asr.py
@@ -1,19 +1,21 @@
 from __future__ import annotations
 
+import asyncio
 import contextlib
 import importlib
+import importlib.metadata
 import json
 import os
 import tempfile
 import zipfile
-from collections.abc import AsyncIterator, Callable
+from collections.abc import AsyncIterator, Callable, Iterator
 from dataclasses import dataclass, field
 from math import isfinite
 from pathlib import Path, PurePosixPath
 from typing import Protocol, cast
 from uuid import UUID
 
 from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch
 from tuntun_core.offline.grammar import parse_offline
 
 OFFLINE_ASR_MODEL_IDS = ("vosk-small-en-us-0.15", "vosk-small-hi-0.22")
@@ -97,20 +99,54 @@ class LocalAsrRecognizer:
             or type(max_audio_bytes) is not int
             or not 2 <= max_audio_bytes <= MAX_OFFLINE_ASR_AUDIO_BYTES
             or max_audio_bytes % 2 != 0
         ):
             raise ValueError("offline_asr_bounds_invalid")
         self._registry = registry
         self._decode = decode
         self._minimum_confidence_micros = minimum_confidence_micros
         self._max_audio_bytes = max_audio_bytes
 
+    def inspect_readiness(self) -> bool:
+        try:
+            asyncio.get_running_loop()
+        except RuntimeError:
+            pass
+        else:
+            raise RuntimeError("offline_asr_inspection_requires_worker")
+        if type(self._decode) is not VoskZipLocalAsrDecoder:
+            return False
+        activated: list[ActivatedModelPort] = []
+        primary_error: BaseException | None = None
+        try:
+            for model_id in OFFLINE_ASR_MODEL_IDS:
+                activated.append(self._registry.require_activated(model_id, OFFLINE_ASR_PURPOSE))
+            for model in activated:
+                self._decode.verify_initialization(model)
+        except BaseException as error:
+            primary_error = error
+            raise
+        finally:
+            cleanup_error: BaseException | None = None
+            for model in reversed(activated):
+                try:
+                    model.close()
+                except BaseException as error:
+                    if cleanup_error is None:
+                        cleanup_error = error
+            if cleanup_error is not None:
+                if primary_error is not None:
+                    primary_error.add_note("offline_asr_cleanup_failed")
+                else:
+                    raise RuntimeError("offline_asr_cleanup_failed") from cleanup_error
+        return True
+
     async def recognize(
         self,
         turn_id: UUID,
         audio: AsyncIterator[bytes],
         consent_challenge: ConsentChallenge | None = None,
     ) -> OfflineMatch:
         if type(turn_id) is not UUID:
             raise TypeError("turn_id must be an exact UUID")
         if consent_challenge is not None and type(consent_challenge) is not ConsentChallenge:
             raise TypeError("consent_challenge must be an exact ConsentChallenge")
@@ -179,58 +215,93 @@ class VoskZipLocalAsrDecoder:
             or not 1 <= max_extracted_bytes <= MAX_VOSK_EXTRACTED_BYTES
         ):
             raise ValueError("offline_asr_decoder_bounds_invalid")
         self._sample_rate_hz = sample_rate_hz
         self._max_archive_members = max_archive_members
         self._max_extracted_bytes = max_extracted_bytes
 
     def __call__(self, model: ActivatedModelPort, audio: memoryview) -> LocalAsrHypothesis:
         if type(audio) is not memoryview or audio.readonly is not True:
             raise TypeError("offline_asr_decoder_audio_invalid")
+        with self._initialized_recognizer(model) as recognizer:
+            set_words = None
+            try:
+                set_words = getattr(recognizer, "SetWords", None)
+                if callable(set_words):
+                    set_words(True)
+                recognizer.AcceptWaveform(audio.tobytes())
+                raw_result = recognizer.FinalResult()
+            finally:
+                # A bound SetWords method also owns a reference to the native recognizer.
+                del set_words
+                del recognizer
+        return _hypothesis_from_vosk_result(raw_result)
+
+    def verify_initialization(self, model: ActivatedModelPort) -> None:
+        with self._initialized_recognizer(model):
+            pass
+
+    @contextlib.contextmanager
+    def _initialized_recognizer(self, model: ActivatedModelPort) -> Iterator[_VoskRecognizer]:
         archive = _single_archive_file(model)
         vosk = _load_vosk_runtime()
-        with tempfile.TemporaryDirectory(
+        directory = tempfile.TemporaryDirectory(
             prefix="tuntun-vosk-",
             ignore_cleanup_errors=False,
-        ) as root:
+        )
+        vosk_model: object | None = None
+        recognizer: _VoskRecognizer | None = None
+        primary_error: BaseException | None = None
+        try:
             model_path = _extract_vosk_archive(
                 archive,
-                Path(root),
+                Path(directory.name),
                 max_members=self._max_archive_members,
                 max_extracted_bytes=self._max_extracted_bytes,
             )
             vosk_model = vosk.Model(str(model_path))
             recognizer = vosk.KaldiRecognizer(vosk_model, float(self._sample_rate_hz))
-            set_words = getattr(recognizer, "SetWords", None)
-            if callable(set_words):
-                set_words(True)
-            recognizer.AcceptWaveform(audio.tobytes())
-            raw_result = recognizer.FinalResult()
-        return _hypothesis_from_vosk_result(raw_result)
+            yield recognizer
+        except BaseException as error:
+            primary_error = error
+            raise
+        finally:
+            # Release adapter-owned native references before removing extracted files.
+            recognizer = None
+            vosk_model = None
+            try:
+                directory.cleanup()
+            except BaseException as error:
+                if primary_error is not None:
+                    primary_error.add_note("offline_asr_cleanup_failed")
+                else:
+                    raise RuntimeError("offline_asr_cleanup_failed") from error
 
 
 def _select_match(matches: tuple[OfflineMatch, ...]) -> OfflineMatch:
     accepted = tuple(match for match in matches if match.intent != "no_match")
     if not accepted:
         return _no_match()
     first = accepted[0]
     if any(item != first for item in accepted[1:]):
         return _no_match()
     return first
 
 
 def _no_match() -> OfflineMatch:
     return OfflineMatch(intent="no_match", confidence_micros=0)
 
 
 def _load_vosk_runtime() -> _VoskRuntime:
     try:
+        if importlib.metadata.version("vosk") != "0.3.44":
+            raise RuntimeError("offline_asr_runtime_unavailable")
         vosk = importlib.import_module("vosk")
     except Exception as error:
         raise RuntimeError("offline_asr_runtime_unavailable") from error
     if not callable(getattr(vosk, "Model", None)) or not callable(
         getattr(vosk, "KaldiRecognizer", None)
     ):
         raise RuntimeError("offline_asr_runtime_unavailable")
     set_log_level = getattr(vosk, "SetLogLevel", None)
     if callable(set_log_level):
         set_log_level(-1)

## tests/unit/offline/test_local_asr_defensive.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/offline/test_local_asr_defensive.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/offline/test_local_asr_defensive.py
index c6a55a9..8515779 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/offline/test_local_asr_defensive.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/offline/test_local_asr_defensive.py
@@ -1,13 +1,14 @@
 from __future__ import annotations
 
 import importlib
+import importlib.metadata
 import io
 import json
 import zipfile
 from collections.abc import AsyncIterator
 from dataclasses import dataclass
 from pathlib import Path
 from types import SimpleNamespace
 from typing import Any
 from uuid import UUID
 
@@ -266,54 +267,58 @@ def test_vosk_decoder_supports_runtime_without_optional_set_words(
             _Model((_Archive("model.zip", handle.fileno()),)),
             memoryview(b"\x00\x00"),
         )
 
     assert result == LocalAsrHypothesis("", confidence_micros=0)
 
 
 def test_load_vosk_runtime_fails_closed_when_import_or_api_is_invalid(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
+    monkeypatch.setattr(importlib.metadata, "version", lambda name: "0.3.44")
+
     def fail_import(name: str) -> object:
         raise ImportError(name)
 
     monkeypatch.setattr(importlib, "import_module", fail_import)
     with pytest.raises(RuntimeError, match="offline_asr_runtime_unavailable"):
         _load_vosk_runtime()
 
     for module in (
         SimpleNamespace(Model=object(), KaldiRecognizer=lambda: None),
         SimpleNamespace(Model=lambda: None, KaldiRecognizer=object()),
     ):
         monkeypatch.setattr(importlib, "import_module", lambda name, value=module: value)
         with pytest.raises(RuntimeError, match="offline_asr_runtime_unavailable"):
             _load_vosk_runtime()
 
 
 def test_load_vosk_runtime_applies_optional_quiet_logging(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
+    monkeypatch.setattr(importlib.metadata, "version", lambda name: "0.3.44")
     levels: list[int] = []
     module = SimpleNamespace(
         Model=lambda path: path,
         KaldiRecognizer=lambda model, rate: (model, rate),
         SetLogLevel=levels.append,
     )
     monkeypatch.setattr(importlib, "import_module", lambda name: module)
 
     assert _load_vosk_runtime() is module
     assert levels == [-1]
 
 
 def test_load_vosk_runtime_accepts_runtime_without_optional_logging(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
+    monkeypatch.setattr(importlib.metadata, "version", lambda name: "0.3.44")
     module = SimpleNamespace(
         Model=lambda path: path,
         KaldiRecognizer=lambda model, rate: (model, rate),
     )
     monkeypatch.setattr(importlib, "import_module", lambda name: module)
 
     assert _load_vosk_runtime() is module
 
 
 @pytest.mark.parametrize(

## tests/unit/offline/test_local_asr_readiness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/offline/test_local_asr_readiness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/offline/test_local_asr_readiness.py
index e69de29..6264b44 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/offline/test_local_asr_readiness.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/offline/test_local_asr_readiness.py
@@ -0,0 +1,300 @@
+from __future__ import annotations
+
+import asyncio
+import importlib.metadata
+import tempfile
+import weakref
+import zipfile
+from collections.abc import Iterator
+from pathlib import Path
+from types import SimpleNamespace
+from typing import BinaryIO
+
+import pytest
+from tuntun_core.offline import local_asr
+from tuntun_core.offline.local_asr import (
+    OFFLINE_ASR_MODEL_IDS,
+    OFFLINE_ASR_PURPOSE,
+    LocalAsrRecognizer,
+    VoskZipLocalAsrDecoder,
+)
+
+
+class _Lease:
+    def __init__(self, model_id: str, handle: BinaryIO, harness: _Harness) -> None:
+        self.model_id = model_id
+        self.handle = handle
+        self.files = (SimpleNamespace(path="model.zip", fd=handle.fileno()),)
+        self.harness = harness
+
+    def close(self) -> None:
+        self.harness.events.append(("close", self.model_id))
+        self.handle.close()
+        if self.model_id in self.harness.close_failures:
+            raise RuntimeError("private-close-detail")
+
+
+class _NativeModel:
+    pass
+
+
+class _NativeRecognizer:
+    def SetWords(self, enabled: bool) -> None:
+        raise AssertionError("inspection must not set words")
+
+    def AcceptWaveform(self, audio: bytes) -> bool:
+        raise AssertionError("inspection must not accept audio")
+
+    def FinalResult(self) -> str:
+        raise AssertionError("inspection must not finalize audio")
+
+
+class _Harness:
+    def __init__(self, root: Path) -> None:
+        self.root = root
+        self.events: list[tuple[object, ...]] = []
+        self.leases: list[_Lease] = []
+        self.paths: list[Path] = []
+        self.native_refs: list[weakref.ReferenceType[object]] = []
+        self.close_failures: set[str] = set()
+        self.activation_failure: str | None = None
+        self.constructor_failure: tuple[str, int] | None = None
+        self.primary: BaseException = RuntimeError("synthetic initialization failure")
+        self.model_count = 0
+        self.recognizer_count = 0
+
+    def require_activated(self, model_id: str, purpose: str) -> _Lease:
+        self.events.append(("acquire", model_id, purpose))
+        if model_id == self.activation_failure:
+            raise self.primary
+        path = self.root / f"{model_id}.zip"
+        with zipfile.ZipFile(path, "w") as archive:
+            archive.writestr("model/conf/model.conf", "synthetic")
+        lease = _Lease(model_id, path.open("rb"), self)
+        self.leases.append(lease)
+        return lease
+
+    def Model(self, path: str) -> _NativeModel:
+        self.model_count += 1
+        self.events.append(("model", self.model_count))
+        self.paths.append(Path(path))
+        assert (Path(path) / "conf/model.conf").read_text() == "synthetic"
+        assert all(not lease.handle.closed for lease in self.leases)
+        if self.constructor_failure == ("model", self.model_count):
+            raise self.primary
+        model = _NativeModel()
+        self.native_refs.append(weakref.ref(model))
+        return model
+
+    def KaldiRecognizer(self, model: object, rate: float) -> _NativeRecognizer:
+        self.recognizer_count += 1
+        self.events.append(("recognizer", self.recognizer_count, rate))
+        assert isinstance(model, _NativeModel)
+        if self.constructor_failure == ("recognizer", self.recognizer_count):
+            raise self.primary
+        recognizer = _NativeRecognizer()
+        self.native_refs.append(weakref.ref(recognizer))
+        return recognizer
+
+    def inspect(self) -> bool:
+        return LocalAsrRecognizer(
+            self, VoskZipLocalAsrDecoder(sample_rate_hz=22_050)
+        ).inspect_readiness()
+
+    def assert_closed(self) -> None:
+        assert all(lease.handle.closed for lease in self.leases)
+        assert not any(path.exists() for path in self.paths)
+        assert [event for event in self.events if event[0] == "close"] == [
+            ("close", lease.model_id) for lease in reversed(self.leases)
+        ]
+
+
+@pytest.fixture
+def harness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[_Harness]:
+    value = _Harness(tmp_path)
+    monkeypatch.setattr(local_asr, "_load_vosk_runtime", lambda: value)
+    yield value
+    for lease in value.leases:
+        lease.handle.close()
+
+
+def test_custom_decoder_has_no_initialization_evidence() -> None:
+    class Registry:
+        def require_activated(self, model_id, purpose):
+            raise AssertionError("unsupported decoder must not activate")
+
+    def decode(model, audio):
+        raise AssertionError("readiness must not decode")
+
+    assert LocalAsrRecognizer(Registry(), decode).inspect_readiness() is False
+
+
+def test_decoder_subclass_cannot_claim_initialization_evidence(harness: _Harness) -> None:
+    class CustomDecoder(VoskZipLocalAsrDecoder):
+        def verify_initialization(self, model) -> None:
+            raise AssertionError("custom initializer must not run")
+
+    assert LocalAsrRecognizer(harness, CustomDecoder()).inspect_readiness() is False
+    assert harness.events == []
+
+
+@pytest.mark.asyncio
+async def test_direct_inspection_rejects_running_loop_before_activation(harness: _Harness) -> None:
+    with pytest.raises(RuntimeError, match="offline_asr_inspection_requires_worker"):
+        harness.inspect()
+    assert harness.events == []
+
+
+def test_inspection_acquires_both_then_initializes_without_audio(
+    harness: _Harness, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    def forbid_recognize(*args, **kwargs):
+        raise AssertionError("inspection must not recognize")
+
+    monkeypatch.setattr(LocalAsrRecognizer, "recognize", forbid_recognize)
+    assert harness.inspect() is True
+    assert harness.events == [
+        *(("acquire", model_id, OFFLINE_ASR_PURPOSE) for model_id in OFFLINE_ASR_MODEL_IDS),
+        ("model", 1),
+        ("recognizer", 1, 22_050.0),
+        ("model", 2),
+        ("recognizer", 2, 22_050.0),
+        *(("close", model_id) for model_id in reversed(OFFLINE_ASR_MODEL_IDS)),
+    ]
+    harness.assert_closed()
+    assert all(reference() is None for reference in harness.native_refs)
+
+
+@pytest.mark.parametrize("model_id", OFFLINE_ASR_MODEL_IDS)
+def test_acquisition_failure_closes_only_acquired_leases(harness: _Harness, model_id: str) -> None:
+    harness.activation_failure = model_id
+    with pytest.raises(RuntimeError) as caught:
+        harness.inspect()
+    assert caught.value is harness.primary
+    assert harness.model_count == 0
+    harness.assert_closed()
+
+
+@pytest.mark.parametrize("constructor", ("model", "recognizer"))
+@pytest.mark.parametrize("index", (1, 2))
+def test_native_constructor_failure_cleans_temporary_files_and_both_leases(
+    harness: _Harness, constructor: str, index: int
+) -> None:
+    harness.constructor_failure = (constructor, index)
+    with pytest.raises(RuntimeError) as caught:
+        harness.inspect()
+    assert caught.value is harness.primary
+    harness.assert_closed()
+
+
+def test_all_reverse_closes_are_attempted_and_readiness_fails(harness: _Harness) -> None:
+    harness.close_failures.update(OFFLINE_ASR_MODEL_IDS)
+    with pytest.raises(RuntimeError, match="offline_asr_cleanup_failed"):
+        harness.inspect()
+    harness.assert_closed()
+
+
+def test_primary_initialization_error_survives_lease_cleanup_failures(harness: _Harness) -> None:
+    harness.constructor_failure = ("model", 2)
+    harness.close_failures.update(OFFLINE_ASR_MODEL_IDS)
+    with pytest.raises(RuntimeError) as caught:
+        harness.inspect()
+    assert caught.value is harness.primary
+    assert "offline_asr_cleanup_failed" in caught.value.__notes__
+    harness.assert_closed()
+
+
+def test_cancellation_remains_primary_and_all_lease_closes_are_attempted(harness: _Harness) -> None:
+    harness.primary = asyncio.CancelledError()
+    harness.constructor_failure = ("recognizer", 2)
+    harness.close_failures.update(OFFLINE_ASR_MODEL_IDS)
+    with pytest.raises(asyncio.CancelledError) as caught:
+        harness.inspect()
+    assert caught.value is harness.primary
+    assert "offline_asr_cleanup_failed" in caught.value.__notes__
+    harness.assert_closed()
+
+
+@pytest.mark.parametrize("primary_failure", (False, True))
+def test_temporary_cleanup_failure_fails_closed_without_replacing_primary(
+    harness: _Harness, monkeypatch: pytest.MonkeyPatch, primary_failure: bool
+) -> None:
+    original_cleanup = tempfile.TemporaryDirectory.cleanup
+
+    def fail_cleanup(directory) -> None:
+        original_cleanup(directory)
+        raise OSError("private-temp-detail")
+
+    monkeypatch.setattr(tempfile.TemporaryDirectory, "cleanup", fail_cleanup)
+    if primary_failure:
+        harness.constructor_failure = ("model", 1)
+    with pytest.raises(RuntimeError) as caught:
+        harness.inspect()
+    if primary_failure:
+        assert caught.value is harness.primary
+        assert "offline_asr_cleanup_failed" in caught.value.__notes__
+    else:
+        assert str(caught.value) == "offline_asr_cleanup_failed"
+    harness.assert_closed()
+
+
+def test_initializer_releases_owned_native_references_before_temp_cleanup(
+    harness: _Harness, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    original_cleanup = tempfile.TemporaryDirectory.cleanup
+    cleanup_count = 0
+
+    def check_cleanup(directory) -> None:
+        nonlocal cleanup_count
+        cleanup_count += 1
+        assert all(reference() is None for reference in harness.native_refs)
+        original_cleanup(directory)
+
+    monkeypatch.setattr(tempfile.TemporaryDirectory, "cleanup", check_cleanup)
+    assert harness.inspect() is True
+    assert cleanup_count == 2
+
+
+@pytest.mark.parametrize("version", ("0.3.43", "0.3.45", "0.3.44+local", None))
+def test_shared_runtime_loader_rejects_wrong_or_missing_distribution_before_import(
+    monkeypatch: pytest.MonkeyPatch, version: str | None
+) -> None:
+    def distribution_version(name: str) -> str:
+        assert name == "vosk"
+        if version is None:
+            raise importlib.metadata.PackageNotFoundError(name)
+        return version
+
+    imports: list[str] = []
+
+    def record_import(name: str):
+        imports.append(name)
+        return SimpleNamespace(Model=lambda path: None, KaldiRecognizer=lambda model, rate: None)
+
+    monkeypatch.setattr(importlib.metadata, "version", distribution_version)
+    monkeypatch.setattr(importlib, "import_module", record_import)
+    with pytest.raises(RuntimeError, match="offline_asr_runtime_unavailable"):
+        local_asr._load_vosk_runtime()
+    assert imports == []
+
+
+def test_audio_decode_releases_owned_native_references_before_temp_cleanup(
+    harness: _Harness, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    events: list[object] = []
+    monkeypatch.setattr(_NativeRecognizer, "SetWords", lambda self, enabled: events.append(enabled))
+    monkeypatch.setattr(
+        _NativeRecognizer, "AcceptWaveform", lambda self, audio: events.append(audio)
+    )
+    monkeypatch.setattr(_NativeRecognizer, "FinalResult", lambda self: '{"text":""}')
+    original_cleanup = tempfile.TemporaryDirectory.cleanup
+
+    def check_cleanup(directory) -> None:
+        assert all(reference() is None for reference in harness.native_refs)
+        original_cleanup(directory)
+
+    monkeypatch.setattr(tempfile.TemporaryDirectory, "cleanup", check_cleanup)
+    lease = harness.require_activated(OFFLINE_ASR_MODEL_IDS[0], OFFLINE_ASR_PURPOSE)
+    result = VoskZipLocalAsrDecoder()(lease, memoryview(b"\x00\x01"))
+    assert result.confidence_micros == 0
+    assert events == [True, b"\x00\x01"]

## apps/core/src/tuntun_core/offline/readiness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/offline/readiness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/offline/readiness.py
index e69de29..8892310 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/offline/readiness.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/offline/readiness.py
@@ -0,0 +1,337 @@
+from __future__ import annotations
+
+import asyncio
+import math
+import threading
+from dataclasses import dataclass, field
+from datetime import UTC, datetime
+from typing import Literal
+
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.offline.local_asr import LocalAsrRecognizer
+
+_REFRESH_SECONDS = 240.0
+_VALIDITY_SECONDS = 300.0
+
+type OfflineAsrInitializationState = Literal[
+    "not_configured",
+    "unverified",
+    "checking",
+    "ready",
+    "unavailable",
+    "stale",
+    "stopped",
+]
+
+_STATES = frozenset(
+    {
+        "not_configured",
+        "unverified",
+        "checking",
+        "ready",
+        "unavailable",
+        "stale",
+        "stopped",
+    }
+)
+_EXPIRING_STATES = frozenset({"unverified", "ready", "unavailable"})
+
+
+@dataclass(frozen=True, slots=True, eq=False)
+class OfflineAsrStatusSnapshot:
+    state: OfflineAsrInitializationState
+    asr_observed_at: datetime
+    _source: object = field(default=None, repr=False)
+    _generation: int = field(default=-1, repr=False)
+    _observation: object = field(default=None, repr=False)
+
+    def __post_init__(self) -> None:
+        if type(self.state) is not str or self.state not in _STATES:
+            raise ValueError("offline_asr_status_state_invalid")
+        _require_utc(self.asr_observed_at)
+        if type(self._generation) is not int:
+            raise TypeError("offline_asr_status_provenance_invalid")
+
+
+class OfflineAsrStatusLifecycle:
+    def __init__(self, clock: ClockPort) -> None:
+        self._clock = clock
+        self._lock = threading.RLock()
+        self._source_identity = object()
+        self._generation = 0
+        self._recognizer: object | None = None
+        self._stopped = False
+        self._loop: asyncio.AbstractEventLoop | None = None
+        self._owner_thread_id: int | None = None
+        self._signal: asyncio.Event | None = None
+        self._task: asyncio.Task[None] | None = None
+        self._probe_future: asyncio.Future[bool] | None = None
+        self._last_wall: datetime | None = None
+        self._last_monotonic: float | None = None
+        wall, monotonic = self._read_clock_locked()
+        self._state: OfflineAsrInitializationState = "not_configured"
+        self._asr_observed_at = wall
+        self._observation_monotonic = monotonic
+        self._observation_identity = object()
+        self._snapshot = self._make_snapshot_locked()
+
+    def bind(self, recognizer: object | None) -> None:
+        with self._lock:
+            if self._stopped:
+                raise RuntimeError("offline_asr_status_stopped")
+            self._require_owner_loop_locked()
+            wall, monotonic = self._read_clock_locked()
+            self._generation += 1
+            self._recognizer = recognizer
+            state: OfflineAsrInitializationState
+            state = "not_configured" if recognizer is None else "unverified"
+            self._publish_locked(state, wall=wall, monotonic=monotonic)
+            signal = self._signal
+            if signal is not None:
+                signal.set()
+
+    async def start(self) -> None:
+        loop = asyncio.get_running_loop()
+        with self._lock:
+            if self._stopped:
+                raise RuntimeError("offline_asr_status_stopped")
+            if self._task is not None:
+                raise RuntimeError("offline_asr_status_already_started")
+            self._read_clock_locked()
+            self._loop = loop
+            self._owner_thread_id = threading.get_ident()
+            self._signal = asyncio.Event()
+            self._task = loop.create_task(self._run(), name="offline-asr-status")
+
+    async def stop(self) -> None:
+        with self._lock:
+            if not self._stopped:
+                self._require_owner_loop_locked()
+                self._stopped = True
+                self._generation += 1
+                self._recognizer = None
+                self._publish_locked(
+                    "stopped",
+                    wall=self._asr_observed_at,
+                    monotonic=self._observation_monotonic,
+                )
+                if self._signal is not None:
+                    self._signal.set()
+            task = self._task
+
+        if task is None:
+            return
+        try:
+            await _drain_owned_task(task)
+        finally:
+            with self._lock:
+                if task.done() and self._task is task:
+                    self._task = None
+                    self._signal = None
+                    self._probe_future = None
+
+    def snapshot(self) -> OfflineAsrStatusSnapshot:
+        with self._lock:
+            return self._current_snapshot_locked()
+
+    def revalidate(self, snapshot: OfflineAsrStatusSnapshot) -> None:
+        if type(snapshot) is not OfflineAsrStatusSnapshot:
+            raise PermissionError("offline_asr_status_observation_invalid")
+        with self._lock:
+            current = self._current_snapshot_locked()
+            if (
+                snapshot is not current
+                or snapshot.state != self._state
+                or snapshot.asr_observed_at != self._asr_observed_at
+                or snapshot._source is not self._source_identity
+                or snapshot._generation != self._generation
+                or snapshot._observation is not self._observation_identity
+            ):
+                raise PermissionError("offline_asr_status_observation_invalid")
+
+    async def _run(self) -> None:
+        signal = self._signal
+        if signal is None:
+            raise RuntimeError("offline_asr_status_not_started")
+        while True:
+            with self._lock:
+                if self._stopped:
+                    return
+                signal.clear()
+                generation = self._generation
+                recognizer = self._recognizer
+
+            if recognizer is None:
+                await signal.wait()
+                continue
+
+            if type(recognizer) is not LocalAsrRecognizer:
+                self._publish_worker_state(generation, "unverified")
+                await _wait_for_signal_or_refresh(signal)
+                continue
+
+            if not self._publish_worker_state(generation, "checking"):
+                await _wait_for_signal_or_refresh(signal)
+                continue
+
+            loop = asyncio.get_running_loop()
+            try:
+                future = loop.run_in_executor(None, recognizer.inspect_readiness)
+            except BaseException:
+                self._publish_worker_state(generation, "unavailable")
+                await _wait_for_signal_or_refresh(signal)
+                continue
+
+            with self._lock:
+                self._probe_future = future
+            result: bool | None = None
+            failure = False
+            cancellation: asyncio.CancelledError | None = None
+            while not future.done():
+                try:
+                    result = await asyncio.shield(future)
+                except asyncio.CancelledError as error:
+                    if cancellation is None:
+                        cancellation = error
+                except BaseException:
+                    failure = True
+            if future.done():
+                try:
+                    result = future.result()
+                except BaseException:
+                    failure = True
+            with self._lock:
+                if self._probe_future is future:
+                    self._probe_future = None
+
+            if cancellation is not None:
+                failure = True
+            if failure or type(result) is not bool:
+                self._publish_worker_state(generation, "unavailable")
+            elif result:
+                self._publish_worker_state(generation, "ready")
+            else:
+                self._publish_worker_state(generation, "unverified")
+
+            if cancellation is not None:
+                raise cancellation
+            with self._lock:
+                if self._stopped:
+                    return
+                if generation != self._generation:
+                    continue
+            await _wait_for_signal_or_refresh(signal)
+
+    def _publish_worker_state(
+        self,
+        generation: int,
+        state: OfflineAsrInitializationState,
+    ) -> bool:
+        with self._lock:
+            if self._stopped or generation != self._generation:
+                return False
+            try:
+                wall, monotonic = self._read_clock_locked()
+            except RuntimeError:
+                return False
+            self._publish_locked(state, wall=wall, monotonic=monotonic)
+            return True
+
+    def _require_owner_loop_locked(self) -> None:
+        if self._loop is None:
+            return
+        try:
+            loop = asyncio.get_running_loop()
+        except RuntimeError as error:
+            raise RuntimeError("offline_asr_status_loop_mismatch") from error
+        if loop is not self._loop or threading.get_ident() != self._owner_thread_id:
+            raise RuntimeError("offline_asr_status_loop_mismatch")
+
+    def _read_clock_locked(self) -> tuple[datetime, float]:
+        wall = self._clock.now()
+        monotonic = self._clock.monotonic()
+        _require_utc(wall)
+        if type(monotonic) is not float or not math.isfinite(monotonic) or monotonic < 0:
+            raise RuntimeError("offline_asr_status_clock_invalid")
+        if self._last_wall is not None and wall < self._last_wall:
+            raise RuntimeError("offline_asr_status_clock_invalid")
+        if self._last_monotonic is not None and monotonic < self._last_monotonic:
+            raise RuntimeError("offline_asr_status_clock_invalid")
+        self._last_wall = wall
+        self._last_monotonic = monotonic
+        return wall, monotonic
+
+    def _publish_locked(
+        self,
+        state: OfflineAsrInitializationState,
+        *,
+        wall: datetime,
+        monotonic: float,
+        preserve_observation: bool = False,
+    ) -> None:
+        self._state = state
+        if not preserve_observation:
+            self._asr_observed_at = wall
+            self._observation_monotonic = monotonic
+        self._observation_identity = object()
+        self._snapshot = self._make_snapshot_locked()
+
+    def _make_snapshot_locked(self) -> OfflineAsrStatusSnapshot:
+        return OfflineAsrStatusSnapshot(
+            state=self._state,
+            asr_observed_at=self._asr_observed_at,
+            _source=self._source_identity,
+            _generation=self._generation,
+            _observation=self._observation_identity,
+        )
+
+    def _current_snapshot_locked(self) -> OfflineAsrStatusSnapshot:
+        if self._state == "stopped":
+            return self._snapshot
+        _wall, monotonic = self._read_clock_locked()
+        if (
+            self._state in _EXPIRING_STATES
+            and monotonic - self._observation_monotonic >= _VALIDITY_SECONDS
+        ):
+            self._publish_locked(
+                "stale",
+                wall=self._asr_observed_at,
+                monotonic=self._observation_monotonic,
+                preserve_observation=True,
+            )
+        return self._snapshot
+
+
+def _require_utc(value: object) -> datetime:
+    if type(value) is not datetime or value.tzinfo is not UTC:
+        raise RuntimeError("offline_asr_status_clock_invalid")
+    return value
+
+
+async def _wait_for_signal_or_refresh(signal: asyncio.Event) -> None:
+    try:
+        async with asyncio.timeout(_REFRESH_SECONDS):
+            await signal.wait()
+    except TimeoutError:
+        return
+
+
+async def _drain_owned_task(task: asyncio.Task[None]) -> None:
+    cancellation: asyncio.CancelledError | None = None
+    while not task.done():
+        try:
+            await asyncio.shield(task)
+        except asyncio.CancelledError as error:
+            if cancellation is None:
+                cancellation = error
+            if task.done():
+                break
+        except BaseException:
+            break
+    try:
+        task.result()
+    except asyncio.CancelledError:
+        if cancellation is None:
+            raise
+    if cancellation is not None:
+        raise cancellation

## tests/unit/offline/test_readiness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/offline/test_readiness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/offline/test_readiness.py
index e69de29..5dc75aa 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/offline/test_readiness.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/offline/test_readiness.py
@@ -0,0 +1,608 @@
+from __future__ import annotations
+
+import asyncio
+import math
+import threading
+from collections import deque
+from dataclasses import FrozenInstanceError, fields, replace
+from datetime import UTC, datetime, timedelta
+from typing import cast
+
+import pytest
+from tuntun_core.offline import readiness as readiness_module
+from tuntun_core.offline.local_asr import LocalAsrHypothesis, LocalAsrRecognizer
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle, OfflineAsrStatusSnapshot
+
+NOW = datetime(2026, 9, 21, 8, 0, tzinfo=UTC)
+WAIT_SECONDS = 1.0
+
+
+class _Clock:
+    def __init__(self) -> None:
+        self.wall: object = NOW
+        self.tick: object = 0.0
+        self._lock = threading.Lock()
+
+    def now(self) -> datetime:
+        with self._lock:
+            return cast(datetime, self.wall)
+
+    def monotonic(self) -> float:
+        with self._lock:
+            return cast(float, self.tick)
+
+    def advance(self, seconds: float) -> None:
+        with self._lock:
+            assert type(self.wall) is datetime
+            assert type(self.tick) in {float, int}
+            self.wall += timedelta(seconds=seconds)
+            self.tick = float(self.tick) + seconds
+
+    def set_wall(self, value: object) -> None:
+        with self._lock:
+            self.wall = value
+
+    def set_monotonic(self, value: object) -> None:
+        with self._lock:
+            self.tick = value
+
+
+class _Registry:
+    def __init__(self, probe: _ProbeScript) -> None:
+        self.probe = probe
+
+    def require_activated(self, model_id: str, purpose: str) -> object:
+        del model_id, purpose
+        raise AssertionError("readiness tests replace inspect_readiness before activation")
+
+
+def _decoder(model: object, audio: memoryview) -> LocalAsrHypothesis:
+    del model, audio
+    raise AssertionError("readiness must not decode")
+
+
+class _Invocation:
+    def __init__(self, loop: asyncio.AbstractEventLoop, result: bool | BaseException) -> None:
+        self._loop = loop
+        self.result = result
+        self.entered = asyncio.Event()
+        self.returned = asyncio.Event()
+        self.release = threading.Event()
+
+    def signal_entered(self) -> None:
+        self._loop.call_soon_threadsafe(self.entered.set)
+
+    def signal_returned(self) -> None:
+        self._loop.call_soon_threadsafe(self.returned.set)
+
+
+class _ProbeScript:
+    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
+        self._loop = loop
+        self._pending: deque[_Invocation] = deque()
+        self._lock = threading.Lock()
+        self.calls = 0
+        self.active = 0
+        self.max_active = 0
+        self.thread_ids: list[int] = []
+
+    def queue(self, result: bool | BaseException = True) -> _Invocation:
+        invocation = _Invocation(self._loop, result)
+        with self._lock:
+            self._pending.append(invocation)
+        return invocation
+
+    def inspect(self) -> bool:
+        with pytest.raises(RuntimeError):
+            asyncio.get_running_loop()
+        with self._lock:
+            if not self._pending:
+                raise AssertionError("unexpected readiness inspection")
+            invocation = self._pending.popleft()
+            self.calls += 1
+            self.active += 1
+            self.max_active = max(self.max_active, self.active)
+            self.thread_ids.append(threading.get_ident())
+        invocation.signal_entered()
+        try:
+            if not invocation.release.wait(WAIT_SECONDS):
+                raise AssertionError("readiness inspection was not released")
+            if isinstance(invocation.result, BaseException):
+                raise invocation.result
+            return invocation.result
+        finally:
+            with self._lock:
+                self.active -= 1
+            invocation.signal_returned()
+
+
+def _recognizer(probe: _ProbeScript) -> LocalAsrRecognizer:
+    return LocalAsrRecognizer(_Registry(probe), _decoder)
+
+
+@pytest.fixture
+def inspect_from_registry(monkeypatch: pytest.MonkeyPatch) -> None:
+    def inspect(recognizer: LocalAsrRecognizer) -> bool:
+        registry = cast(_Registry, recognizer._registry)
+        return registry.probe.inspect()
+
+    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect, raising=False)
+
+
+async def _wait(event: asyncio.Event) -> None:
+    await asyncio.wait_for(event.wait(), timeout=WAIT_SECONDS)
+
+
+async def _wait_for_state(
+    source: OfflineAsrStatusLifecycle,
+    expected: str,
+) -> OfflineAsrStatusSnapshot:
+    async with asyncio.timeout(WAIT_SECONDS):
+        while True:
+            snapshot = source.snapshot()
+            if snapshot.state == expected:
+                return snapshot
+            await asyncio.sleep(0)
+
+
+def _release(*invocations: _Invocation) -> None:
+    for invocation in invocations:
+        invocation.release.set()
+
+
+def test_unbound_and_unsupported_observations_are_current_negative_tokens() -> None:
+    clock = _Clock()
+    source = OfflineAsrStatusLifecycle(clock)
+
+    unbound = source.snapshot()
+    assert unbound.state == "not_configured"
+    assert unbound.asr_observed_at == NOW
+    assert repr(unbound) == (
+        "OfflineAsrStatusSnapshot(state='not_configured', "
+        "asr_observed_at=datetime.datetime(2026, 9, 21, 8, 0, tzinfo=datetime.timezone.utc))"
+    )
+    assert tuple(item.name for item in fields(unbound) if not item.name.startswith("_")) == (
+        "state",
+        "asr_observed_at",
+    )
+    source.revalidate(unbound)
+
+    source.bind(object())
+
+    with pytest.raises((PermissionError, RuntimeError)):
+        source.revalidate(unbound)
+    unsupported = source.snapshot()
+    assert unsupported.state == "unverified"
+    assert unsupported.asr_observed_at == NOW
+    source.revalidate(unsupported)
+
+
+@pytest.mark.asyncio
+async def test_started_unsupported_binding_stays_unverified_without_calling_it() -> None:
+    class Unsupported:
+        def inspect_readiness(self) -> bool:
+            raise AssertionError("arbitrary recognizer inspection must not be called")
+
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(Unsupported())
+    await source.start()
+    try:
+        await asyncio.sleep(0)
+        unsupported = source.snapshot()
+        assert unsupported.state == "unverified"
+        source.revalidate(unsupported)
+    finally:
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_exact_recognizer_false_result_publishes_unverified(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue(False)
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(invocation.entered)
+        invocation.release.set()
+        await _wait(invocation.returned)
+        await asyncio.sleep(0)
+        unsupported = await _wait_for_state(source, "unverified")
+        source.revalidate(unsupported)
+    finally:
+        invocation.release.set()
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_prestart_binding_runs_one_owned_thread_and_publishes_ready(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+
+    assert source.snapshot().state == "unverified"
+    await source.start()
+    try:
+        await _wait(invocation.entered)
+        assert source.snapshot().state == "checking"
+        assert probe.thread_ids[0] != threading.get_ident()
+        invocation.release.set()
+        await _wait(invocation.returned)
+        ready = await _wait_for_state(source, "ready")
+        source.revalidate(ready)
+        assert probe.calls == 1
+        assert probe.max_active == 1
+        assert probe.thread_ids[0] != threading.get_ident()
+    finally:
+        invocation.release.set()
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_late_binding_signals_existing_worker_without_starting_from_bind(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    await source.start()
+    try:
+        assert source.snapshot().state == "not_configured"
+        source.bind(_recognizer(probe))
+        assert source.snapshot().state == "unverified"
+        assert not invocation.entered.is_set()
+        await _wait(invocation.entered)
+        assert source.snapshot().state == "checking"
+        invocation.release.set()
+        await _wait_for_state(source, "ready")
+    finally:
+        invocation.release.set()
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_refresh_publishes_checking_then_failure_and_never_runs_concurrently(
+    monkeypatch: pytest.MonkeyPatch,
+    inspect_from_registry: None,
+) -> None:
+    assert readiness_module._REFRESH_SECONDS == 240.0
+    monkeypatch.setattr(readiness_module, "_REFRESH_SECONDS", 0.01)
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    first = probe.queue()
+    refresh = probe.queue(RuntimeError("private native failure"))
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(first.entered)
+        first.release.set()
+        await _wait_for_state(source, "ready")
+        await _wait(refresh.entered)
+        assert source.snapshot().state == "checking"
+        assert probe.max_active == 1
+        refresh.release.set()
+        failed = await _wait_for_state(source, "unavailable")
+        source.revalidate(failed)
+        assert probe.calls == 2
+    finally:
+        _release(first, refresh)
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_every_completed_failure_retries_at_the_same_240_second_interval(
+    monkeypatch: pytest.MonkeyPatch,
+    inspect_from_registry: None,
+) -> None:
+    monkeypatch.setattr(readiness_module, "_REFRESH_SECONDS", 0.01)
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    first = probe.queue(RuntimeError("first"))
+    retry = probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(first.entered)
+        first.release.set()
+        await _wait_for_state(source, "unavailable")
+        await _wait(retry.entered)
+        assert source.snapshot().state == "checking"
+        retry.release.set()
+        await _wait_for_state(source, "ready")
+    finally:
+        _release(first, retry)
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_rebind_during_probe_suppresses_late_result_and_checks_new_generation(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    old_probe = _ProbeScript(loop)
+    new_probe = _ProbeScript(loop)
+    old = old_probe.queue()
+    new = new_probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    old_recognizer = _recognizer(old_probe)
+    new_recognizer = _recognizer(new_probe)
+    source.bind(old_recognizer)
+    await source.start()
+    try:
+        await _wait(old.entered)
+        old_checking = source.snapshot()
+
+        source.bind(new_recognizer)
+        rebound = source.snapshot()
+        assert rebound.state == "unverified"
+        with pytest.raises((PermissionError, RuntimeError)):
+            source.revalidate(old_checking)
+        assert not new.entered.is_set()
+
+        old.release.set()
+        await _wait(old.returned)
+        await _wait(new.entered)
+        assert source.snapshot().state == "checking"
+        assert old_probe.active == 0
+        new.release.set()
+        await _wait_for_state(source, "ready")
+        assert old_probe.calls == new_probe.calls == 1
+    finally:
+        _release(old, new)
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_ready_expires_at_300_seconds_and_current_stale_token_revalidates(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    clock = _Clock()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(clock)
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(invocation.entered)
+        invocation.release.set()
+        ready = await _wait_for_state(source, "ready")
+        assert ready.asr_observed_at == NOW
+
+        clock.advance(299.999)
+        source.revalidate(ready)
+        assert source.snapshot().state == "ready"
+
+        clock.advance(0.001)
+        with pytest.raises((PermissionError, RuntimeError)):
+            source.revalidate(ready)
+        stale = source.snapshot()
+        assert stale.state == "stale"
+        assert stale.asr_observed_at == ready.asr_observed_at
+        source.revalidate(stale)
+    finally:
+        invocation.release.set()
+        await source.stop()
+
+
+def test_foreign_equal_looking_tampered_and_replaced_tokens_are_rejected() -> None:
+    first = OfflineAsrStatusLifecycle(_Clock())
+    second = OfflineAsrStatusLifecycle(_Clock())
+    token = first.snapshot()
+
+    with pytest.raises((PermissionError, RuntimeError)):
+        second.revalidate(token)
+
+    equal_looking = replace(token)
+    assert equal_looking.state == token.state
+    assert equal_looking.asr_observed_at == token.asr_observed_at
+    with pytest.raises((PermissionError, RuntimeError)):
+        first.revalidate(equal_looking)
+
+    tampered = replace(token, state="ready")
+    with pytest.raises((PermissionError, RuntimeError)):
+        first.revalidate(tampered)
+
+    with pytest.raises(FrozenInstanceError):
+        token.state = "ready"  # type: ignore[misc]
+
+    first.bind(object())
+    with pytest.raises((PermissionError, RuntimeError)):
+        first.revalidate(token)
+
+
+@pytest.mark.asyncio
+async def test_duplicate_start_fails_and_stop_before_start_is_idempotent() -> None:
+    running = OfflineAsrStatusLifecycle(_Clock())
+    await running.start()
+    try:
+        with pytest.raises(RuntimeError, match="offline_asr_status_already_started"):
+            await running.start()
+    finally:
+        await running.stop()
+
+    source = OfflineAsrStatusLifecycle(_Clock())
+    await source.stop()
+    stopped = source.snapshot()
+    assert stopped.state == "stopped"
+    source.revalidate(stopped)
+    await source.stop()
+    source.revalidate(stopped)
+    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
+        source.bind(None)
+    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
+        await source.start()
+
+
+@pytest.mark.asyncio
+async def test_stop_publishes_stopped_then_drains_probe_through_repeated_cancellation(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+    await source.start()
+    await _wait(invocation.entered)
+
+    stop_task = asyncio.create_task(source.stop())
+    try:
+        stopped = await _wait_for_state(source, "stopped")
+        source.revalidate(stopped)
+        assert not stop_task.done()
+        stop_task.cancel()
+        stop_task.cancel()
+        await asyncio.sleep(0)
+        assert not stop_task.done()
+        assert probe.active == 1
+    finally:
+        invocation.release.set()
+
+    with pytest.raises(asyncio.CancelledError):
+        await asyncio.wait_for(stop_task, timeout=WAIT_SECONDS)
+    assert probe.active == 0
+    stopped = source.snapshot()
+    assert stopped.state == "stopped"
+    source.revalidate(stopped)
+    await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_drain_propagates_caller_cancellation_at_owned_completion_boundary() -> None:
+    release = asyncio.Event()
+
+    async def owned() -> None:
+        await release.wait()
+
+    owned_task = asyncio.create_task(owned())
+    drain_task: asyncio.Task[None] | None = None
+
+    def cancel_drain_when_owned_completes(_task: asyncio.Task[None]) -> None:
+        assert drain_task is not None
+        drain_task.cancel()
+
+    owned_task.add_done_callback(cancel_drain_when_owned_completes)
+    drain_task = asyncio.create_task(readiness_module._drain_owned_task(owned_task))
+    await asyncio.sleep(0)
+    release.set()
+
+    with pytest.raises(asyncio.CancelledError):
+        await asyncio.wait_for(drain_task, timeout=WAIT_SECONDS)
+    assert owned_task.done()
+    assert not owned_task.cancelled()
+    assert owned_task.exception() is None
+
+
+@pytest.mark.asyncio
+async def test_stop_does_not_sample_invalid_clock_before_draining_owned_probe(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    clock = _Clock()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(clock)
+    source.bind(_recognizer(probe))
+    await source.start()
+    await _wait(invocation.entered)
+
+    clock.set_monotonic(float("nan"))
+    stop_task = asyncio.create_task(source.stop())
+    try:
+        await asyncio.sleep(0)
+        assert not stop_task.done()
+        assert probe.active == 1
+    finally:
+        invocation.release.set()
+
+    await asyncio.wait_for(stop_task, timeout=WAIT_SECONDS)
+    assert probe.active == 0
+    clock.set_monotonic(0.0)
+    stopped = source.snapshot()
+    assert stopped.state == "stopped"
+    source.revalidate(stopped)
+
+
+@pytest.mark.asyncio
+async def test_started_source_rejects_cross_thread_and_cross_loop_bind() -> None:
+    source = OfflineAsrStatusLifecycle(_Clock())
+    await source.start()
+    errors: list[BaseException] = []
+
+    def other_loop() -> None:
+        async def invoke() -> None:
+            try:
+                source.bind(object())
+            except BaseException as error:
+                errors.append(error)
+
+        asyncio.run(invoke())
+
+    thread = threading.Thread(target=other_loop, name="foreign-offline-status-loop")
+    thread.start()
+    thread.join(WAIT_SECONDS)
+    try:
+        assert not thread.is_alive()
+        assert len(errors) == 1
+        assert isinstance(errors[0], RuntimeError)
+        assert "offline_asr_status_loop_mismatch" in str(errors[0])
+        assert source.snapshot().state == "not_configured"
+    finally:
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_clock_rollback_and_nonfinite_values_fail_closed(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    clock = _Clock()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(clock)
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(invocation.entered)
+        invocation.release.set()
+        ready = await _wait_for_state(source, "ready")
+
+        clock.set_wall(NOW - timedelta(seconds=1))
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.revalidate(ready)
+        clock.set_wall(NOW)
+
+        clock.set_monotonic(-1.0)
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+        clock.set_monotonic(float("nan"))
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+        clock.set_monotonic(float("inf"))
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+        assert math.isinf(cast(float, clock.tick))
+
+        clock.set_monotonic(0.0)
+        clock.set_wall(datetime(2026, 9, 21, 8, 0))
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+        clock.set_wall("not-a-time")
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+    finally:
+        clock.set_wall(NOW)
+        clock.set_monotonic(0.0)
+        invocation.release.set()
+        await source.stop()

## apps/core/src/tuntun_core/api/operational_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/operational_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/operational_read_dtos.py
index b181283..182a224 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/operational_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/operational_read_dtos.py
@@ -1,32 +1,38 @@
 from __future__ import annotations
 
 from datetime import datetime, timedelta
 from typing import Annotated, Final, Literal, Self
 
 from pydantic import AfterValidator, AwareDatetime, Field, model_validator
 from tuntun_core.api.dtos import OwnerApiModel
 from tuntun_core.api.operational_dtos import (
+    OFFLINE_PROMPT_TEST_REGISTRY,
     REACHY_GESTURE_TEST_REGISTRY,
+    OfflinePromptOptionView,
     ReachyGestureOptionView,
     ReachyState,
 )
 
 
 def _require_utc(value: datetime) -> datetime:
     if value.utcoffset() != timedelta(0):
         raise ValueError("timestamp must be UTC")
     return value
 
 
 type UtcDatetime = Annotated[AwareDatetime, AfterValidator(_require_utc)]
 
+type OfflineAsrInitializationState = Literal[
+    "not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"
+]
+
 
 class OwnerReachyStatusView(OwnerApiModel):
     state: ReachyState
     transport_configured: bool
     transport_ready: bool | None
     authenticated_session_available: bool | None
     privacy_closed: bool | None
     gesture_tests: Annotated[
         tuple[ReachyGestureOptionView, ...],
         Field(min_length=1, max_length=8),
@@ -55,22 +61,50 @@ class OwnerReachyStatusView(OwnerApiModel):
             raise ValueError("Reachy gesture registry must be exact")
         return self
 
 
 class OwnerAccessStatusView(OwnerApiModel):
     access_mode: Literal["loopback"]
     lan_https: None
     observed_at: UtcDatetime
 
 
+class OwnerOfflineStatusView(OwnerApiModel):
+    state: Literal["ready", "privacy_blocked", "unavailable"]
+    initialization_state: OfflineAsrInitializationState
+    offline_asr_available: bool
+    privacy_closed: bool | None
+    asr_observed_at: UtcDatetime
+    observed_at: UtcDatetime
+    prompt_catalog_version: Literal["guest-1"]
+    prompt_tests: Annotated[tuple[OfflinePromptOptionView, ...], Field(min_length=9, max_length=9)]
+
+    @model_validator(mode="after")
+    def truthful_observed_state(self) -> Self:
+        available = self.initialization_state == "ready" and self.privacy_closed is not None
+        expected = (
+            ("privacy_blocked" if self.privacy_closed else "ready") if available else "unavailable"
+        )
+        if self.state != expected or self.offline_asr_available is not available:
+            raise ValueError("offline observed state is inconsistent")
+        if self.asr_observed_at > self.observed_at:
+            raise ValueError("ASR observation cannot follow response observation")
+        if self.prompt_tests != OFFLINE_PROMPT_TEST_REGISTRY:
+            raise ValueError("offline prompt registry must be exact")
+        return self
+
+
 OWNER_OPERATIONAL_READ_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
     OwnerReachyStatusView,
     OwnerAccessStatusView,
+    OwnerOfflineStatusView,
 )
 
 
 __all__ = (
     "OWNER_OPERATIONAL_READ_DTO_MODELS",
     "OwnerAccessStatusView",
+    "OwnerOfflineStatusView",
+    "OfflineAsrInitializationState",
     "OwnerReachyStatusView",
     "UtcDatetime",
 )

## apps/core/src/tuntun_core/api/route_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/route_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
index bf825e1..876e1ca 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/route_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
@@ -187,21 +187,21 @@ OWNER_API_V1_ROUTES: Final[tuple[OwnerApiRoute, ...]] = (
     ),
     _route("GET", "/budget", "Empty", "OwnerBudgetView"),
     _route("PATCH", "/budget", "BudgetPatchRequest", "BudgetView"),
     _route("GET", "/reachy", "Empty", "OwnerReachyStatusView"),
     _route(
         "POST",
         "/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
-    _route("GET", "/offline", "Empty", "OfflineCapabilityView"),
+    _route("GET", "/offline", "Empty", "OwnerOfflineStatusView"),
     _route(
         "POST",
         "/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     _route("GET", "/privacy", "Empty", "PrivacyView"),
     _route("POST", "/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     _route("POST", "/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     _route("GET", "/access", "Empty", "OwnerAccessStatusView"),

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index 07ed343..de07ef0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -1,12 +1,13 @@
 from __future__ import annotations
 
+import inspect
 import re
 from collections.abc import Awaitable, Callable
 from dataclasses import dataclass, fields
 from datetime import datetime
 from enum import Enum
 from typing import Annotated, cast
 from uuid import UUID
 
 from fastapi import HTTPException, Request
 from pydantic import BeforeValidator, Field
@@ -20,29 +21,34 @@ from tuntun_core.api.identity_memory_dtos import (
     MemoryView,
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditFilter,
     AuditListView,
     BackupFilter,
     BackupListView,
 )
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
-from tuntun_core.api.operational_dtos import OfflineCapabilityView, PrivacyView
-from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+from tuntun_core.api.operational_dtos import OfflinePromptOptionView, PrivacyView
+from tuntun_core.api.operational_read_dtos import (
+    OwnerAccessStatusView,
+    OwnerOfflineStatusView,
+    OwnerReachyStatusView,
+)
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     OwnerSearchFilter,
     OwnerSearchView,
 )
 from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
+from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     ConsentView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
     ProfileView,
 )
 from tuntun_core.api.provider_budget_read_dtos import OwnerBudgetView, OwnerProviderListView
 from tuntun_core.api.search_dtos import SearchStatusV1
@@ -69,21 +75,21 @@ def _parse_canonical_uuid_path(value: object) -> UUID:
 type CanonicalUuidPath = Annotated[UUID, BeforeValidator(_parse_canonical_uuid_path)]
 type OpaqueMemoryHandlePath = Annotated[
     str,
     Field(min_length=16, max_length=128, pattern=r"^memh_v1_[A-Za-z0-9_]+$"),
 ]
 
 type OverviewReader = Callable[[OwnerRequestContext], Awaitable[OverviewView]]
 type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[OwnerProviderListView]]
 type BudgetReader = Callable[[OwnerRequestContext], Awaitable[OwnerBudgetView]]
 type ReachyReader = Callable[[OwnerRequestContext], Awaitable[OwnerReachyStatusView]]
-type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OfflineCapabilityView]]
+type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OwnerOfflineReadResult]]
 type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[PrivacyView]]
 type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[OwnerAccessStatusView]]
 type PasskeyListReader = Callable[[OwnerRequestContext], Awaitable[PasskeyListView]]
 type ProfileReader = Callable[[OwnerRequestContext, UUID], Awaitable[ProfileView]]
 type ConsentListReader = Callable[[OwnerRequestContext, UUID], Awaitable[ConsentListView]]
 type EnrollmentReader = Callable[[OwnerRequestContext, UUID], Awaitable[EnrollmentView]]
 type MemoryReader = Callable[[OwnerRequestContext, str], Awaitable[MemoryView]]
 type BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
 type ProfileListReader = Callable[[OwnerRequestContext, ProfileFilter], Awaitable[ProfileListView]]
 type MemoryListReader = Callable[[OwnerRequestContext, MemoryFilter], Awaitable[MemoryListView]]
@@ -139,21 +145,21 @@ class OwnerReadPorts:
 
     async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
         return await self.provider_list_reader(context)
 
     async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
         return await self.budget_reader(context)
 
     async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
         return await self.reachy_reader(context)
 
-    async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
+    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult:
         return await self.offline_capability_reader(context)
 
     async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
         return await self.privacy_reader(context)
 
     async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
         return await self.access_config_reader(context)
 
     async def passkeys(self, context: OwnerRequestContext) -> PasskeyListView:
         return await self.passkey_list_reader(context)
@@ -280,20 +286,57 @@ async def require_exact_owner_filter_query[
 
     try:
         result = model_type.model_validate(query.model_dump(mode="python"), strict=True)
     except Exception as error:
         raise owner_read_request_invalid() from error
     if type(result) is not model_type:
         raise owner_read_request_invalid()
     return result
 
 
+async def require_exact_owner_offline_read(
+    request: Request,
+    reader: OfflineCapabilityReader,
+    context: OwnerRequestContext,
+) -> OwnerOfflineStatusView:
+    try:
+        pending = await reader(context)
+        if type(pending) is not OwnerOfflineReadResult:
+            raise TypeError("exact offline read result required")
+        pending.__post_init__()
+    except Exception as error:
+        raise owner_read_unavailable() from error
+    await revalidate_owner_request_context(request, context)
+    try:
+        result = pending.finalize()
+        if inspect.iscoroutine(result):
+            result.close()
+        if type(result) is not OwnerOfflineStatusView:
+            raise TypeError("exact offline status required")
+        if set(result.__dict__) != set(OwnerOfflineStatusView.model_fields):
+            raise ValueError("exact offline fields required")
+        if type(result.prompt_tests) is not tuple or any(
+            type(item) is not OfflinePromptOptionView
+            or set(item.__dict__) != set(OfflinePromptOptionView.model_fields)
+            for item in result.prompt_tests
+        ):
+            raise ValueError("exact offline prompt fields required")
+        payload = dict(result.__dict__)
+        payload["prompt_tests"] = tuple(
+            OfflinePromptOptionView.model_validate(dict(item.__dict__), strict=True)
+            for item in result.prompt_tests
+        )
+        return OwnerOfflineStatusView.model_validate(payload, strict=True)
+    except Exception as error:
+        raise owner_read_unavailable() from error
+
+
 async def require_exact_owner_read_model[OwnerReadModel: OwnerApiModel](
     request: Request,
     reader: Callable[[OwnerRequestContext], Awaitable[OwnerReadModel]],
     context: OwnerRequestContext,
     model_type: type[OwnerReadModel],
 ) -> OwnerReadModel:
     try:
         result = await reader(context)
     except Exception as error:
         raise owner_read_unavailable() from error
@@ -491,12 +534,13 @@ __all__ = (
     "SearchStatusReader",
     "owner_read_ports_from_request",
     "owner_read_request_invalid",
     "owner_read_unavailable",
     "reject_owner_read_request_authority",
     "require_exact_owner_argument_read_model",
     "require_exact_owner_consent_read",
     "require_exact_owner_filter_query",
     "require_exact_owner_filtered_read_model",
     "require_exact_owner_memory_read",
+    "require_exact_owner_offline_read",
     "require_exact_owner_read_model",
 )

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index 71f4cf2..ef36514 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -13,22 +13,26 @@ from tuntun_core.api.identity_memory_dtos import (
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditEventSummaryView,
     AuditFilter,
     AuditListView,
     BackupFilter,
     BackupListView,
     BackupSummaryView,
 )
-from tuntun_core.api.operational_dtos import OfflineCapabilityView, PrivacyView
-from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+from tuntun_core.api.operational_dtos import PrivacyView
+from tuntun_core.api.operational_read_dtos import (
+    OwnerAccessStatusView,
+    OwnerOfflineStatusView,
+    OwnerReachyStatusView,
+)
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     ApprovalSummaryView,
     OwnerConsoleCapabilitiesView,
     OwnerSearchFilter,
     OwnerSearchResultView,
     OwnerSearchView,
 )
 from tuntun_core.api.owner_auth import (
@@ -39,20 +43,21 @@ from tuntun_core.api.owner_auth import (
 from tuntun_core.api.owner_reads import (
     CanonicalUuidPath,
     OpaqueMemoryHandlePath,
     owner_read_ports_from_request,
     reject_owner_read_request_authority,
     require_exact_owner_argument_read_model,
     require_exact_owner_consent_read,
     require_exact_owner_filter_query,
     require_exact_owner_filtered_read_model,
     require_exact_owner_memory_read,
+    require_exact_owner_offline_read,
     require_exact_owner_read_model,
 )
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
     ProfileSummaryView,
     ProfileView,
 )
@@ -167,28 +172,27 @@ def register_owner_read_routes(app: FastAPI) -> None:
     ) -> OwnerReachyStatusView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(
             request, ports.reachy, context, OwnerReachyStatusView
         )
 
     async def offline(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
-    ) -> OfflineCapabilityView:
+    ) -> OwnerOfflineStatusView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
-        return await require_exact_owner_read_model(
+        return await require_exact_owner_offline_read(
             request,
             ports.offline,
             context,
-            OfflineCapabilityView,
         )
 
     async def privacy(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> PrivacyView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(request, ports.privacy, context, PrivacyView)
 
@@ -409,21 +413,21 @@ def register_owner_read_routes(app: FastAPI) -> None:
         "/api/v1/reachy",
         reachy,
         methods=["GET"],
         response_model=OwnerReachyStatusView,
         name="owner_reads.reachy",
     )
     app.add_api_route(
         "/api/v1/offline",
         offline,
         methods=["GET"],
-        response_model=OfflineCapabilityView,
+        response_model=OwnerOfflineStatusView,
         name="owner_reads.offline",
     )
     app.add_api_route(
         "/api/v1/privacy",
         privacy,
         methods=["GET"],
         response_model=PrivacyView,
         name="owner_reads.privacy",
     )
     app.add_api_route(

## apps/core/src/tuntun_core/api/owner_offline_read.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/owner_offline_read.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_offline_read.py
index e69de29..a61d768 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/owner_offline_read.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_offline_read.py
@@ -0,0 +1,23 @@
+"""Internal synchronous publication seam; never an HTTP request or response DTO."""
+
+from __future__ import annotations
+
+from collections.abc import Callable
+from dataclasses import dataclass
+
+from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+
+
+@dataclass(frozen=True, slots=True, repr=False)
+class OwnerOfflineReadResult:
+    finalize: Callable[[], OwnerOfflineStatusView]
+
+    def __post_init__(self) -> None:
+        if not callable(self.finalize):
+            raise TypeError("owner offline finalizer must be callable")
+
+    def __repr__(self) -> str:
+        return "OwnerOfflineReadResult()"
+
+
+__all__ = ("OwnerOfflineReadResult",)

## tests/contract/test_owner_operational_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_operational_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_read_dtos.py
index e8eba09..eec421a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_operational_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_read_dtos.py
@@ -1,20 +1,27 @@
 from __future__ import annotations
 
 import hashlib
 import json
 from datetime import UTC, datetime, timedelta, timezone
 from typing import Any
 
 import pytest
 from pydantic import ValidationError
-from tuntun_core.api.operational_dtos import AccessConfigView, ReachyView
+from tuntun_core.api.operational_dtos import (
+    OFFLINE_PROMPT_TEST_REGISTRY,
+    AccessConfigView,
+    OfflineCapabilityView,
+    OfflinePromptOptionView,
+    OfflinePromptTestRequest,
+    ReachyView,
+)
 
 _OBSERVED_AT = datetime(2026, 9, 21, 4, 30, tzinfo=UTC)
 _STATES = (
     "not_configured",
     "ready",
     "privacy_blocked",
     "unavailable",
     "degraded",
 )
 
@@ -267,26 +274,28 @@ def test_access_status_is_exact_loopback_observation_with_required_null() -> Non
     for payload in invalid_payloads:
         with pytest.raises(ValidationError):
             OwnerAccessStatusView.model_validate(payload)
 
 
 def test_operational_read_registry_contains_only_new_closed_models() -> None:
     from tuntun_core.api.dtos import OwnerApiModel
     from tuntun_core.api.operational_read_dtos import (
         OWNER_OPERATIONAL_READ_DTO_MODELS,
         OwnerAccessStatusView,
+        OwnerOfflineStatusView,
         OwnerReachyStatusView,
     )
 
     assert (
         OwnerReachyStatusView,
         OwnerAccessStatusView,
+        OwnerOfflineStatusView,
     ) == OWNER_OPERATIONAL_READ_DTO_MODELS
     for model in OWNER_OPERATIONAL_READ_DTO_MODELS:
         assert issubclass(model, OwnerApiModel)
         assert model.model_config.get("strict") is True
         assert model.model_config.get("extra") == "forbid"
         assert model.model_config.get("frozen") is True
 
     assert tuple(OwnerReachyStatusView.model_fields) == (
         "state",
         "transport_configured",
@@ -300,27 +309,150 @@ def test_operational_read_registry_contains_only_new_closed_models() -> None:
         "access_mode",
         "lan_https",
         "observed_at",
     )
 
 
 def test_reachy_and_access_mutation_era_schemas_remain_unchanged() -> None:
     expected_hashes = {
         "ReachyView": "c1b058ea389019d8d7c18b95a123aa21ec056cc37f57c31905a8691b93ceac5b",
         "AccessConfigView": "6b5f9258a503f563be9e597229a3ec633d503b930e243f9b1b23757676dfa615",
+        "OfflineCapabilityView": "e0542d1d942658e7303e994ceec4753ba293a50bc74250f4ee3a0dab4e9450d7",
+        "OfflinePromptTestRequest": (
+            "dcf018559ad5179cb5159da509d002a20c768cee5da3d6ff38e0ef56e0dd3950"
+        ),
+        "OfflinePromptOptionView": (
+            "1e0d1edc505009a8785eb2d799b1c922168de136d91d0c0661a495e3764795ee"
+        ),
     }
     actual_hashes: dict[str, str] = {}
-    for model in (ReachyView, AccessConfigView):
+    for model in (
+        ReachyView,
+        AccessConfigView,
+        OfflineCapabilityView,
+        OfflinePromptTestRequest,
+        OfflinePromptOptionView,
+    ):
         canonical = json.dumps(
             model.model_json_schema(), sort_keys=True, separators=(",", ":")
         ).encode()
         actual_hashes[model.__name__] = hashlib.sha256(canonical).hexdigest()
     assert actual_hashes == expected_hashes
 
 
 def test_reachy_get_does_not_reuse_mutation_era_state() -> None:
     from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
 
     rows = {(route.method, route.path): route.response for route in OWNER_API_V1_ROUTES}
     assert rows["GET", "/api/v1/reachy"] == "OwnerReachyStatusView"
     assert rows["GET", "/api/v1/access"] == "OwnerAccessStatusView"
     assert rows["PATCH", "/api/v1/access"] == "AccessConfigView"
+
+
+def _offline_payload(**overrides: object) -> dict[str, object]:
+    payload: dict[str, object] = {
+        "state": "ready",
+        "initialization_state": "ready",
+        "offline_asr_available": True,
+        "privacy_closed": False,
+        "asr_observed_at": _OBSERVED_AT,
+        "observed_at": _OBSERVED_AT + timedelta(seconds=1),
+        "prompt_catalog_version": "guest-1",
+        "prompt_tests": OFFLINE_PROMPT_TEST_REGISTRY,
+    }
+    payload.update(overrides)
+    return payload
+
+
+@pytest.mark.parametrize(
+    "initialization",
+    (
+        "not_configured",
+        "unverified",
+        "checking",
+        "ready",
+        "unavailable",
+        "stale",
+        "stopped",
+    ),
+)
+@pytest.mark.parametrize("privacy", (True, False, None))
+def test_offline_observation_state_matrix(initialization: str, privacy: bool | None) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+
+    available = initialization == "ready" and privacy is not None
+    state = ("privacy_blocked" if privacy else "ready") if available else "unavailable"
+    payload = _offline_payload(
+        initialization_state=initialization,
+        privacy_closed=privacy,
+        state=state,
+        offline_asr_available=available,
+    )
+    view = OwnerOfflineStatusView.model_validate(payload)
+    assert view.initialization_state == initialization
+    assert view.privacy_closed is privacy
+    assert view.offline_asr_available is available
+    assert view.asr_observed_at == _OBSERVED_AT
+    for wrong_state in {"ready", "privacy_blocked", "unavailable"} - {state}:
+        with pytest.raises(ValidationError):
+            OwnerOfflineStatusView.model_validate({**payload, "state": wrong_state})
+    with pytest.raises(ValidationError):
+        OwnerOfflineStatusView.model_validate({**payload, "offline_asr_available": not available})
+
+
+def test_offline_observation_requires_exact_fields_types_times_and_registry() -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+
+    payload = _offline_payload()
+    assert tuple(OwnerOfflineStatusView.model_fields) == tuple(payload)
+    for name in payload:
+        with pytest.raises(ValidationError):
+            OwnerOfflineStatusView.model_validate(
+                {key: val for key, val in payload.items() if key != name}
+            )
+    invalid = (
+        {"privacy_closed": 0},
+        {"privacy_closed": "false"},
+        {"offline_asr_available": 1},
+        {"offline_asr_available": "true"},
+        {"initialization_state": "initialized"},
+        {"state": "ok"},
+        {"observed_at": _OBSERVED_AT - timedelta(microseconds=1)},
+        {"asr_observed_at": _OBSERVED_AT.replace(tzinfo=None)},
+        {"observed_at": _OBSERVED_AT.astimezone(timezone(timedelta(hours=8)))},
+        {"prompt_catalog_version": "guest-2"},
+        {"prompt_tests": ()},
+        {"prompt_tests": OFFLINE_PROMPT_TEST_REGISTRY[:1]},
+        {"prompt_tests": tuple(reversed(OFFLINE_PROMPT_TEST_REGISTRY))},
+        {"prompt_tests": (OFFLINE_PROMPT_TEST_REGISTRY[0],) * 9},
+        {
+            "prompt_tests": (
+                OFFLINE_PROMPT_TEST_REGISTRY[0].model_copy(update={"display_text": "Changed"}),
+                *OFFLINE_PROMPT_TEST_REGISTRY[1:],
+            )
+        },
+        {"updated_at": _OBSERVED_AT},
+        {"private": "must-not-serialize"},
+    )
+    for override in invalid:
+        with pytest.raises(ValidationError):
+            OwnerOfflineStatusView.model_validate(_offline_payload(**override))
+    encoded = OwnerOfflineStatusView.model_validate(payload).model_dump(mode="json")
+    for name in ("asr_observed_at", "observed_at"):
+        for timestamp in (
+            "not-a-date",
+            "2026-02-30T00:00:00Z",
+            "2026-09-21T00:00:00",
+            "2026-09-21T08:00:00+08:00",
+        ):
+            with pytest.raises(ValidationError):
+                OwnerOfflineStatusView.model_validate_json(json.dumps({**encoded, name: timestamp}))
+    with pytest.raises(ValidationError):
+        OwnerOfflineStatusView.model_validate(
+            OfflineCapabilityView(
+                state="ready",
+                offline_asr_available=True,
+                prompt_catalog_version="guest-1",
+                prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+                updated_at=_OBSERVED_AT,
+            ).model_dump()
+        )

## tests/contract/test_owner_operational_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_operational_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_dtos.py
index 7c6342a..38f7151 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_operational_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_dtos.py
@@ -12,21 +12,21 @@ from pydantic import ValidationError
 from tuntun_contracts.base import ContractModel
 
 TARGET_OPERATIONAL_ROWS = (
     ("GET", "/api/v1/reachy", "Empty", "OwnerReachyStatusView"),
     (
         "POST",
         "/api/v1/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
-    ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
+    ("GET", "/api/v1/offline", "Empty", "OwnerOfflineStatusView"),
     (
         "POST",
         "/api/v1/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
     ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     ("GET", "/api/v1/access", "Empty", "OwnerAccessStatusView"),
@@ -278,35 +278,35 @@ def test_current_operational_route_names_and_legacy_registry_are_exact() -> None
         "AccessConfigView",
         "AccessConfigPatchRequest",
     )
     route_names = {row[2] for row in TARGET_OPERATIONAL_ROWS if row[2] != "Empty"} | {
         row[3] for row in TARGET_OPERATIONAL_ROWS if row[3] not in {"204", "Empty"}
     }
     assert route_names == {
         "OwnerReachyStatusView",
         "GestureTestRequest",
         "AcceptedOperationView",
-        "OfflineCapabilityView",
+        "OwnerOfflineStatusView",
         "OfflinePromptTestRequest",
         "PrivacyView",
         "PrivacyActivateRequest",
         "PrivacyDeactivateRequest",
         "OwnerAccessStatusView",
         "AccessConfigPatchRequest",
         "AccessConfigView",
     }
     read_dtos = _module("tuntun_core.api.operational_read_dtos")
     registry = _module("tuntun_core.api.owner_dto_registry")
-    for name in ("OwnerReachyStatusView", "OwnerAccessStatusView"):
+    for name in ("OwnerReachyStatusView", "OwnerAccessStatusView", "OwnerOfflineStatusView"):
         assert registry.OWNER_API_ROUTE_DTO_MODELS_BY_NAME[name] is getattr(read_dtos, name)
 
-    # The legacy registry remains exact even though the two GETs use new DTOs.
+    # The legacy registry remains exact even though the three GETs use new DTOs.
     assert set(expected_names) <= set(operational_dtos.__all__)
 
     routed_models = operational_dtos.OPERATIONAL_ROUTE_DTO_MODELS
     assert type(routed_models) is tuple
     assert tuple(model.__name__ for model in routed_models) == expected_names
     assert len(routed_models) == len(set(routed_models)) == len(expected_names)
     assert {getattr(operational_dtos, name) for name in expected_names} == set(routed_models)
     assert routed_models.count(operational_dtos.AcceptedOperationView) == 1
     assert routed_models.count(operational_dtos.PrivacyActivateRequest) == 1
     assert routed_models.count(operational_dtos.PrivacyDeactivateRequest) == 1

## tests/contract/test_owner_api_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_api_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
index 48caebe..f6e9b09 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_api_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
@@ -163,21 +163,21 @@ EXPECTED_OWNER_API_V1_ROUTES: tuple[tuple[str, str, str, str], ...] = (
     ),
     ("GET", "/api/v1/budget", "Empty", "OwnerBudgetView"),
     ("PATCH", "/api/v1/budget", "BudgetPatchRequest", "BudgetView"),
     ("GET", "/api/v1/reachy", "Empty", "OwnerReachyStatusView"),
     (
         "POST",
         "/api/v1/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
-    ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
+    ("GET", "/api/v1/offline", "Empty", "OwnerOfflineStatusView"),
     (
         "POST",
         "/api/v1/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
     ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     ("GET", "/api/v1/access", "Empty", "OwnerAccessStatusView"),

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index 2d6e420..5e849b8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -36,38 +36,43 @@ from tuntun_core.api.lifecycle_dtos import (
 )
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.operational_dtos import (
     OFFLINE_PROMPT_TEST_REGISTRY,
     REACHY_GESTURE_TEST_REGISTRY,
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
 )
-from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+from tuntun_core.api.operational_read_dtos import (
+    OwnerAccessStatusView,
+    OwnerOfflineStatusView,
+    OwnerReachyStatusView,
+)
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     ApprovalSummaryView,
     BudgetView,
     OwnerSearchFilter,
     OwnerSearchResultView,
     OwnerSearchView,
     ProviderListView,
 )
 from tuntun_core.api.owner_app import OwnerApiApplication, OwnerAppDependencies, create_owner_app
 from tuntun_core.api.owner_auth import (
     LoopbackProofRequest,
     LoopbackProofVerification,
     OwnerAuthPorts,
     OwnerRequestContext,
 )
+from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
 from tuntun_core.api.owner_reads import (
     AccessConfigReader,
     BudgetReader,
     OfflineCapabilityReader,
     OverviewReader,
     OwnerReadPorts,
     OwnerSearchReader,
     PrivacyReader,
     ProviderListReader,
     ReachyReader,
@@ -362,28 +367,33 @@ class _Reads:
         return OwnerReachyStatusView(
             state="ready",
             transport_configured=True,
             transport_ready=True,
             authenticated_session_available=True,
             privacy_closed=False,
             gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
             observed_at=_NOW,
         )
 
-    async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
+    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult:
         self._record("offline", context)
-        return OfflineCapabilityView(
-            state="ready",
-            offline_asr_available=True,
-            prompt_catalog_version="guest-1",
-            prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
-            updated_at=_NOW,
+        return OwnerOfflineReadResult(
+            finalize=lambda: OwnerOfflineStatusView(
+                state="ready",
+                initialization_state="ready",
+                offline_asr_available=True,
+                privacy_closed=False,
+                prompt_catalog_version="guest-1",
+                prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+                asr_observed_at=_NOW,
+                observed_at=_NOW,
+            )
         )
 
     async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
         self._record("privacy", context)
         return PrivacyView(
             state="inactive",
             local_authority_closed=False,
             edge_acknowledged=False,
             missing_acknowledgements=(),
             updated_at=_NOW,
@@ -1860,20 +1870,181 @@ async def test_owner_read_revalidates_session_after_read_before_publication() ->
     )
 
     assert "overview" in reads.contexts
     assert sessions.current_principal_calls == 2
     assert response.status_code == 401
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert "profile_count" not in response.text
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("revoked", (False, True))
+async def test_offline_finalizes_only_after_terminal_owner_revalidation(revoked: bool) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+    from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
+
+    sessions = _Sessions()
+    if revoked:
+        sessions.reject_current_principal_after = 2
+    finalization_calls: list[int] = []
+
+    def finalize() -> OwnerOfflineStatusView:
+        finalization_calls.append(sessions.current_principal_calls)
+        return OwnerOfflineStatusView(
+            state="ready",
+            initialization_state="ready",
+            offline_asr_available=True,
+            privacy_closed=False,
+            asr_observed_at=_NOW,
+            observed_at=_NOW,
+            prompt_catalog_version="guest-1",
+            prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+        )
+
+    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        assert sessions.current_principal_calls == 1
+        return OwnerOfflineReadResult(finalize=finalize)
+
+    app = create_owner_app(
+        _dependencies(
+            login=_Login(),
+            sessions=sessions,
+            reads=replace(_read_ports(_Reads()), offline_capability_reader=offline),
+        )
+    )
+    response = await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
+    assert response.status_code == (401 if revoked else 200)
+    assert finalization_calls == ([] if revoked else [2])
+    assert response.headers["cache-control"] == "no-store"
+    if not revoked:
+        assert response.json()["initialization_state"] == "ready"
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "kind",
+    (
+        "exception",
+        "dict",
+        "legacy",
+        "constructed",
+        "extra",
+        "envelope",
+        "subclass",
+        "nested_extra",
+        "nested_value",
+    ),
+)
+async def test_offline_finalizer_rejects_malformed_results_without_leakage(kind: str) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+    from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
+
+    def finalize() -> OwnerOfflineStatusView:
+        if kind == "exception":
+            raise RuntimeError("private-offline-detail")
+        if kind == "dict":
+            return cast(OwnerOfflineStatusView, {"private": "private-offline-detail"})
+        if kind == "legacy":
+            return cast(
+                OwnerOfflineStatusView,
+                OfflineCapabilityView(
+                    state="ready",
+                    offline_asr_available=True,
+                    prompt_catalog_version="guest-1",
+                    prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+                    updated_at=_NOW,
+                ),
+            )
+        view = OwnerOfflineStatusView(
+            state="ready",
+            initialization_state="ready",
+            offline_asr_available=True,
+            privacy_closed=False,
+            asr_observed_at=_NOW,
+            observed_at=_NOW,
+            prompt_catalog_version="guest-1",
+            prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+        )
+        if kind == "constructed":
+            return view.model_copy(update={"offline_asr_available": "true"})
+        if kind == "subclass":
+
+            class Subclass(OwnerOfflineStatusView):
+                pass
+
+            return Subclass(**view.model_dump())
+        if kind in {"nested_extra", "nested_value"}:
+            option = OFFLINE_PROMPT_TEST_REGISTRY[0].model_copy()
+            if kind == "nested_extra":
+                option.__dict__["private"] = "private-offline-detail"
+            else:
+
+                class NonString:
+                    def __eq__(self, other: object) -> bool:
+                        return True
+
+                option.__dict__["catalog_version"] = NonString()
+            return view.model_copy(
+                update={"prompt_tests": (option, *OFFLINE_PROMPT_TEST_REGISTRY[1:])}
+            )
+        view.__dict__["private"] = "private-offline-detail"
+        return view
+
+    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        result = OwnerOfflineReadResult(finalize=finalize)
+        if kind == "envelope":
+            object.__setattr__(result, "finalize", "private-offline-detail")
+        return result
+
+    app = _app_with_read_ports(replace(_read_ports(_Reads()), offline_capability_reader=offline))
+    response = await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert "private-offline-detail" not in response.text
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("stage", ("reader", "finalizer"))
+async def test_offline_cancellation_is_not_an_unavailable_response(stage: str) -> None:
+    import asyncio
+
+    def finalize() -> OwnerOfflineStatusView:
+        raise asyncio.CancelledError()
+
+    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        if stage == "reader":
+            raise asyncio.CancelledError()
+        return OwnerOfflineReadResult(finalize=finalize)
+
+    app = _app_with_read_ports(replace(_read_ports(_Reads()), offline_capability_reader=offline))
+    with pytest.raises(asyncio.CancelledError):
+        await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
+
+
+@pytest.mark.asyncio
+async def test_offline_rejects_async_finalizer_without_executing_it() -> None:
+    calls: list[str] = []
+
+    async def finalize() -> OwnerOfflineStatusView:
+        calls.append("unexpected async work")
+        raise AssertionError("must not execute")
+
+    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        return OwnerOfflineReadResult(finalize=cast(object, finalize))  # type: ignore[arg-type]
+
+    app = _app_with_read_ports(replace(_read_ports(_Reads()), offline_capability_reader=offline))
+    response = await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
+    assert response.status_code == 503
+    assert calls == []
+
+
 @pytest.mark.asyncio
 @pytest.mark.parametrize(("name", "path"), _READ_ROUTE_CASES)
 async def test_owner_read_routes_reject_query_and_body_before_reader_invocation(
     name: str,
     path: str,
 ) -> None:
     app, _login, _sessions, reads = _app()
 
     query_response = await _request(
         app,
@@ -2080,22 +2251,22 @@ async def test_owner_read_route_wrong_result_fails_closed_without_detail_leakage
 
     async def wrong_providers(context: OwnerRequestContext) -> OwnerProviderListView:
         return cast(OwnerProviderListView, await wrong_result(context))
 
     async def wrong_budget(context: OwnerRequestContext) -> OwnerBudgetView:
         return cast(OwnerBudgetView, await wrong_result(context))
 
     async def wrong_reachy(context: OwnerRequestContext) -> OwnerReachyStatusView:
         return cast(OwnerReachyStatusView, await wrong_result(context))
 
-    async def wrong_offline(context: OwnerRequestContext) -> OfflineCapabilityView:
-        return cast(OfflineCapabilityView, await wrong_result(context))
+    async def wrong_offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        return cast(OwnerOfflineReadResult, await wrong_result(context))
 
     async def wrong_privacy(context: OwnerRequestContext) -> PrivacyView:
         return cast(PrivacyView, await wrong_result(context))
 
     async def wrong_access(context: OwnerRequestContext) -> OwnerAccessStatusView:
         return cast(OwnerAccessStatusView, await wrong_result(context))
 
     async def wrong_search_status(context: OwnerRequestContext) -> SearchStatusV1:
         return cast(SearchStatusV1, await wrong_result(context))
 

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index 99e8af6..3f846d0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -1515,34 +1515,21 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
     case "profiles":
       return (
         hasExactKeys(value, ["next_cursor", "profiles"]) &&
         (value.next_cursor === null || (typeof value.next_cursor === "string" &&
           /^[A-Za-z0-9_-]{16,512}$/u.test(value.next_cursor))) &&
         isArrayOf(value.profiles, isProfileSummaryView)
       );
     case "budget":
       return isOwnerBudgetView(value);
     case "offline":
-      return (
-        hasExactKeys(value, [
-          "offline_asr_available",
-          "prompt_catalog_version",
-          "prompt_tests",
-          "state",
-          "updated_at",
-        ]) &&
-        typeof value.offline_asr_available === "boolean" &&
-        typeof value.prompt_catalog_version === "string" &&
-        Array.isArray(value.prompt_tests) &&
-        typeof value.state === "string" &&
-        typeof value.updated_at === "string"
-      );
+      return isOwnerOfflineStatusView(value);
     case "overview":
       return (
         hasExactKeys(value, [
           "active_profile_count",
           "consent_health",
           "generated_at",
           "pending_operation_count",
           "profile_count",
         ]) &&
         Number.isSafeInteger(value.active_profile_count) &&
@@ -1562,20 +1549,59 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
       return isPrivacyView(value);
     case "providers":
       return isOwnerProviderListView(value);
     case "reachy":
       return isOwnerReachyStatusView(value);
     case "searchStatus":
       return isSearchStatusView(value);
   }
 }
 
+const offlineInitializationStates = [
+  "not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped",
+];
+const offlinePromptRegistry = ([
+  ["guest_cloud_stt", "STT"],
+  ["guest_cloud_reasoning", "reasoning"],
+  ["guest_cloud_tts", "TTS"],
+] as const).flatMap(([prompt_id, label]) => ([
+  ["en", ""], ["hi", " Hindi"], ["hinglish", " Hinglish"],
+] as const).map(([language, languageLabel]) => ({
+  prompt_id, language, catalog_version: "guest-1",
+  display_text: `Cloud ${label}${languageLabel} consent prompt.`,
+})));
+
+function isOwnerOfflineStatusView(value: Record<string, unknown>): boolean {
+  if (!hasExactKeys(value, [
+    "state", "initialization_state", "offline_asr_available", "privacy_closed",
+    "asr_observed_at", "observed_at", "prompt_catalog_version", "prompt_tests",
+  ]) || typeof value.initialization_state !== "string" ||
+    !offlineInitializationStates.includes(value.initialization_state) ||
+    typeof value.offline_asr_available !== "boolean" ||
+    !(value.privacy_closed === null || typeof value.privacy_closed === "boolean") ||
+    !isUtcRfc3339Timestamp(value.asr_observed_at) ||
+    !isUtcRfc3339Timestamp(value.observed_at) ||
+    compareAwareRfc3339Timestamps(value.asr_observed_at, value.observed_at) > 0 ||
+    value.prompt_catalog_version !== "guest-1" ||
+    !Array.isArray(value.prompt_tests) || value.prompt_tests.length !== offlinePromptRegistry.length ||
+    !value.prompt_tests.every((item: unknown, index: number) => {
+      const expected = offlinePromptRegistry[index];
+      return expected !== undefined && isRecord(item) &&
+        hasExactKeys(item, ["prompt_id", "language", "catalog_version", "display_text"]) &&
+        item.prompt_id === expected.prompt_id && item.language === expected.language &&
+        item.catalog_version === expected.catalog_version && item.display_text === expected.display_text;
+    })) return false;
+  const available = value.initialization_state === "ready" && value.privacy_closed !== null;
+  const expected = available ? (value.privacy_closed ? "privacy_blocked" : "ready") : "unavailable";
+  return value.offline_asr_available === available && value.state === expected;
+}
+
 function isOwnerAccessStatusView(value: Record<string, unknown>): boolean {
   return hasExactKeys(value, ["access_mode", "lan_https", "observed_at"]) &&
     value.access_mode === "loopback" &&
     value.lan_https === null &&
     isUtcRfc3339Timestamp(value.observed_at);
 }
 
 function isOwnerReachyStatusView(value: Record<string, unknown>): boolean {
   if (!hasExactKeys(value, [
     "authenticated_session_available",

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index abfbaae..8620d90 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -160,20 +160,39 @@ function reachyStatusFixture(overrides: Record<string, unknown> = {}) {
     gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
     observed_at: "2026-09-21T04:30:00Z",
     privacy_closed: false,
     state: "ready",
     transport_configured: true,
     transport_ready: true,
     ...overrides,
   };
 }
 
+function offlineStatusFixture(overrides: Record<string, unknown> = {}) {
+  const prompt_tests = ([
+    ["guest_cloud_stt", "STT"],
+    ["guest_cloud_reasoning", "reasoning"],
+    ["guest_cloud_tts", "TTS"],
+  ] as const).flatMap(([prompt_id, label]) => ([
+    ["en", ""], ["hi", " Hindi"], ["hinglish", " Hinglish"],
+  ] as const).map(([language, languageLabel]) => ({
+    prompt_id, language, catalog_version: "guest-1",
+    display_text: `Cloud ${label}${languageLabel} consent prompt.`,
+  })));
+  return {
+    state: "ready", initialization_state: "ready", offline_asr_available: true,
+    privacy_closed: false, prompt_catalog_version: "guest-1", prompt_tests,
+    asr_observed_at: "2026-09-21T04:30:00Z", observed_at: "2026-09-21T04:31:00Z",
+    ...overrides,
+  };
+}
+
 const reachyStates = [
   "not_configured",
   "ready",
   "privacy_blocked",
   "unavailable",
   "degraded",
 ] as const;
 
 function truthfulReachyStatusFixtures() {
   return [
@@ -2629,20 +2648,76 @@ describe("owner console browser client", () => {
     };
     const client = createAdminApiClient({
       baseOrigin: "http://127.0.0.1:4173",
       fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, access, secondNonce)),
       initialSession: session(),
       signProof: async () => "proof.signature",
     });
     await expect(client.read("access")).resolves.toEqual(access);
   });
 
+  it("accepts only consistent offline initialization and privacy observations", async () => {
+    for (const initialization_state of ["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"]) {
+      for (const privacy_closed of [true, false, null]) {
+        const offline_asr_available = initialization_state === "ready" && privacy_closed !== null;
+        const state = offline_asr_available ? (privacy_closed ? "privacy_blocked" : "ready") : "unavailable";
+        const payload = offlineStatusFixture({initialization_state, privacy_closed, offline_asr_available, state});
+        const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173",
+          fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+          initialSession: session(), signProof: async () => "proof.signature"});
+        await expect(client.read("offline")).resolves.toEqual(payload);
+      }
+    }
+  });
+
+  it("rejects malformed offline observations, contradictory facts and legacy GETs", async () => {
+    const invalid: Record<string, unknown>[] = [];
+    for (const initialization_state of ["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"]) {
+      for (const privacy_closed of [true, false, null]) {
+        const available = initialization_state === "ready" && privacy_closed !== null;
+        const state = available ? (privacy_closed ? "privacy_blocked" : "ready") : "unavailable";
+        for (const wrong of ["ready", "privacy_blocked", "unavailable"].filter(value => value !== state)) {
+          invalid.push(offlineStatusFixture({initialization_state, privacy_closed, state: wrong, offline_asr_available: available}));
+        }
+        invalid.push(offlineStatusFixture({initialization_state, privacy_closed, state, offline_asr_available: !available}));
+      }
+    }
+    const canonical = offlineStatusFixture();
+    for (const key of Object.keys(canonical)) {
+      const missing = {...canonical}; Reflect.deleteProperty(missing, key); invalid.push(missing);
+    }
+    invalid.push(
+      offlineStatusFixture({privacy_closed: 0}), offlineStatusFixture({offline_asr_available: "true"}),
+      offlineStatusFixture({initialization_state: "initialized"}), offlineStatusFixture({state: "ok"}),
+      offlineStatusFixture({observed_at: "2026-09-21T04:29:59.999999Z"}),
+      offlineStatusFixture({asr_observed_at: "2026-09-21T04:31:00.000001Z"}),
+      offlineStatusFixture({observed_at: "2026-02-30T00:00:00Z"}),
+      offlineStatusFixture({observed_at: "2026-09-21T12:31:00+08:00"}),
+      offlineStatusFixture({asr_observed_at: "2026-09-21T04:30:00"}),
+      offlineStatusFixture({asr_observed_at: "garbage"}),
+      offlineStatusFixture({prompt_catalog_version: "guest-2"}),
+      offlineStatusFixture({prompt_tests: canonical.prompt_tests.slice(0, 1)}),
+      offlineStatusFixture({prompt_tests: [...canonical.prompt_tests].reverse()}),
+      offlineStatusFixture({prompt_tests: canonical.prompt_tests.map(item => ({...item, display_text: "Changed"}))}),
+      offlineStatusFixture({prompt_tests: canonical.prompt_tests.map(item => ({...item, private: "secret"}))}),
+      offlineStatusFixture({private: "secret"}), offlineStatusFixture({updated_at: canonical.observed_at}),
+      {state: "ready", offline_asr_available: true, prompt_catalog_version: "guest-1",
+        prompt_tests: canonical.prompt_tests, updated_at: canonical.observed_at},
+    );
+    for (const payload of invalid) {
+      const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+        initialSession: session(), signProof: async () => "proof.signature"});
+      await expect(client.read("offline")).rejects.toThrow("offline response is invalid");
+    }
+  });
+
   it("rejects illegal Reachy facts, non-UTC times, malformed registries, and legacy GET shapes", async () => {
     const invalidReachy: Record<string, unknown>[] = [];
     for (const truthful of truthfulReachyStatusFixtures()) {
       for (const state of reachyStates) {
         if (state !== truthful.state) invalidReachy.push({...truthful, state});
       }
     }
     invalidReachy.push(
       reachyStatusFixture({
         authenticated_session_available: null,

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index 4900563..2a4eed1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -1515,31 +1515,31 @@ paths:
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/offline:
     get:
       operationId: owner_get_offline
       x-tuntun-request-dto: Empty
-      x-tuntun-response-dto: OfflineCapabilityView
+      x-tuntun-response-dto: OwnerOfflineStatusView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       responses:
         '200':
-          description: OfflineCapabilityView
+          description: OwnerOfflineStatusView
           content:
             application/json:
               schema:
-                $ref: '#/components/schemas/tuntun_core.api.operational_dtos.OfflineCapabilityView'
+                $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView'
   /api/v1/offline/prompts/test:
     post:
       operationId: owner_post_offline_prompts_test
       x-tuntun-request-dto: OfflinePromptTestRequest
       x-tuntun-response-dto: AcceptedOperationView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       requestBody:
         required: true
@@ -23023,20 +23023,114 @@ components:
           title: Lan Https
           type: 'null'
         observed_at:
           $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerAccessStatusView/$defs/UtcDatetime'
       required:
       - access_mode
       - lan_https
       - observed_at
       title: OwnerAccessStatusView
       type: object
+    tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView:
+      $defs:
+        DisplayText:
+          maxLength: 256
+          minLength: 1
+          type: string
+        OfflineAsrInitializationState:
+          enum:
+          - not_configured
+          - unverified
+          - checking
+          - ready
+          - unavailable
+          - stale
+          - stopped
+          type: string
+        OfflinePromptOptionView:
+          additionalProperties: false
+          properties:
+            prompt_id:
+              enum:
+              - guest_cloud_stt
+              - guest_cloud_reasoning
+              - guest_cloud_tts
+              title: Prompt Id
+              type: string
+            language:
+              enum:
+              - en
+              - hi
+              - hinglish
+              title: Language
+              type: string
+            catalog_version:
+              const: guest-1
+              title: Catalog Version
+              type: string
+            display_text:
+              $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/DisplayText'
+          required:
+          - prompt_id
+          - language
+          - catalog_version
+          - display_text
+          title: OfflinePromptOptionView
+          type: object
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        state:
+          enum:
+          - ready
+          - privacy_blocked
+          - unavailable
+          title: State
+          type: string
+        initialization_state:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/OfflineAsrInitializationState'
+        offline_asr_available:
+          title: Offline Asr Available
+          type: boolean
+        privacy_closed:
+          anyOf:
+          - type: boolean
+          - type: 'null'
+          title: Privacy Closed
+        asr_observed_at:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/UtcDatetime'
+        observed_at:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/UtcDatetime'
+        prompt_catalog_version:
+          const: guest-1
+          title: Prompt Catalog Version
+          type: string
+        prompt_tests:
+          items:
+            $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/OfflinePromptOptionView'
+          maxItems: 9
+          minItems: 9
+          title: Prompt Tests
+          type: array
+      required:
+      - state
+      - initialization_state
+      - offline_asr_available
+      - privacy_closed
+      - asr_observed_at
+      - observed_at
+      - prompt_catalog_version
+      - prompt_tests
+      title: OwnerOfflineStatusView
+      type: object
     tuntun_core.api.operational_read_dtos.OwnerReachyStatusView:
       $defs:
         DisplayText:
           maxLength: 256
           minLength: 1
           type: string
         ReachyGestureId:
           const: nod
           type: string
         ReachyGestureOptionView:

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index b22893a..977bd3d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -12563,20 +12563,68 @@ export interface components {
              */
             access_mode: "loopback";
             /** Lan Https */
             lan_https: null;
             observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerAccessStatusView"]["$defs"]["UtcDatetime"];
             $defs: {
                 /** Format: date-time */
                 UtcDatetime: string;
             };
         };
+        /** OwnerOfflineStatusView */
+        "tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView": {
+            /**
+             * State
+             * @enum {string}
+             */
+            state: "ready" | "privacy_blocked" | "unavailable";
+            initialization_state: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["OfflineAsrInitializationState"];
+            /** Offline Asr Available */
+            offline_asr_available: boolean;
+            /** Privacy Closed */
+            privacy_closed: boolean | null;
+            asr_observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["UtcDatetime"];
+            observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["UtcDatetime"];
+            /**
+             * Prompt Catalog Version
+             * @constant
+             */
+            prompt_catalog_version: "guest-1";
+            /** Prompt Tests */
+            prompt_tests: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["OfflinePromptOptionView"][];
+            $defs: {
+                DisplayText: string;
+                /** @enum {string} */
+                OfflineAsrInitializationState: "not_configured" | "unverified" | "checking" | "ready" | "unavailable" | "stale" | "stopped";
+                /** OfflinePromptOptionView */
+                OfflinePromptOptionView: {
+                    /**
+                     * Prompt Id
+                     * @enum {string}
+                     */
+                    prompt_id: "guest_cloud_stt" | "guest_cloud_reasoning" | "guest_cloud_tts";
+                    /**
+                     * Language
+                     * @enum {string}
+                     */
+                    language: "en" | "hi" | "hinglish";
+                    /**
+                     * Catalog Version
+                     * @constant
+                     */
+                    catalog_version: "guest-1";
+                    display_text: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["DisplayText"];
+                };
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
         /** OwnerReachyStatusView */
         "tuntun_core.api.operational_read_dtos.OwnerReachyStatusView": {
             state: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["ReachyState"];
             /** Transport Configured */
             transport_configured: boolean;
             /** Transport Ready */
             transport_ready: boolean | null;
             /** Authenticated Session Available */
             authenticated_session_available: boolean | null;
             /** Privacy Closed */
@@ -18284,27 +18332,27 @@ export interface operations {
     };
     owner_get_offline: {
         parameters: {
             query?: never;
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
-            /** @description OfflineCapabilityView */
+            /** @description OwnerOfflineStatusView */
             200: {
                 headers: {
                     [name: string]: unknown;
                 };
                 content: {
-                    "application/json": components["schemas"]["tuntun_core.api.operational_dtos.OfflineCapabilityView"];
+                    "application/json": components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"];
                 };
             };
         };
     };
     owner_post_offline_prompts_test: {
         parameters: {
             query?: never;
             header: {
                 "Idempotency-Key": string;
             };

## apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py
index e69de29..a129c70 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py
@@ -0,0 +1,35 @@
+"""Exact process-owned sources for authenticated owner offline status reads."""
+
+from __future__ import annotations
+
+from dataclasses import dataclass
+
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+
+@dataclass(frozen=True, slots=True, repr=False)
+class OwnerOfflineReadSources:
+    boundary: OwnerApiBoundaryConfig
+    lifecycle: OfflineAsrStatusLifecycle
+    privacy_authority: PrivacyAuthorityStore | None
+
+    def __post_init__(self) -> None:
+        if (
+            type(self.boundary) is not OwnerApiBoundaryConfig
+            or self.boundary.access_mode != "loopback"
+            or type(self.lifecycle) is not OfflineAsrStatusLifecycle
+            or (
+                self.privacy_authority is not None
+                and type(self.privacy_authority) is not PrivacyAuthorityStore
+            )
+        ):
+            raise TypeError("owner offline read sources require exact composition")
+        self.boundary.__post_init__()
+
+    def __repr__(self) -> str:
+        return "OwnerOfflineReadSources()"
+
+
+__all__ = ["OwnerOfflineReadSources"]

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index 8783fe2..30b791d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -116,20 +116,21 @@ from tuntun_core.bootstrap.lifecycle import (
     PrivacyPostResponseLifecycle,
     ProductionReachyLifecycle,
     StartupTurnRecovery,
     start_identity_runtime,
 )
 from tuntun_core.bootstrap.local_presence import build_local_presence_service
 from tuntun_core.bootstrap.operational_views import (
     OperationalViews,
     build_production_operational_views,
 )
+from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
 from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
 from tuntun_core.bootstrap.timers import (
     FixedPromptPlayerPort,
     TimerRuntime,
     TimerRuntimeSupervisor,
     build_sqlcipher_timer_runtime,
     install_timer_action_provider,
@@ -147,20 +148,21 @@ from tuntun_core.offline.actions import (
     OfflineTurnRequestContextFactory,
     SqlLiveConsentChallengeSource,
 )
 from tuntun_core.offline.confirmation import OfflineConfirmationAdapter
 from tuntun_core.offline.local_asr import (
     LocalAsrDecoder,
     LocalAsrRecognizer,
     ModelRegistryPort,
     VoskZipLocalAsrDecoder,
 )
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
 from tuntun_core.services.actions.parameter_binding import (
     ActionBindingVerifier,
     ActionParameterBindingVerifier,
 )
 from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
 from tuntun_core.services.auth.local import (
     ActionAuthoritySubjectRevocationHandler,
     LocalAuthenticationService,
 )
 from tuntun_core.services.auth.prepared_expiry import (
@@ -2043,20 +2045,21 @@ class ProductionContainer:
         "reachy_stop_loop",
         "reachy_wss_server",
         "reachy_transport_lifecycle",
         "task1_identity",
         "identity_lifecycle",
         "privacy_post_response",
         "controlled_search",
         "action_memory",
         "timer_runtime",
         "timer_lifecycle",
+        "offline_asr_lifecycle",
         "operational_views",
         "resilience",
         "readiness_dependencies",
         "simulated_guest_app",
         "_provider_secret_provider",
         "_runtime_provider_identities",
         "_owner_provider_budget_read_sources",
         "_start_claimed",
         "_stop_requested",
     )
@@ -2112,20 +2115,21 @@ class ProductionContainer:
         self.reachy_stop_loop = reachy_stop_loop
         self.reachy_wss_server = reachy_wss_server
         self.reachy_transport_lifecycle = reachy_transport_lifecycle
         self.task1_identity = task1_identity
         self.identity_lifecycle = identity_lifecycle
         self.privacy_post_response = privacy_post_response
         self.controlled_search = controlled_search
         self.action_memory = action_memory
         self.timer_runtime = timer_runtime
         self.timer_lifecycle = timer_lifecycle
+        self.offline_asr_lifecycle = OfflineAsrStatusLifecycle(core.clock)
         self.operational_views = operational_views
         self._provider_secret_provider: SecretProvider | None = None
         self._runtime_provider_identities: RuntimeProviderIdentityReader | None = None
         self._owner_provider_budget_read_sources: OwnerProviderBudgetReadSources | None = None
         self._start_claimed = False
         self._stop_requested = False
         core_resilience = getattr(core, "resilience", None)
         if (
             resilience is not None
             and core_resilience is not None
@@ -2195,20 +2199,34 @@ class ProductionContainer:
         )
         if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
             raise TypeError("production owner privacy authority must be exact")
         return OwnerReachyAccessReadSources(
             boundary=boundary,
             supervisor=self.reachy_transport_supervisor,
             current_session=self.current_reachy_session,
             privacy_authority=privacy_authority,
         )
 
+    def owner_offline_read_sources(
+        self, boundary: OwnerApiBoundaryConfig
+    ) -> OwnerOfflineReadSources:
+        privacy_authority = (
+            None if self.privacy_post_response is None else self.privacy_post_response.authority
+        )
+        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
+            raise TypeError("production owner privacy authority must be exact")
+        return OwnerOfflineReadSources(
+            boundary=boundary,
+            lifecycle=self.offline_asr_lifecycle,
+            privacy_authority=privacy_authority,
+        )
+
     @classmethod
     def build(
         cls,
         *,
         reachy: Any,
         sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
         timer_prompt_player: FixedPromptPlayerPort,
         task1_identity_key_provider: Task1IdentityKeyProviderPort,
         clock: ClockPort,
         price_catalog: PriceCatalog,
@@ -2978,20 +2996,21 @@ class ProductionContainer:
 
     async def start(self) -> None:
         # The process lease and shared storage belong to one lifetime startup.
         # Reject duplicate/concurrent calls before they can enter owned cleanup.
         if self._start_claimed or self._stop_requested:
             raise RuntimeError("production_container_already_started")
         self._start_claimed = True
         identity_started = False
         privacy_started = False
         timer_started = False
+        offline_asr_start_attempted = False
         foundation_started = False
         if self.identity_lifecycle is not None:
             try:
                 await self.identity_lifecycle.start()
             except BaseException:
                 # No later runtime has started or accepted traffic. A concurrent
                 # stop owns lease release and deferred shared-storage finalization.
                 if not self._stop_requested:
                     self.core_process_lease.release_after_shutdown()
                 raise
@@ -3002,21 +3021,31 @@ class ProductionContainer:
                 foundation_started = True
             else:
                 await self.budget_lifecycle.start()
                 foundation_started = True
             if self.privacy_post_response is not None:
                 await self.privacy_post_response.lifecycle.start()
                 privacy_started = True
             if self.timer_lifecycle is not None:
                 await self.timer_lifecycle.start()
                 timer_started = True
+            offline_asr_start_attempted = True
+            await self.offline_asr_lifecycle.start()
         except BaseException as error:
+            if offline_asr_start_attempted:
+                try:
+                    await self.offline_asr_lifecycle.stop()
+                except BaseException as cleanup_error:
+                    error.add_note(
+                        "offline ASR cleanup after production start failure raised "
+                        f"{type(cleanup_error).__name__}: {cleanup_error}"
+                    )
             if timer_started and self.timer_lifecycle is not None:
                 try:
                     await self.timer_lifecycle.stop()
                 except BaseException as cleanup_error:
                     error.add_note(
                         "timer runtime cleanup after production start failure raised "
                         f"{type(cleanup_error).__name__}: {cleanup_error}"
                     )
             if privacy_started and self.privacy_post_response is not None:
                 try:
@@ -3050,25 +3079,30 @@ class ProductionContainer:
                     error.add_note(
                         "identity cleanup after production start failure raised "
                         f"{type(cleanup_error).__name__}: {cleanup_error}"
                     )
             raise
 
     async def stop(self) -> None:
         # A concurrent start must leave the lease to the foundation stop gate.
         self._stop_requested = True
         primary: BaseException | None = None
+        try:
+            await self.offline_asr_lifecycle.stop()
+        except BaseException as error:
+            primary = error
         if self.timer_lifecycle is not None:
             try:
                 await self.timer_lifecycle.stop()
             except BaseException as error:
-                primary = error
+                if primary is None:
+                    primary = error
         if self.privacy_post_response is not None:
             try:
                 await self.privacy_post_response.lifecycle.stop()
             except BaseException as error:
                 if primary is None:
                     primary = error
         if self.reachy_transport_lifecycle is not None:
             try:
                 await self.reachy_transport_lifecycle.stop()
             except BaseException as error:
@@ -3334,20 +3368,21 @@ class ProductionContainer:
             coordinator=self.turn_coordinator,
             session_manager=self.session_manager,
             household_id=household_id,
             device_id=device_id,
             loopback_host=loopback_host,
             readiness_dependencies=self.readiness_dependencies,
             route_ids=route_ids,
             duplicate_route_ids=duplicate_route_ids,
             listener_bindings=_LOOPBACK_LISTENER_BINDINGS,
         )
+        self.offline_asr_lifecycle.bind(offline_recognizer)
         self.simulated_guest_app = installed
         return installed
 
 
 def production_installed_phase1_application(
     layout: object,
     settings: object,
     status: object,
 ) -> FastAPI:
     """Build the installed Phase 1 ASGI application used by the macOS runtime."""

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index 2b742a0..7baf8aa 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -3,64 +3,74 @@ from __future__ import annotations
 from typing import Never
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
 from tuntun_core.adapters.sqlcipher.owner_consent_views import SqlOwnerConsentReader
 from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
+from tuntun_core.adapters.sqlcipher.owner_offline_views import OwnerOfflineReader
 from tuntun_core.adapters.sqlcipher.owner_provider_budget_views import (
     SqlOwnerProviderBudgetReader,
 )
 from tuntun_core.adapters.sqlcipher.owner_reachy_access_views import OwnerReachyAccessReader
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
+from .owner_offline_sources import OwnerOfflineReadSources
 from .owner_provider_budget_sources import OwnerProviderBudgetReadSources
 from .owner_reachy_access_sources import OwnerReachyAccessReadSources
 
 
 def build_owner_read_ports(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     auth: OwnerAuthPorts,
     memory_queries: LocalMemoryQueryService,
     action_proposals: ActionProposalService,
     consents: ConsentService,
     provider_budget_read_sources: OwnerProviderBudgetReadSources,
     reachy_access_read_sources: OwnerReachyAccessReadSources,
+    offline_read_sources: OwnerOfflineReadSources,
 ) -> OwnerReadPorts:
     """Compose bounded owner reads over the installed auth and identity runtime."""
 
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or not callable(getattr(clock, "now", None))
         or type(keys) is not Task1IdentityKeyBundle
         or type(auth) is not OwnerAuthPorts
         or type(memory_queries) is not LocalMemoryQueryService
         or type(action_proposals) is not ActionProposalService
         or type(consents) is not ConsentService
         or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
         or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
+        or type(offline_read_sources) is not OwnerOfflineReadSources
     ):
         raise TypeError("owner read composition is incomplete")
+    if (
+        offline_read_sources.boundary is not reachy_access_read_sources.boundary
+        or offline_read_sources.privacy_authority
+        is not reachy_access_read_sources.privacy_authority
+    ):
+        raise TypeError("owner read source composition mismatch")
     service = auth.sessions
     if type(service) is not ProductionOwnerPasskeyAuthService or any(
         slot is not service
         for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
@@ -99,38 +109,45 @@ def build_owner_read_ports(
         sources=provider_budget_read_sources,
     )
 
     reachy_access_reader = OwnerReachyAccessReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         authority=service,
         sources=reachy_access_read_sources,
     )
+    offline_reader = OwnerOfflineReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        authority=service,
+        sources=offline_read_sources,
+    )
 
     async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
         if type(context) is not OwnerRequestContext or (
             context.principal.household_id != household_id
         ):
             raise PermissionError("owner_read_household_mismatch")
         return await service.passkeys(context)
 
     async def unavailable(*args: object) -> Never:
         del args
         raise PermissionError("owner_read_source_unavailable")
 
     return OwnerReadPorts(
         overview_reader=unavailable,
         provider_list_reader=provider_budget_reader.providers,
         budget_reader=provider_budget_reader.budget,
         reachy_reader=reachy_access_reader.reachy,
-        offline_capability_reader=unavailable,
+        offline_capability_reader=offline_reader.offline,
         privacy_reader=unavailable,
         access_config_reader=reachy_access_reader.access,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
         consent_list_reader=consent_reader.consents,
         enrollment_reader=metadata.enrollment,
         memory_reader=memories.memory,
         backup_list_reader=backups.backups,
         profile_list_reader=metadata.profiles,
         memory_list_reader=memories.memories,

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 34611f4..6c24548 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -16,20 +16,21 @@ from tuntun_core.api.mutations import MutationCoordinator
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.api.profile_action_mapper import ProfileLifecycleActionMapper
 from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
 from tuntun_core.api.profile_results import OwnerProfileExportResults
 from tuntun_core.bootstrap.action_memory import (
     ActionMemoryRuntime,
     UuidFactory,
     require_lifecycle_external_action_provider_ready,
 )
+from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
 from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
 from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
 from tuntun_core.services.actions.executor import ActionMutationCoordinatorPort
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import (
     ProductionOwnerPasskeyAuthService,
     build_production_owner_auth_ports,
@@ -72,40 +73,48 @@ def build_owner_profile_mutation_runtime(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     action_memory: ActionMemoryRuntime,
     authentication: LocalAuthenticationService,
     relying_party: WebAuthnRelyingParty,
     provider_budget_read_sources: OwnerProviderBudgetReadSources,
     reachy_access_read_sources: OwnerReachyAccessReadSources,
+    offline_read_sources: OwnerOfflineReadSources,
 ) -> OwnerProfileMutationRuntime:
     """Compose the existing authenticated action path; never accept an AuthContext.
 
     The caller supplies the already-installed action/lifecycle and identity runtime.
     This builder performs no provider, Keychain, listener, or hardware operations.
     Auth ports and mutation revalidation share one production WebAuthn service;
     issued grants use the same key material as the identity/action runtime.
     """
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or type(keys) is not Task1IdentityKeyBundle
         or type(action_memory) is not ActionMemoryRuntime
         or type(action_memory.child_memory_consents) is not ConsentService
         or type(authentication) is not LocalAuthenticationService
         or type(relying_party) is not WebAuthnRelyingParty
         or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
         or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
+        or type(offline_read_sources) is not OwnerOfflineReadSources
     ):
         raise TypeError("owner profile composition is incomplete")
+    if (
+        offline_read_sources.boundary is not reachy_access_read_sources.boundary
+        or offline_read_sources.privacy_authority
+        is not reachy_access_read_sources.privacy_authority
+    ):
+        raise TypeError("owner profile read source composition mismatch")
     require_lifecycle_external_action_provider_ready(action_memory.action_provider_registry)
     ports = build_production_owner_auth_ports(
         uow_factory=async_uow_factory,
         clock=clock,
         relying_party=relying_party,
         local_authentication=authentication,
         binding_root=keys.action_parameters.root_key,
         binding_key_id=keys.action_parameters.key_id,
     )
     if (
@@ -117,20 +126,21 @@ def build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
         memory_queries=action_memory.memory_queries,
         action_proposals=action_memory.action_proposals,
         consents=action_memory.child_memory_consents,
         provider_budget_read_sources=provider_budget_read_sources,
         reachy_access_read_sources=reachy_access_read_sources,
+        offline_read_sources=offline_read_sources,
     )
     authority = _HouseholdOwnerAuthority(household_id, ports.sessions)
     ids = UuidFactory()
     profiles_mapper = ProfileLifecycleActionMapper(
         authority=authority,
         profile_crypto=ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
         commitments=action_memory.action_parameter_commitments,
         provenance=action_memory.action_provenance,
         sources=action_memory.local_action_sources,
         clock=clock,

## tests/unit/api/test_owner_offline_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_offline_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_offline_sources.py
index e69de29..d26ea39 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_offline_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_offline_sources.py
@@ -0,0 +1,129 @@
+from __future__ import annotations
+
+import importlib
+import importlib.util
+from dataclasses import FrozenInstanceError, replace
+from datetime import UTC, datetime
+from typing import Any
+from uuid import uuid4
+
+import pytest
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.bootstrap.container import (
+    PrivacyPostResponseProductionRuntime,
+    ProductionContainer,
+)
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+MODULE = "tuntun_core.bootstrap.owner_offline_sources"
+
+
+class Clock:
+    def now(self) -> datetime:
+        return datetime(2026, 9, 21, tzinfo=UTC)
+
+    def monotonic(self) -> float:
+        return 1.0
+
+
+def boundary() -> OwnerApiBoundaryConfig:
+    return OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+
+
+def sources(**overrides: Any) -> Any:
+    assert importlib.util.find_spec(MODULE) is not None, "real owner offline sources required"
+    values = {
+        "boundary": boundary(),
+        "lifecycle": OfflineAsrStatusLifecycle(Clock()),
+        "privacy_authority": PrivacyAuthorityStore(uuid4()),
+    }
+    values.update(overrides)
+    return importlib.import_module(MODULE).OwnerOfflineReadSources(**values)
+
+
+def test_sources_preserve_exact_references_are_frozen_and_redacted() -> None:
+    config = boundary()
+    lifecycle = OfflineAsrStatusLifecycle(Clock())
+    privacy = PrivacyAuthorityStore(uuid4())
+    result = sources(boundary=config, lifecycle=lifecycle, privacy_authority=privacy)
+    assert result.boundary is config
+    assert result.lifecycle is lifecycle
+    assert result.privacy_authority is privacy
+    assert repr(result) == "OwnerOfflineReadSources()"
+    with pytest.raises(FrozenInstanceError):
+        result.lifecycle = None
+
+
+def test_only_privacy_can_be_explicitly_absent() -> None:
+    assert sources(privacy_authority=None).privacy_authority is None
+    with pytest.raises(TypeError):
+        sources(lifecycle=None)
+    with pytest.raises(TypeError):
+        sources(boundary=None)
+
+
+@pytest.mark.parametrize("field", ["boundary", "lifecycle", "privacy_authority"])
+def test_sources_reject_wrong_concrete_types(field: str) -> None:
+    with pytest.raises(TypeError):
+        sources(**{field: object()})
+
+
+def test_sources_reject_subclasses() -> None:
+    class AlternateLifecycle(OfflineAsrStatusLifecycle):
+        pass
+
+    with pytest.raises(TypeError):
+        sources(lifecycle=AlternateLifecycle(Clock()))
+    assert replace(sources(), privacy_authority=None).privacy_authority is None
+
+
+def test_sources_reject_lan_and_tampered_boundaries() -> None:
+    lan = OwnerApiBoundaryConfig(
+        access_mode="lan_https",
+        allowed_host="tuntun.home.arpa:8443",
+        allowed_origin="https://tuntun.home.arpa:8443",
+    )
+    with pytest.raises((TypeError, ValueError)):
+        sources(boundary=lan)
+    invalid = boundary()
+    object.__setattr__(invalid, "allowed_origin", "https://elsewhere.invalid")
+    with pytest.raises((TypeError, ValueError)):
+        sources(boundary=invalid)
+
+
+@pytest.mark.parametrize("with_privacy", [False, True])
+def test_container_factory_uses_owned_sources_without_observation_or_work(
+    monkeypatch: pytest.MonkeyPatch, with_privacy: bool
+) -> None:
+    # Only the no-I/O factory seam is isolated here. Real construction, startup,
+    # successful installation and shutdown are integration requirements.
+    container = object.__new__(ProductionContainer)
+    lifecycle = OfflineAsrStatusLifecycle(Clock())
+    container.offline_asr_lifecycle = lifecycle
+    config = boundary()
+    privacy = PrivacyAuthorityStore(uuid4()) if with_privacy else None
+    runtime = None
+    if with_privacy:
+        runtime = object.__new__(PrivacyPostResponseProductionRuntime)
+        object.__setattr__(runtime, "authority", privacy)
+    container.privacy_post_response = runtime
+
+    def forbidden(*args: object, **kwargs: object) -> Any:
+        raise AssertionError("source composition must not observe or start work")
+
+    for name in ("snapshot", "bind", "start", "stop"):
+        monkeypatch.setattr(OfflineAsrStatusLifecycle, name, forbidden)
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden)
+    result = container.owner_offline_read_sources(config)
+    assert result.boundary is config
+    assert result.lifecycle is lifecycle
+    assert result.privacy_authority is privacy
+    if runtime is not None:
+        object.__setattr__(runtime, "authority", object())
+        with pytest.raises(TypeError):
+            container.owner_offline_read_sources(config)

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 189dbab..3400850 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -31,20 +31,21 @@ from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthS
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
     Task1IdentityKeyMaterial,
 )
 from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 from tuntun_core.services.providers.review import RuntimeProviderIdentity
 
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 _NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
 
 
 class _Clock:
     def now(self) -> datetime:
         return _NOW
 
     def monotonic(self) -> float:
@@ -129,39 +130,47 @@ class _RuntimeIdentities:
 
 def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
     return OwnerProviderBudgetReadSources(
         provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
         price_catalog=PriceCatalog(prices=(), fx=None),
         runtime_identities=_RuntimeIdentities(),
         activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
     )
 
 
+def _matching_offline_sources(reachy_access_sources: Any) -> Any:
+    return _offline_sources(
+        boundary=reachy_access_sources.boundary,
+        privacy_authority=reachy_access_sources.privacy_authority,
+    )
+
+
 def test_owner_profile_runtime_requires_real_read_bundle() -> None:
     runtime_fields = {field.name: field for field in fields(OwnerProfileMutationRuntime)}
 
     assert "reads" in runtime_fields
     assert runtime_fields["reads"].default is MISSING
     assert runtime_fields["reads"].default_factory is MISSING
 
 
 def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     provider_budget_sources = _provider_budget_sources()
     reachy_access_sources = _reachy_access_sources()
+    offline_read_sources = _matching_offline_sources(reachy_access_sources)
     reads = object.__new__(OwnerReadPorts)
     action_memory = object.__new__(ActionMemoryRuntime)
     child_memory_consents = _consents()
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     for name in (
         "action_provider_registry",
         "action_results",
         "action_provenance",
         "local_action_sources",
@@ -224,34 +233,52 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
         owner_mutations.build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=action_memory,
             authentication=authentication,
             relying_party=relying_party,
             provider_budget_read_sources=provider_budget_sources,
             reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
         )
     assert read_calls == []
     object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
 
+    split_sources = _reachy_access_sources()
+    with pytest.raises(TypeError, match="owner profile read source composition mismatch"):
+        owner_mutations.build_owner_profile_mutation_runtime(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            action_memory=action_memory,
+            authentication=authentication,
+            relying_party=relying_party,
+            provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_matching_offline_sources(split_sources),
+        )
+    assert read_calls == []
+
     runtime = owner_mutations.build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
         provider_budget_read_sources=provider_budget_sources,
         reachy_access_read_sources=reachy_access_sources,
+        offline_read_sources=offline_read_sources,
     )
 
     assert runtime.auth is auth
     assert runtime.auth.login is service
     assert runtime.auth.loopback_proofs is service
     assert runtime.auth.sessions is service
     assert runtime.auth.step_up is service
     assert runtime.auth.credentials is service
     assert runtime.reads is reads
     assert runtime.memory_approvals is locator
@@ -260,20 +287,21 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
         "consents": child_memory_consents,
         "provider_budget_read_sources": provider_budget_sources,
         "reachy_access_read_sources": reachy_access_sources,
+        "offline_read_sources": offline_read_sources,
     }
     assert len(locator_calls) == 1
     assert locator_calls[0]["consents"] is child_memory_consents
 
 
 @pytest.mark.asyncio
 async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
@@ -282,26 +310,28 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     keys = _keys()
     clock = _Clock()
     passkey_calls: list[OwnerRequestContext] = []
     service = _service_with_passkey_spy(passkey_calls)
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
     provider_budget_sources = _provider_budget_sources()
     reachy_access_sources = _reachy_access_sources()
+    offline_read_sources = _matching_offline_sources(reachy_access_sources)
     metadata_captured: dict[str, object] = {}
     backup_captured: dict[str, object] = {}
     memory_captured: dict[str, object] = {}
     consent_captured: dict[str, object] = {}
     provider_budget_captured: dict[str, object] = {}
     reachy_access_captured: dict[str, object] = {}
+    offline_captured: dict[str, object] = {}
     backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
@@ -352,37 +382,46 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     class _ReachyAccess:
         def __init__(self, **dependencies: object) -> None:
             reachy_access_captured.update(dependencies)
 
         async def reachy(self, context: OwnerRequestContext) -> object:
             return ("reachy", context)
 
         async def access(self, context: OwnerRequestContext) -> object:
             return ("access", context)
 
+    class _Offline:
+        def __init__(self, **dependencies: object) -> None:
+            offline_captured.update(dependencies)
+
+        async def offline(self, context: OwnerRequestContext) -> object:
+            return ("offline", context)
+
     monkeypatch.setattr(module, "OwnerReachyAccessReader", _ReachyAccess, raising=False)
+    monkeypatch.setattr(module, "OwnerOfflineReader", _Offline, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMemoryReader", _Memories, raising=False)
     monkeypatch.setattr(module, "SqlOwnerConsentReader", _Consents, raising=False)
     monkeypatch.setattr(module, "SqlOwnerProviderBudgetReader", _ProviderBudget, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
         memory_queries=memory_queries,
         action_proposals=action_proposals,
         consents=consents,
         provider_budget_read_sources=provider_budget_sources,
         reachy_access_read_sources=reachy_access_sources,
+        offline_read_sources=offline_read_sources,
     )
 
     assert type(reads) is OwnerReadPorts
     expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
@@ -408,48 +447,55 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
         "sources": provider_budget_sources,
     }
     assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
     assert reachy_access_captured == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "authority": service,
         "sources": reachy_access_sources,
     }
+    assert offline_captured == {
+        "household_id": household_id,
+        "async_uow_factory": factory,
+        "clock": clock,
+        "authority": service,
+        "sources": offline_read_sources,
+    }
     assert reads.bound_boundary is reachy_access_sources.boundary
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
     filters = BackupFilter()
     assert await reads.backups(context, filters) == (context, filters, backup_result)
     profile_id = uuid4()
     assert await reads.consents(context, profile_id) == (context, profile_id)
     assert await reads.providers(context) == ("providers", context)
     assert await reads.budget(context) == ("budget", context)
     assert await reads.reachy(context) == ("reachy", context)
     assert await reads.access(context) == ("access", context)
+    assert await reads.offline(context) == ("offline", context)
 
     wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
     with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
         await reads.passkeys(wrong_context)
     assert passkey_calls == [context]
 
     unsupported_calls = (
         (reads.overview_reader, (context,)),
-        (reads.offline_capability_reader, (context,)),
         (reads.privacy_reader, (context,)),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 7
+    assert len(unsupported_calls) == 6
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(
@@ -470,32 +516,34 @@ def test_owner_read_builder_rejects_incomplete_authority_before_source(
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
     provider_budget_sources = _provider_budget_sources()
+    reachy_access_sources = _reachy_access_sources()
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=replacement,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_matching_offline_sources(reachy_access_sources),
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_rejects_split_authority_before_source(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     service = _service_with_passkey_spy([])
     other = _service_with_passkey_spy([])
@@ -503,116 +551,180 @@ def test_owner_read_builder_rejects_split_authority_before_source(
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
     provider_budget_sources = _provider_budget_sources()
+    reachy_access_sources = _reachy_access_sources()
     split = OwnerAuthPorts(
         login=service,
         loopback_proofs=service,
         sessions=service,
         step_up=other,
         credentials=service,
     )
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=split,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_matching_offline_sources(reachy_access_sources),
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
     module = _composition_module()
     parameters = inspect.signature(module.build_owner_read_ports).parameters
     for name in (
         "memory_queries",
         "action_proposals",
         "consents",
         "provider_budget_read_sources",
         "reachy_access_read_sources",
+        "offline_read_sources",
     ):
         assert name in parameters
         assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
         assert parameters[name].default is inspect.Parameter.empty
 
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
     provider_budget_sources = _provider_budget_sources()
+    reachy_access_sources = _reachy_access_sources()
+    offline_read_sources = _matching_offline_sources(reachy_access_sources)
     with pytest.raises(TypeError):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=cast(Any, object()),
             action_proposals=action_proposals,
             consents=consents,
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=cast(Any, object()),
             consents=consents,
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=cast(Any, object()),
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
             provider_budget_read_sources=cast(Any, object()),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
+        )
+    with pytest.raises(TypeError, match="owner read composition is incomplete"):
+        module.build_owner_read_ports(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=_Clock(),
+            keys=keys,
+            auth=auth,
+            memory_queries=memory_queries,
+            action_proposals=action_proposals,
+            consents=consents,
+            provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=cast(Any, object()),
         )
+
+
+@pytest.mark.parametrize("mismatch", ["boundary", "privacy"])
+def test_owner_read_builder_rejects_split_read_sources_before_construction(
+    mismatch: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    module = _composition_module()
+    source_calls: list[object] = []
+
+    class _Metadata:
+        def __init__(self, **dependencies: object) -> None:
+            source_calls.append(dependencies)
+
+    monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
+    reachy_access_sources = _reachy_access_sources()
+    other = _reachy_access_sources()
+    offline_read_sources = _offline_sources(
+        boundary=(other.boundary if mismatch == "boundary" else reachy_access_sources.boundary),
+        privacy_authority=(
+            other.privacy_authority
+            if mismatch == "privacy"
+            else reachy_access_sources.privacy_authority
+        ),
+    )
+    service = _service_with_passkey_spy([])
+    with pytest.raises(TypeError, match="owner read source composition mismatch"):
+        module.build_owner_read_ports(
+            household_id=uuid4(),
+            async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
+            clock=_Clock(),
+            keys=_keys(),
+            auth=_auth(service),
+            memory_queries=object.__new__(LocalMemoryQueryService),
+            action_proposals=object.__new__(ActionProposalService),
+            consents=_consents(),
+            provider_budget_read_sources=_provider_budget_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
+        )
+    assert source_calls == []

## tests/unit/api/test_owner_profile_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_profile_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
index 46e4190..e924904 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_profile_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
@@ -18,39 +18,49 @@ def test_owner_profile_composition_requires_provider_budget_sources_keyword() ->
 
 
 def test_owner_profile_composition_requires_reachy_access_sources_keyword() -> None:
     parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
         "reachy_access_read_sources"
     ]
     assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
     assert parameter.default is inspect.Parameter.empty
 
 
+def test_owner_profile_composition_requires_offline_sources_keyword() -> None:
+    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
+        "offline_read_sources"
+    ]
+    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
+    assert parameter.default is inspect.Parameter.empty
+
+
 @pytest.mark.parametrize("bad_household", [None, "household", 1])
 def test_owner_profile_composition_requires_exact_household(bad_household):
     with pytest.raises(TypeError, match="owner profile composition"):
         build_owner_profile_mutation_runtime(
             household_id=bad_household,
             async_uow_factory=SimpleNamespace(),
             clock=SimpleNamespace(),
             keys=SimpleNamespace(),
             action_memory=SimpleNamespace(),
             authentication=SimpleNamespace(),
             relying_party=SimpleNamespace(),
             provider_budget_read_sources=SimpleNamespace(),
             reachy_access_read_sources=SimpleNamespace(),
+            offline_read_sources=SimpleNamespace(),
         )
 
 
 def test_owner_profile_composition_rejects_incomplete_runtime():
     with pytest.raises(TypeError, match="owner profile composition"):
         build_owner_profile_mutation_runtime(
             household_id=uuid4(),
             async_uow_factory=SimpleNamespace(),
             clock=SimpleNamespace(),
             keys=SimpleNamespace(),
             action_memory=SimpleNamespace(),
             authentication=SimpleNamespace(),
             relying_party=SimpleNamespace(),
             provider_budget_read_sources=SimpleNamespace(),
             reachy_access_read_sources=SimpleNamespace(),
+            offline_read_sources=SimpleNamespace(),
         )

## tests/integration/api/test_guest_bootstrap.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/api/test_guest_bootstrap.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_guest_bootstrap.py
index 582546b..aa583a2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/api/test_guest_bootstrap.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_guest_bootstrap.py
@@ -1,31 +1,33 @@
 from __future__ import annotations
 
 from dataclasses import dataclass, replace
 from datetime import UTC, datetime
 from pathlib import Path
-from typing import cast
+from types import SimpleNamespace
+from typing import Any, cast
 from uuid import UUID, uuid4
 
 import httpx
 import pytest
 import tuntun_core.bootstrap.container as container_module
 from fastapi.routing import APIRoute
 from tuntun_contracts.budget import BudgetReconciliationRequest
 from tuntun_contracts.identity import IdentityDecision, IdentityStatus, PersonaProjection
 from tuntun_contracts.ports import TurnInput, TurnOutput
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_contracts.search import CitationInspection
 from tuntun_core.api.app import create_app
 from tuntun_core.api.dependencies import SimulatedGuestAppDependencies
 from tuntun_core.bootstrap.container import ControlledSearchProductionRuntime, ProductionContainer
 from tuntun_core.config.paths import ApplicationPaths
+from tuntun_core.offline.local_asr import LocalAsrRecognizer
 from tuntun_core.services.personalized_turn_context import ProviderTurnContext, TranscribedTurn
 from tuntun_core.services.providers.attempts import TransientProviderError
 from tuntun_core.services.providers.search_capability_probe import SearchAdapterRegistry
 from tuntun_core.services.resilience import build_production_resilience_runtime
 from tuntun_core.services.search.active_tasks import SearchFirstPassTaskCanceller
 from tuntun_core.services.search.provider_execution import SearchProviderExecutionAuthority
 from tuntun_core.services.search.route_authorization import (
     SearchActiveTaskRegistry,
     SearchRouteTurnLifecycle,
 )
@@ -511,20 +513,28 @@ class _Lifecycle:
         self.startup_recovery = startup_recovery
         self.ready = True
         self.calls = 0
 
     def require_ready(self) -> None:
         self.calls += 1
         if not self.ready:
             raise RuntimeError("private lifecycle detail")
 
 
+class _OwnedLifecycle(_Lifecycle):
+    async def start(self) -> None:
+        return None
+
+    async def stop(self) -> None:
+        return None
+
+
 class _ControlledSearch:
     async def decide(self, turn_id: UUID, context: ProviderTurnContext) -> object:
         del turn_id, context
         raise AssertionError("not exercised in production citation-route wiring test")
 
     async def answer(self, turn_id: UUID, plan: object) -> object:
         del turn_id, plan
         raise AssertionError("not exercised in production citation-route wiring test")
 
     async def close_turn(self, turn_id: UUID, reason: str) -> None:
@@ -1168,20 +1178,153 @@ async def test_production_container_installs_single_guest_app_with_existing_root
             completed_audio=_CompletedAudio(),
             household_id=uuid4(),
             device_id=uuid4(),
             loopback_host="127.0.0.1",
             identity=_Identity(uuid4()),
             profiles=_Profiles(),
             provider_egress=_provider_egress(),
         )
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("workflow_name", ("linear", "langgraph"))
+@pytest.mark.parametrize("start_before_install", (False, True))
+async def test_guest_install_binds_exact_selected_offline_recognizer_after_commit(
+    monkeypatch: pytest.MonkeyPatch,
+    workflow_name: str,
+    start_before_install: bool,
+) -> None:
+    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", lambda self: False)
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    coordinator = TurnCoordinator(budget=_Budget(), reachy=_Reachy(), clock=clock)
+    session_manager = RealSessionManager(coordinator)
+    process_lease = object()
+    startup = _Startup(process_lease)
+    reconciler = object()
+    budget_lifecycle = _OwnedLifecycle(reconciler, startup)
+    container = ProductionContainer(
+        core=_Core(clock),  # type: ignore[arg-type]
+        core_process_lease=process_lease,  # type: ignore[arg-type]
+        budget_reconciler=reconciler,  # type: ignore[arg-type]
+        startup_turn_recovery=startup,  # type: ignore[arg-type]
+        budget_lifecycle=budget_lifecycle,  # type: ignore[arg-type]
+        turn_coordinator=coordinator,
+        session_manager=session_manager,
+    )
+    recognizer = object.__new__(LocalAsrRecognizer)
+    if start_before_install:
+        await container.start()
+    try:
+        installed = container.install_simulated_guest_app(
+            ports=_Ports(),
+            completed_audio=_CompletedAudio(),
+            household_id=uuid4(),
+            device_id=uuid4(),
+            loopback_host="127.0.0.1",
+            identity=_Identity(uuid4()),
+            profiles=_Profiles(),
+            provider_egress=_provider_egress(),
+            offline_recognizer=recognizer,
+            offline_actions=cast(Any, object()),
+            workflow_name=workflow_name,  # type: ignore[arg-type]
+        )
+        selected_engine = (
+            installed.composition.linear_engine
+            if workflow_name == "linear"
+            else installed.composition.langgraph_engine
+        )
+        assert selected_engine is not None
+        assert selected_engine._offline_recognizer is recognizer  # noqa: SLF001
+        assert installed.composition.workflow._engine is selected_engine  # noqa: SLF001
+        assert container.offline_asr_lifecycle._recognizer is recognizer  # noqa: SLF001
+        assert container.offline_asr_lifecycle not in container.readiness_dependencies
+    finally:
+        if start_before_install:
+            await container.stop()
+
+
+@pytest.mark.asyncio
+async def test_failed_guest_composition_does_not_publish_offline_binding(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    coordinator = TurnCoordinator(budget=_Budget(), reachy=_Reachy(), clock=clock)
+    session_manager = RealSessionManager(coordinator)
+    process_lease = object()
+    startup = _Startup(process_lease)
+    reconciler = object()
+    container = ProductionContainer(
+        core=_Core(clock),  # type: ignore[arg-type]
+        core_process_lease=process_lease,  # type: ignore[arg-type]
+        budget_reconciler=reconciler,  # type: ignore[arg-type]
+        startup_turn_recovery=startup,  # type: ignore[arg-type]
+        budget_lifecycle=_OwnedLifecycle(reconciler, startup),  # type: ignore[arg-type]
+        turn_coordinator=coordinator,
+        session_manager=session_manager,
+    )
+    monkeypatch.setattr(
+        container_module,
+        "create_app",
+        lambda dependencies: SimpleNamespace(router=SimpleNamespace(routes=[])),
+    )
+    recognizer = object.__new__(LocalAsrRecognizer)
+    with pytest.raises(RuntimeError, match="simulated_guest_route_inventory_mismatch"):
+        container.install_simulated_guest_app(
+            ports=_Ports(),
+            completed_audio=_CompletedAudio(),
+            household_id=uuid4(),
+            device_id=uuid4(),
+            loopback_host="127.0.0.1",
+            identity=_Identity(uuid4()),
+            profiles=_Profiles(),
+            provider_egress=_provider_egress(),
+            offline_recognizer=recognizer,
+            offline_actions=cast(Any, object()),
+        )
+    assert container.simulated_guest_app is None
+    assert container.offline_asr_lifecycle._recognizer is None  # noqa: SLF001
+
+
+@pytest.mark.asyncio
+async def test_stopped_container_rejects_guest_binding_before_publication() -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    coordinator = TurnCoordinator(budget=_Budget(), reachy=_Reachy(), clock=clock)
+    session_manager = RealSessionManager(coordinator)
+    process_lease = object()
+    startup = _Startup(process_lease)
+    reconciler = object()
+    container = ProductionContainer(
+        core=_Core(clock),  # type: ignore[arg-type]
+        core_process_lease=process_lease,  # type: ignore[arg-type]
+        budget_reconciler=reconciler,  # type: ignore[arg-type]
+        startup_turn_recovery=startup,  # type: ignore[arg-type]
+        budget_lifecycle=_OwnedLifecycle(reconciler, startup),  # type: ignore[arg-type]
+        turn_coordinator=coordinator,
+        session_manager=session_manager,
+    )
+    await container.stop()
+    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
+        container.install_simulated_guest_app(
+            ports=_Ports(),
+            completed_audio=_CompletedAudio(),
+            household_id=uuid4(),
+            device_id=uuid4(),
+            loopback_host="127.0.0.1",
+            identity=_Identity(uuid4()),
+            profiles=_Profiles(),
+            provider_egress=_provider_egress(),
+            offline_recognizer=object.__new__(LocalAsrRecognizer),
+            offline_actions=cast(Any, object()),
+        )
+    assert container.simulated_guest_app is None
+
+
 @pytest.mark.asyncio
 async def test_production_container_composes_controlled_search_runtime_and_installs_routes(
     monkeypatch: pytest.MonkeyPatch,
     tmp_path: Path,
 ) -> None:
     reachy = _Reachy()
     clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
     coordinator = TurnCoordinator(
         budget=_Budget(),
         reachy=reachy,

## tests/integration/identity/test_production_container_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/identity/test_production_container_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
index 4765cd7..9c5203e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/identity/test_production_container_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
@@ -1,17 +1,18 @@
 # mypy: disable-error-code="no-untyped-def"
 from __future__ import annotations
 
 import asyncio
 import importlib
 import inspect
 import shutil
+import threading
 from datetime import UTC, datetime, timedelta
 from pathlib import Path
 from types import SimpleNamespace
 from typing import cast
 from uuid import UUID, uuid4
 
 import pytest
 import sqlalchemy as sa
 import tuntun_core.bootstrap.container as container_module
 from alembic import command
@@ -43,20 +44,21 @@ from tuntun_core.bootstrap.timers import (
     TimerRuntimeSupervisor,
 )
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.domain.profile import RequestEnrollment
 from tuntun_core.offline.actions import (
     OfflineActionRouter,
     OfflineTurnRequestContextFactory,
     SqlLiveConsentChallengeSource,
 )
 from tuntun_core.offline.local_asr import LocalAsrRecognizer
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
 from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
 from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
 from tuntun_core.services.actions.providers.memory import MemoryLocalActionProvider
 from tuntun_core.services.actions.providers.timer import TimerLocalActionProvider
 from tuntun_core.services.auth.local import ActionAuthoritySubjectRevocationHandler
 from tuntun_core.services.auth.local_presence import LocalPresenceService
 from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.data_lifecycle.backup import BackupExternalActionProvider, BackupService
 from tuntun_core.services.data_lifecycle.export import (
@@ -1410,20 +1412,22 @@ async def test_default_simulated_guest_app_installs_concrete_offline_stack(
                 binder=object(),  # type: ignore[arg-type]
                 clock=clock,
             ),
             offline_confirmation_prompt_player=_OfflinePromptPlayer(),
             offline_confirmation_responses=_OfflineResponseListener(),
         )
 
         engine = installed.composition.linear_engine
         assert engine is not None
         assert type(engine._offline_recognizer) is LocalAsrRecognizer
+        assert production.offline_asr_lifecycle._recognizer is engine._offline_recognizer
+        assert installed.composition.workflow._engine is engine
         assert type(engine._offline_actions) is OfflineActionRouter
         context_factory = installed.composition.workflow._turn_context_factory
         assert type(context_factory) is OfflineTurnRequestContextFactory
         assert type(context_factory._consent_challenges) is SqlLiveConsentChallengeSource
     finally:
         production.core_process_lease.release_after_shutdown()
         await async_uow_factory.aclose()
 
 
 @pytest.mark.asyncio
@@ -1705,21 +1709,24 @@ async def test_production_build_fails_closed_before_registration_when_timer_prom
                 clock=clock,
                 price_catalog=_price_catalog(),
                 budget_evidence=_budget_evidence(clock),
                 provider_defaults_path=_provider_defaults_path(tmp_path),
             )
     finally:
         await async_uow_factory.aclose()
 
 
 @pytest.mark.asyncio
-async def test_production_container_starts_foundation_before_timer_and_stops_in_reverse() -> None:
+async def test_production_container_starts_foundation_before_timer_and_stops_in_reverse(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
     events: list[str] = []
     lease = object()
     reconciler = object()
 
     class _StartupRecovery:
         def __init__(self, process_lease) -> None:
             self.process_lease = process_lease
 
     startup_turn_recovery = _StartupRecovery(lease)
 
@@ -1757,22 +1764,31 @@ async def test_production_container_starts_foundation_before_timer_and_stops_in_
 
         async def stop(self) -> None:
             events.append("timer.stop")
 
         def require_ready(self) -> None:
             events.append("timer.ready")
 
     budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
     identity_lifecycle = _IdentityLifecycle()
     timer_lifecycle = _TimerLifecycle()
+
+    async def offline_start(self) -> None:
+        events.append("offline.start")
+
+    async def offline_stop(self) -> None:
+        events.append("offline.stop")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "start", offline_start)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
     production = ProductionContainer(
-        core=object(),
+        core=SimpleNamespace(clock=clock),
         turn_coordinator=None,
         session_manager=None,
         core_process_lease=lease,
         budget_reconciler=reconciler,
         startup_turn_recovery=startup_turn_recovery,
         budget_lifecycle=budget_lifecycle,
         task1_identity=identity_lifecycle.identity,
         identity_lifecycle=identity_lifecycle,
         timer_runtime=timer_lifecycle.runtime,
         timer_lifecycle=timer_lifecycle,
@@ -1784,28 +1800,219 @@ async def test_production_container_starts_foundation_before_timer_and_stops_in_
         timer_lifecycle,
     )
 
     await production.start()
     await production.stop()
 
     assert events == [
         "identity.start",
         "budget.start",
         "timer.start",
+        "offline.start",
+        "offline.stop",
         "timer.stop",
         "budget.stop",
         "identity.stop:True",
     ]
 
 
 @pytest.mark.asyncio
-async def test_production_container_orders_privacy_after_foundation_and_before_timer() -> None:
+async def test_production_container_cleans_up_when_offline_asr_start_fails(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
+    events: list[str] = []
+    lease = object()
+    reconciler = object()
+
+    class _StartupRecovery:
+        def __init__(self, process_lease) -> None:
+            self.process_lease = process_lease
+
+    startup_turn_recovery = _StartupRecovery(lease)
+
+    class _BudgetLifecycle:
+        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
+            self.reconciler = reconciler_
+            self.startup_recovery = startup_turn_recovery_
+
+        async def start(self) -> None:
+            events.append("budget.start")
+
+        async def stop(self) -> None:
+            events.append("budget.stop")
+
+        def require_ready(self) -> None:
+            events.append("budget.ready")
+
+    async def offline_start(self) -> None:
+        events.append("offline.start")
+        raise RuntimeError("offline_start_failed")
+
+    async def offline_stop(self) -> None:
+        events.append("offline.stop")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "start", offline_start)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
+    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
+    production = ProductionContainer(
+        core=SimpleNamespace(clock=clock),
+        turn_coordinator=None,
+        session_manager=None,
+        core_process_lease=lease,
+        budget_reconciler=reconciler,
+        startup_turn_recovery=startup_turn_recovery,
+        budget_lifecycle=budget_lifecycle,
+    )
+
+    with pytest.raises(RuntimeError, match="offline_start_failed"):
+        await production.start()
+
+    assert events == [
+        "budget.start",
+        "offline.start",
+        "offline.stop",
+        "budget.stop",
+    ]
+
+
+@pytest.mark.asyncio
+async def test_concurrent_container_stops_drain_offline_probe_before_foundation(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
+    entered = threading.Event()
+    release = threading.Event()
+    returned = threading.Event()
+    lease = object()
+    reconciler = object()
+
+    class _StartupRecovery:
+        def __init__(self, process_lease) -> None:
+            self.process_lease = process_lease
+
+    startup_turn_recovery = _StartupRecovery(lease)
+
+    class _BudgetLifecycle:
+        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
+            self.reconciler = reconciler_
+            self.startup_recovery = startup_turn_recovery_
+            self.stop_calls = 0
+
+        async def start(self) -> None:
+            return None
+
+        async def stop(self) -> None:
+            assert returned.is_set(), "foundation stopped before offline probe drained"
+            self.stop_calls += 1
+
+        def require_ready(self) -> None:
+            return None
+
+    def inspect_readiness(self) -> bool:
+        entered.set()
+        assert release.wait(1.0), "synthetic offline probe was not released"
+        returned.set()
+        return True
+
+    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect_readiness)
+    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
+    production = ProductionContainer(
+        core=SimpleNamespace(clock=clock),
+        turn_coordinator=None,
+        session_manager=None,
+        core_process_lease=lease,
+        budget_reconciler=reconciler,
+        startup_turn_recovery=startup_turn_recovery,
+        budget_lifecycle=budget_lifecycle,
+    )
+    production.offline_asr_lifecycle.bind(object.__new__(LocalAsrRecognizer))
+    await production.start()
+    async with asyncio.timeout(1.0):
+        while not entered.is_set():
+            await asyncio.sleep(0)
+
+    first_stop = asyncio.create_task(production.stop())
+    second_stop = asyncio.create_task(production.stop())
+    await asyncio.sleep(0)
+    assert not first_stop.done()
+    assert not second_stop.done()
+    assert budget_lifecycle.stop_calls == 0
+    release.set()
+    await asyncio.wait_for(asyncio.gather(first_stop, second_stop), timeout=1.0)
+    assert returned.is_set()
+    assert budget_lifecycle.stop_calls == 2
+    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
+        production.offline_asr_lifecycle.bind(None)
+
+
+@pytest.mark.asyncio
+async def test_container_stop_preserves_offline_cancellation_over_later_timer_failure(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
+    lease = object()
+    reconciler = object()
+
+    class _StartupRecovery:
+        def __init__(self, process_lease) -> None:
+            self.process_lease = process_lease
+
+    startup_turn_recovery = _StartupRecovery(lease)
+
+    class _BudgetLifecycle:
+        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
+            self.reconciler = reconciler_
+            self.startup_recovery = startup_turn_recovery_
+
+        async def stop(self) -> None:
+            return None
+
+        def require_ready(self) -> None:
+            return None
+
+    class _TimerLifecycle:
+        runtime = object()
+
+        async def stop(self) -> None:
+            raise RuntimeError("timer_stop_failed")
+
+        def require_ready(self) -> None:
+            return None
+
+    async def offline_stop(self) -> None:
+        raise asyncio.CancelledError
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
+    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
+    timer_lifecycle = _TimerLifecycle()
+    production = ProductionContainer(
+        core=SimpleNamespace(clock=clock),
+        turn_coordinator=None,
+        session_manager=None,
+        core_process_lease=lease,
+        budget_reconciler=reconciler,
+        startup_turn_recovery=startup_turn_recovery,
+        budget_lifecycle=budget_lifecycle,
+        timer_runtime=timer_lifecycle.runtime,
+        timer_lifecycle=timer_lifecycle,
+    )
+
+    with pytest.raises(asyncio.CancelledError):
+        await production.stop()
+
+
+@pytest.mark.asyncio
+async def test_production_container_orders_privacy_after_foundation_and_before_timer(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
     events: list[str] = []
     lease = object()
     reconciler = object()
 
     class _StartupRecovery:
         def __init__(self, process_lease) -> None:
             self.process_lease = process_lease
 
     startup_turn_recovery = _StartupRecovery(lease)
 
@@ -1863,22 +2070,31 @@ async def test_production_container_orders_privacy_after_foundation_and_before_t
     timer_lifecycle = _TimerLifecycle()
     privacy_runtime = PrivacyPostResponseProductionRuntime(
         authority=object(),
         finish_registry=object(),
         job_repository=object(),
         component_reconciler=object(),
         worker=object(),
         supervisor=object(),
         lifecycle=privacy_lifecycle,
     )
+
+    async def offline_start(self) -> None:
+        events.append("offline.start")
+
+    async def offline_stop(self) -> None:
+        events.append("offline.stop")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "start", offline_start)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
     production = ProductionContainer(
-        core=object(),
+        core=SimpleNamespace(clock=clock),
         turn_coordinator=None,
         session_manager=None,
         core_process_lease=lease,
         budget_reconciler=reconciler,
         startup_turn_recovery=startup_turn_recovery,
         budget_lifecycle=budget_lifecycle,
         task1_identity=identity_lifecycle.identity,
         identity_lifecycle=identity_lifecycle,
         privacy_post_response=privacy_runtime,
         timer_runtime=timer_lifecycle.runtime,
@@ -1893,29 +2109,31 @@ async def test_production_container_orders_privacy_after_foundation_and_before_t
     )
 
     await production.start()
     await production.stop()
 
     assert events == [
         "identity.start",
         "budget.start",
         "privacy.start",
         "timer.start",
+        "offline.start",
+        "offline.stop",
         "timer.stop",
         "privacy.stop",
         "budget.stop",
         "identity.stop:True",
     ]
 
 
 @pytest.mark.asyncio
-async def test_production_container_cleans_up_privacy_if_timer_start_fails() -> None:
+async def test_production_container_cleans_up_privacy_if_timer_start_fails(clock) -> None:
     events: list[str] = []
     lease = object()
     reconciler = object()
 
     class _StartupRecovery:
         def __init__(self, process_lease) -> None:
             self.process_lease = process_lease
 
     startup_turn_recovery = _StartupRecovery(lease)
 
@@ -1975,21 +2193,21 @@ async def test_production_container_cleans_up_privacy_if_timer_start_fails() ->
     privacy_runtime = PrivacyPostResponseProductionRuntime(
         authority=object(),
         finish_registry=object(),
         job_repository=object(),
         component_reconciler=object(),
         worker=object(),
         supervisor=object(),
         lifecycle=privacy_lifecycle,
     )
     production = ProductionContainer(
-        core=object(),
+        core=SimpleNamespace(clock=clock),
         turn_coordinator=None,
         session_manager=None,
         core_process_lease=lease,
         budget_reconciler=reconciler,
         startup_turn_recovery=startup_turn_recovery,
         budget_lifecycle=budget_lifecycle,
         task1_identity=identity_lifecycle.identity,
         identity_lifecycle=identity_lifecycle,
         privacy_post_response=privacy_runtime,
         timer_runtime=timer_lifecycle.runtime,
@@ -2004,21 +2222,21 @@ async def test_production_container_cleans_up_privacy_if_timer_start_fails() ->
         "budget.start",
         "privacy.start",
         "timer.start",
         "privacy.stop",
         "budget.stop",
         "identity.stop:False",
     ]
 
 
 @pytest.mark.asyncio
-async def test_production_container_cleans_up_foundation_if_timer_start_fails() -> None:
+async def test_production_container_cleans_up_foundation_if_timer_start_fails(clock) -> None:
     events: list[str] = []
     lease = object()
     reconciler = object()
 
     class _StartupRecovery:
         def __init__(self, process_lease) -> None:
             self.process_lease = process_lease
 
     startup_turn_recovery = _StartupRecovery(lease)
 
@@ -2058,21 +2276,21 @@ async def test_production_container_cleans_up_foundation_if_timer_start_fails()
         async def stop(self) -> None:
             events.append("timer.stop")
 
         def require_ready(self) -> None:
             events.append("timer.ready")
 
     budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
     identity_lifecycle = _IdentityLifecycle()
     timer_lifecycle = _TimerLifecycle()
     production = ProductionContainer(
-        core=object(),
+        core=SimpleNamespace(clock=clock),
         turn_coordinator=None,
         session_manager=None,
         core_process_lease=lease,
         budget_reconciler=reconciler,
         startup_turn_recovery=startup_turn_recovery,
         budget_lifecycle=budget_lifecycle,
         task1_identity=identity_lifecycle.identity,
         identity_lifecycle=identity_lifecycle,
         timer_runtime=timer_lifecycle.runtime,
         timer_lifecycle=timer_lifecycle,

## tests/integration/storage/test_owner_memory_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_memory_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
index fee9ce2..ea6e8d5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_memory_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
@@ -58,20 +58,21 @@ from tuntun_core.services.storage_time import utc_storage
 from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
 )
 from tests.integration.storage import test_child_trial_consent as consent_support
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.integration.storage.test_owner_profile_mutations import Clock
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 
 @dataclass
 class OwnerMemoryHarness:
     database: Any
     private_key: Any
     context: Any
     child_id: Any
     keys: Any
@@ -165,32 +166,37 @@ async def _owner_memory_runtime(database, profile_class="k2"):
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=_CompletingManagedBackupCatalog(),
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
+        reachy_access_sources = _reachy_access_sources()
         owner = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
             ),
             provider_budget_read_sources=_provider_budget_sources(),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
         )
         harness = OwnerMemoryHarness(
             database,
             private_key,
             context,
             child_id,
             keys,
             clock,
             factory,
             identity,

## tests/integration/storage/test_owner_profile_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_profile_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
index a26efd6..fc87612 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_profile_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
@@ -43,20 +43,21 @@ from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tests.integration.api import test_owner_app_composition as api_support
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 _HTTP_ORIGIN = "http://127.0.0.1:8787"
 _HTTP_RP_ID = "127.0.0.1"
 
 
 class Clock(passkeys._Clock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
@@ -150,34 +151,39 @@ async def test_owner_profile_lifecycle_uses_real_admin_session_without_conversat
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=_PendingOnceBackups() if pending_backup else _CompletingManagedBackupCatalog(),
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
+        reachy_access_sources = _reachy_access_sources()
         owner = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=_HTTP_RP_ID if through_http else passkeys._RP_ID,
                 origin=_HTTP_ORIGIN if through_http else passkeys._ORIGIN,
                 rp_name="Tuntun",
             ),
             provider_budget_read_sources=_provider_budget_sources(),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
         )
         if through_http:
             await _exercise_http_runtime(
                 owner,
                 private_key,
                 household_id,
                 owner_id,
                 profile_id,
                 intent_type,
                 migrated_database.engine,

## tests/integration/storage/test_owner_profile_results.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_profile_results.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
index 9d08b99..d9dfb0d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_profile_results.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
@@ -43,20 +43,21 @@ from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 
 class Clock(passkeys._MutableClock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
 class _UnavailableRuntimeIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
@@ -139,32 +140,37 @@ async def exported(migrated_database: Any) -> AsyncIterator[ExportHarness]:
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=_CompletingManagedBackupCatalog(),
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
+        reachy_access_sources = _reachy_access_sources()
         owner = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
             ),
             provider_budget_read_sources=_provider_budget_sources(),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
         )
         intent = ProfileExportIntent(profile_id=profile_id, exact_label="Shalini")
         idempotency_key = uuid4()
         prepared = await owner.mutations.prepare(context, intent, idempotency_key)
         step_up = owner.auth.step_up
         assert step_up is not None
         options = await step_up.create_passkey_options(
             BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency_key),
             context,
         )

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index a9bf133..85d4d46 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -33,20 +33,21 @@ from tuntun_core.api.profile_consent_dtos import (
 )
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
 from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.integration.storage import test_production_owner_passkeys as passkey_support
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 pytestmark = pytest.mark.asyncio
 
 
 class _UnavailableRuntimeIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
         del provider
         raise RuntimeError("synthetic runtime identity unavailable")
 
@@ -329,34 +330,39 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=archive_trap,
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
+        reachy_access_sources = _reachy_access_sources()
         runtime = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=mutation_support._HTTP_RP_ID,
                 origin=mutation_support._HTTP_ORIGIN,
                 rp_name="Tuntun",
             ),
             provider_budget_read_sources=_provider_budget_sources(),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
         )
         backup_store = SqlManagedBackupCatalog(factory, clock=clock.now)
         expected_backup_states: dict[UUID, str] = {}
         for index in range(101):
             backup_id = UUID(int=10_000 + index)
             command = replace(
                 backup_support._create_command(
                     migrated_database.path.parent,
                     backup_id,
                     "owner-recovery-v1",
@@ -514,28 +520,27 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         assert profile_result.display_label == profile_label
         assert enrollment_result.profile_id == profile_id
         assert {item.profile_id for item in profile_list_result.profiles} == {
             owner_id,
             profile_id,
             child_id,
         }
 
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
-            (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 7
+        assert len(unsupported_calls) == 6
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
                 boundary=runtime.reads.bound_boundary,
                 auth=runtime.auth,
                 reads=runtime.reads,
                 profile_mutations=runtime.profile_mutations,

## tests/integration/test_owner_provider_budget_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_provider_budget_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
index 73c6046..c6763d3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_provider_budget_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
@@ -50,20 +50,21 @@ from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _profile_export_verifier,
     _profile_export_writer,
 )
 from tests.integration.providers import test_sql_cloud_activation_evidence_store as activation
 from tests.integration.storage import test_owner_profile_mutations as mutation_support
 from tests.integration.storage import test_owner_provider_budget_views as provider_support
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 pytestmark = pytest.mark.asyncio
 pytest_plugins = ("tests.integration.storage.conftest",)
 
 
 async def _sources(
     *,
     engine: Any,
     factory: Any,
@@ -194,41 +195,46 @@ async def test_authenticated_provider_budget_reads_expose_real_evidence_and_deny
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=_CompletingManagedBackupCatalog(),
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
+        reachy_access_sources = _reachy_access_sources()
         runtime = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=cast(
                 LocalAuthenticationService,
                 identity.identity_services.authentication,
             ),
             relying_party=WebAuthnRelyingParty(
                 rp_id=mutation_support._HTTP_RP_ID,
                 origin=mutation_support._HTTP_ORIGIN,
                 rp_name="Tuntun",
             ),
             provider_budget_read_sources=await _sources(
                 engine=engine,
                 factory=factory,
                 clock=clock,
             ),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
         )
         reservation_runtime = SimpleNamespace(
             engine=engine,
             household=household_id,
             clock=clock,
         )
         provider_support._seed_reservation(
             cast(Any, reservation_runtime),
             state="settled",
             amount=25_000_000,

## tests/integration/test_owner_reachy_access_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_reachy_access_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_reachy_access_http.py
index 92516ec..dee3c58 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_reachy_access_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_reachy_access_http.py
@@ -17,20 +17,21 @@ from tuntun_core.bootstrap.container import (
 )
 from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
 from tuntun_core.services.auth.owner_passkeys import build_production_owner_auth_ports
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 
 from tests.identity_support import task1_test_identity_keys
 from tests.integration.storage import test_owner_profile_mutations as support
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_offline_sources import sources as offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources
 
 pytestmark = pytest.mark.asyncio
 pytest_plugins = ("tests.integration.storage.conftest",)
 
 
 async def test_authenticated_reachy_access_reads_real_sources_and_denies_revocation(
     migrated_database: Any,
 ) -> None:
     engine = migrated_database.engine
@@ -72,20 +73,24 @@ async def test_authenticated_reachy_access_reads_real_sources_and_denies_revocat
             household_id=household,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             auth=auth,
             memory_queries=actions.memory_queries,
             action_proposals=actions.action_proposals,
             consents=actions.child_memory_consents,
             provider_budget_read_sources=support._provider_budget_sources(),
             reachy_access_read_sources=src,
+            offline_read_sources=offline_sources(
+                boundary=src.boundary,
+                privacy_authority=src.privacy_authority,
+            ),
         )
         assert reads.bound_boundary is src.boundary
         with pytest.raises((TypeError, ValueError)):
             OwnerAppDependencies(boundary=replace(src.boundary), auth=auth, reads=reads)
         app = create_owner_app(OwnerAppDependencies(boundary=src.boundary, auth=auth, reads=reads))
         proof_key = ec.generate_private_key(ec.SECP256R1())
         async with httpx.AsyncClient(
             transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47000)),
             base_url=support._HTTP_ORIGIN,
             headers={"Origin": support._HTTP_ORIGIN},

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py
index e69de29..be6dab0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py
@@ -0,0 +1,197 @@
+"""Owner-authorized projection of retained, noncapturing ASR observations."""
+
+from __future__ import annotations
+
+from datetime import UTC, datetime, timedelta
+from threading import Lock
+from uuid import UUID
+
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.api.operational_dtos import OFFLINE_PROMPT_TEST_REGISTRY
+from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
+from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityObservation
+from tuntun_privacy_atomic import decode_word
+
+from .async_unit_of_work import AsyncUnitOfWorkFactory
+from .owner_provider_budget_views import OwnerMetadataAuthority
+
+_UNAVAILABLE = "owner_offline_read_unavailable"
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise PermissionError(_UNAVAILABLE)
+    return value.astimezone(UTC)
+
+
+class OwnerOfflineReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        authority: OwnerMetadataAuthority,
+        sources: OwnerOfflineReadSources,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or household_id.int == 0
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or not callable(getattr(clock, "now", None))
+            or not callable(getattr(authority, "require_current_in_uow", None))
+            or type(sources) is not OwnerOfflineReadSources
+        ):
+            raise TypeError("owner offline read composition is incomplete")
+        sources.__post_init__()
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._sources = sources
+        self._boundary = sources.boundary
+        self._lifecycle = sources.lifecycle
+        self._privacy = sources.privacy_authority
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner offline read requires exact context")
+        principal = context.principal
+        if set(principal.__dict__) != set(AdminSessionPrincipal.model_fields):
+            raise TypeError("owner offline read requires exact principal fields")
+        AdminSessionPrincipal.model_validate(dict(principal.__dict__), strict=True)
+        OwnerRequestContext(
+            principal=principal, lan_origin_generation=context.lan_origin_generation
+        )
+        if any(
+            type(value) is not UUID or value.int == 0
+            for value in (
+                principal.household_id,
+                principal.subject_id,
+                principal.admin_session_id,
+            )
+        ) or any(
+            type(value) is not int or value < 1
+            for value in (
+                principal.owner_generation,
+                principal.profile_version,
+                principal.session_version,
+            )
+        ):
+            raise TypeError("owner offline read requires exact principal values")
+        for value in (
+            principal.authenticated_at,
+            principal.idle_expires_at,
+            principal.absolute_expires_at,
+        ):
+            _utc(value)
+        if principal.household_id != self._household_id or principal.access_mode != "loopback":
+            raise PermissionError(_UNAVAILABLE)
+
+    def _tick(self, context: OwnerRequestContext, previous: datetime | None) -> datetime:
+        now = _utc(self._clock.now())
+        principal = context.principal
+        if (previous is not None and now < previous) or not (
+            principal.authenticated_at
+            <= now
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        return now
+
+    async def _authorize(self, context: OwnerRequestContext, previous: datetime) -> datetime:
+        async with self._factory() as uow:
+            # Sample after acquiring serialized SQL ownership, not before its await.
+            now = self._tick(context, previous)
+            current = await self._authority.require_current_in_uow(uow, context, now)
+            if type(current) is not OwnerRequestContext or current != context:
+                raise PermissionError(_UNAVAILABLE)
+            await uow.rollback()
+        return self._tick(context, now)
+
+    def _require_sources(self) -> None:
+        self._sources.__post_init__()
+        if (
+            self._sources.boundary is not self._boundary
+            or self._sources.lifecycle is not self._lifecycle
+            or self._sources.privacy_authority is not self._privacy
+        ):
+            raise PermissionError(_UNAVAILABLE)
+
+    def _privacy_observation(self) -> PrivacyAuthorityObservation | None:
+        if self._privacy is None:
+            return None
+        try:
+            observation = self._privacy.state_snapshot()
+        except Exception:
+            return None
+        if (
+            type(observation) is not PrivacyAuthorityObservation
+            or type(observation.process_epoch) is not UUID
+            or observation.process_epoch.int == 0
+            or type(observation.closed) is not bool
+            or type(observation.generation) is not int
+            or observation.generation < 1
+            or type(observation.raw_word) is not int
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        try:
+            closed, _, generation = decode_word(observation.raw_word)
+        except ValueError:
+            raise PermissionError(_UNAVAILABLE) from None
+        if closed != observation.closed or generation != observation.generation:
+            raise PermissionError(_UNAVAILABLE)
+        return observation
+
+    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        self._context(context)
+        previous = await self._authorize(context, self._tick(context, None))
+        self._require_sources()
+        token = self._lifecycle.snapshot()
+        privacy = self._privacy_observation()
+        previous = await self._authorize(context, previous)
+
+        def validate_observation() -> datetime:
+            self._context(context)
+            self._require_sources()
+            now = self._tick(context, previous)
+            self._lifecycle.revalidate(token)
+            if self._privacy_observation() != privacy:
+                raise PermissionError(_UNAVAILABLE)
+            return self._tick(context, now)
+
+        previous = validate_observation()
+        consumed = False
+        claim = Lock()
+
+        def finalize() -> OwnerOfflineStatusView:
+            nonlocal consumed
+            with claim:
+                if consumed:
+                    raise PermissionError(_UNAVAILABLE)
+                consumed = True
+            observed_at = validate_observation()
+            closed = None if privacy is None else privacy.closed
+            available = token.state == "ready" and closed is not None
+            return OwnerOfflineStatusView(
+                state=("privacy_blocked" if closed else "ready") if available else "unavailable",
+                initialization_state=token.state,
+                offline_asr_available=available,
+                privacy_closed=closed,
+                asr_observed_at=token.asr_observed_at,
+                observed_at=observed_at,
+                prompt_catalog_version="guest-1",
+                prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+            )
+
+        return OwnerOfflineReadResult(finalize=finalize)
+
+
+__all__ = ["OwnerOfflineReader"]

## tests/integration/storage/test_owner_offline_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_offline_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_offline_views.py
index e69de29..78b4619 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_offline_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_offline_views.py
@@ -0,0 +1,403 @@
+from __future__ import annotations
+
+import asyncio
+import importlib
+import importlib.util
+import threading
+from collections.abc import AsyncIterator
+from contextlib import asynccontextmanager
+from dataclasses import replace
+from datetime import timedelta, timezone
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+import sqlalchemy as sa
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.api.operational_dtos import OFFLINE_PROMPT_TEST_REGISTRY
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
+from tuntun_core.offline.local_asr import LocalAsrRecognizer
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+from tests.integration.storage import test_owner_reachy_access_views as support
+from tests.unit.api.test_owner_offline_sources import sources
+
+pytestmark = pytest.mark.asyncio
+runtime = support.runtime
+MODULE = "tuntun_core.adapters.sqlcipher.owner_offline_views"
+
+
+def source(rt: support.Runtime, **overrides: Any) -> Any:
+    values = dict(
+        boundary=rt.sources.boundary,
+        lifecycle=OfflineAsrStatusLifecycle(rt.clock),
+        privacy_authority=rt.sources.privacy_authority,
+    )
+    values.update(overrides)
+    return sources(**values)
+
+
+def reader(rt: support.Runtime, src: Any, **overrides: Any) -> Any:
+    assert importlib.util.find_spec(MODULE) is not None, "real owner offline reader required"
+    values = dict(
+        household_id=rt.household,
+        async_uow_factory=rt.factory,
+        clock=rt.clock,
+        authority=rt.authority,
+        sources=src,
+    )
+    values.update(overrides)
+    return importlib.import_module(MODULE).OwnerOfflineReader(**values)
+
+
+@asynccontextmanager
+async def state_source(
+    rt: support.Runtime, monkeypatch: pytest.MonkeyPatch, state: str
+) -> AsyncIterator[Any]:
+    src = source(rt)
+    lifecycle = src.lifecycle
+    release = threading.Event()
+    entered = asyncio.Event()
+    loop = asyncio.get_running_loop()
+
+    def inspect(self: Any) -> bool:
+        loop.call_soon_threadsafe(entered.set)
+        if state == "checking" and not release.wait(5):
+            raise AssertionError("synthetic probe was not released")
+        if state == "unavailable":
+            raise RuntimeError("private synthetic initialization failure")
+        return True
+
+    def forbidden(*args: Any, **kwargs: Any) -> Any:
+        raise AssertionError("native activation/audio not permitted")
+
+    class Registry:
+        require_activated = forbidden
+
+    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect)
+    try:
+        if state in {"unverified", "stale"}:
+            lifecycle.bind(object())
+            if state == "stale":
+                rt.clock.current += timedelta(seconds=300)
+        elif state == "stopped":
+            await lifecycle.stop()
+        elif state != "not_configured":
+            lifecycle.bind(LocalAsrRecognizer(Registry(), forbidden))
+            await lifecycle.start()
+            await asyncio.wait_for(entered.wait(), 2)
+            async with asyncio.timeout(2):
+                while lifecycle.snapshot().state != state:
+                    await asyncio.sleep(0)
+        assert lifecycle.snapshot().state == state
+        yield src
+    finally:
+        release.set()
+        await lifecycle.stop()
+
+
+@pytest.mark.parametrize(
+    "state",
+    ["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"],
+)
+@pytest.mark.parametrize("privacy", [False, True, None])
+async def test_real_lifecycle_state_privacy_matrix_and_rollback_only(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch, state: str, privacy: bool | None
+) -> None:
+    async with state_source(runtime, monkeypatch, state) as src:
+        if privacy is None:
+            src = replace(src, privacy_authority=None)
+        elif privacy:
+            src.privacy_authority.close_and_capture()
+        original = src.lifecycle.snapshot()
+        pending = await reader(runtime, src).offline(runtime.context)
+        assert type(pending) is OwnerOfflineReadResult
+        runtime.clock.current += timedelta(seconds=1)
+        result = pending.finalize()
+        available = state == "ready" and privacy is not None
+        assert result.initialization_state == state
+        assert result.offline_asr_available is available
+        assert result.privacy_closed is privacy
+        assert result.state == (
+            ("privacy_blocked" if privacy else "ready") if available else "unavailable"
+        )
+        assert result.asr_observed_at == original.asr_observed_at
+        assert result.observed_at == runtime.clock.now()
+        assert result.prompt_tests == OFFLINE_PROMPT_TEST_REGISTRY
+        assert len(runtime.rollbacks) >= 2
+        assert all(
+            not sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+            for sql in runtime.statements
+        )
+        assert repr(pending) == "OwnerOfflineReadResult()"
+        for private in ("generation", "raw_word", "process_epoch", "synthetic", "session_id"):
+            assert private not in result.model_dump_json()
+        with pytest.raises((PermissionError, RuntimeError)):
+            pending.finalize()
+
+
+@pytest.mark.parametrize("damage", ["revoked", "expired", "wrong_household", "malformed"])
+async def test_denied_owner_never_observes_sources(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch, damage: str
+) -> None:
+    src = source(runtime)
+    context: Any = runtime.context
+    if damage == "revoked":
+        with runtime.engine.begin() as conn:
+            conn.exec_driver_sql(
+                "UPDATE admin_sessions SET revoked_at=?", ("2026-09-05T12:00:00.000000Z",)
+            )
+    elif damage == "expired":
+        runtime.clock.current = context.principal.idle_expires_at
+    elif damage == "wrong_household":
+        context = OwnerRequestContext(
+            principal=context.principal.model_copy(update={"household_id": uuid4()})
+        )
+    else:
+        context = object()
+    touched: list[None] = []
+
+    def forbidden(*args: Any) -> Any:
+        touched.append(None)
+        raise AssertionError("source touched without owner authority")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "snapshot", forbidden)
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden)
+    with pytest.raises((PermissionError, TypeError)):
+        await reader(runtime, src).offline(context)
+    assert not touched
+
+
+@pytest.mark.parametrize(
+    "change",
+    ["rebind", "stop", "expiry", "privacy_cycle", "privacy_epoch", "session_expiry", "backwards"],
+)
+async def test_finalizer_revalidates_after_terminal_await_and_consumes_failed_attempt(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch, change: str
+) -> None:
+    async with state_source(runtime, monkeypatch, "ready") as src:
+        pending = await reader(runtime, src).offline(runtime.context)
+        if change == "rebind":
+            src.lifecycle.bind(object())
+        elif change == "stop":
+            await src.lifecycle.stop()
+        elif change == "expiry":
+            runtime.clock.current += timedelta(seconds=300)
+        elif change == "privacy_cycle":
+            src.privacy_authority.close_and_capture()
+            src.privacy_authority.reopen_after_verified_owner(
+                src.privacy_authority.observe_closed_for_verified_owner()
+            )
+        elif change == "privacy_epoch":
+            previous = src.privacy_authority.state_snapshot()
+            monkeypatch.setattr(
+                PrivacyAuthorityStore,
+                "state_snapshot",
+                lambda self: replace(previous, process_epoch=uuid4()),
+            )
+        elif change == "session_expiry":
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+        else:
+            runtime.clock.current -= timedelta(seconds=1)
+        with pytest.raises((PermissionError, RuntimeError, ValueError)):
+            pending.finalize()
+        calls: list[None] = []
+
+        def forbidden(*args: Any) -> Any:
+            calls.append(None)
+            raise AssertionError("failed finalizer must already be consumed")
+
+        monkeypatch.setattr(OfflineAsrStatusLifecycle, "revalidate", forbidden)
+        with pytest.raises((PermissionError, RuntimeError)):
+            pending.finalize()
+        assert not calls
+
+
+@pytest.mark.parametrize("transition", ["binding", "privacy", "expiry"])
+async def test_change_during_second_sql_authorization_denies_envelope(
+    runtime: support.Runtime, transition: str
+) -> None:
+    src = source(runtime)
+
+    async def change() -> None:
+        if transition == "binding":
+            src.lifecycle.bind(object())
+        elif transition == "privacy":
+            src.privacy_authority.close_and_capture()
+        else:
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+
+    authority = support.TransitionAuthority(runtime.authority, change)
+    with pytest.raises((PermissionError, RuntimeError)):
+        await reader(runtime, src, authority=authority).offline(runtime.context)
+
+
+async def test_unknown_privacy_is_retained_only_while_stably_unknown(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+    real_snapshot = PrivacyAuthorityStore.state_snapshot
+
+    def unavailable(self: Any) -> Any:
+        raise RuntimeError("private adapter details")
+
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", unavailable)
+    first = await reader(runtime, src).offline(runtime.context)
+    assert first.finalize().privacy_closed is None
+    second = await reader(runtime, src).offline(runtime.context)
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", real_snapshot)
+    with pytest.raises((PermissionError, RuntimeError)):
+        second.finalize()
+
+
+async def test_malformed_privacy_denies_and_cancellation_propagates(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", lambda self: object())
+    with pytest.raises((PermissionError, RuntimeError, TypeError)):
+        await reader(runtime, src).offline(runtime.context)
+
+    def cancelled(self: Any) -> Any:
+        raise asyncio.CancelledError
+
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", cancelled)
+    with pytest.raises(asyncio.CancelledError):
+        await reader(runtime, src).offline(runtime.context)
+
+
+async def test_get_does_not_start_or_bind_worker_or_recognize(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+
+    def forbidden(*args: Any, **kwargs: Any) -> Any:
+        raise AssertionError("GET attempted initialization or recognition work")
+
+    for method in ("start", "bind"):
+        monkeypatch.setattr(OfflineAsrStatusLifecycle, method, forbidden)
+    for method in ("inspect_readiness", "recognize"):
+        monkeypatch.setattr(LocalAsrRecognizer, method, forbidden)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "_run", forbidden)
+    pending = await reader(runtime, src).offline(runtime.context)
+    assert pending.finalize().initialization_state == "not_configured"
+
+
+@pytest.mark.parametrize(
+    ("field", "value"),
+    [
+        ("process_epoch", UUID(int=0)),
+        ("closed", 0),
+        ("generation", 0),
+        ("raw_word", True),
+        ("closed", True),
+    ],
+)
+async def test_malformed_privacy_fields_are_not_unknown(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch, field: str, value: Any
+) -> None:
+    src = source(runtime)
+    valid = src.privacy_authority.state_snapshot()
+    monkeypatch.setattr(
+        PrivacyAuthorityStore, "state_snapshot", lambda self: replace(valid, **{field: value})
+    )
+    with pytest.raises((PermissionError, RuntimeError, TypeError)):
+        await reader(runtime, src).offline(runtime.context)
+
+
+@pytest.mark.parametrize("field", ["boundary", "lifecycle", "privacy_authority"])
+async def test_exact_source_replacement_after_capture_is_denied(
+    runtime: support.Runtime, field: str
+) -> None:
+    src = source(runtime)
+    pending = await reader(runtime, src).offline(runtime.context)
+    replacement = {
+        "boundary": replace(src.boundary),
+        "lifecycle": OfflineAsrStatusLifecycle(runtime.clock),
+        "privacy_authority": PrivacyAuthorityStore(uuid4()),
+    }[field]
+    object.__setattr__(src, field, replacement)
+    with pytest.raises(PermissionError):
+        pending.finalize()
+
+
+@pytest.mark.parametrize("bad_clock", ["naive", "non_utc", "backwards"])
+async def test_invalid_clock_denies_before_projection(
+    runtime: support.Runtime, bad_clock: str
+) -> None:
+    src = source(runtime)
+    now = runtime.clock.now()
+    values = (
+        [now, now - timedelta(seconds=1)]
+        if bad_clock == "backwards"
+        else [
+            now.replace(tzinfo=None)
+            if bad_clock == "naive"
+            else now.astimezone(timezone(timedelta(hours=8)))
+        ]
+    )
+
+    class Clock:
+        def now(self) -> Any:
+            return values.pop(0) if len(values) > 1 else values[0]
+
+    with pytest.raises(PermissionError):
+        await reader(runtime, src, clock=Clock()).offline(runtime.context)
+
+
+async def test_session_expiry_during_terminal_rollback_denies_envelope(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+    original, count = AsyncUnitOfWork.rollback, 0
+
+    async def rollback(self: Any) -> None:
+        nonlocal count
+        await original(self)
+        count += 1
+        if count == 2:
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+
+    monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
+    with pytest.raises(PermissionError):
+        await reader(runtime, src).offline(runtime.context)
+
+
+async def test_observations_and_finalizer_never_hold_sql_or_decrypt_profile(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+    active: set[int] = set()
+    snapshot, revalidate = OfflineAsrStatusLifecycle.snapshot, OfflineAsrStatusLifecycle.revalidate
+
+    def begin(connection: Any) -> None:
+        active.add(id(connection))
+
+    def end(connection: Any) -> None:
+        active.discard(id(connection))
+
+    def observe(self: Any) -> Any:
+        assert not active, "SQL transaction spans lifecycle observation"
+        return snapshot(self)
+
+    def validate(self: Any, token: Any) -> None:
+        assert not active, "SQL transaction spans lifecycle revalidation"
+        revalidate(self, token)
+
+    def forbidden(*args: Any, **kwargs: Any) -> Any:
+        raise AssertionError("status projection must not decrypt identity content")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "snapshot", observe)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "revalidate", validate)
+    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
+    sa.event.listen(runtime.engine, "begin", begin)
+    sa.event.listen(runtime.engine, "rollback", end)
+    try:
+        pending = await reader(runtime, src).offline(runtime.context)
+        assert pending.finalize().initialization_state == "not_configured"
+    finally:
+        sa.event.remove(runtime.engine, "begin", begin)
+        sa.event.remove(runtime.engine, "rollback", end)

## tests/integration/test_owner_offline_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_offline_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_offline_http.py
index e69de29..ec59dcf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_offline_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_offline_http.py
@@ -0,0 +1,453 @@
+from __future__ import annotations
+
+import asyncio
+import base64
+import builtins
+import importlib
+import json
+import socket
+import urllib.request
+from collections.abc import AsyncIterator, Awaitable, Callable
+from contextlib import asynccontextmanager
+from dataclasses import dataclass, replace
+from datetime import datetime, timedelta
+from types import SimpleNamespace
+from typing import Any
+from uuid import UUID, uuid4
+
+import httpx
+import pytest
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.local_audio.player import FixedPromptPlayer
+from tuntun_core.api.operational_dtos import OFFLINE_PROMPT_TEST_REGISTRY
+from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
+from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
+from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
+from tuntun_core.bootstrap.container import (
+    build_task1_identity_container,
+    build_task1_sqlcipher_uow_factory,
+)
+from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
+from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
+from tuntun_core.offline import local_asr
+from tuntun_core.offline.local_asr import LocalAsrRecognizer, VoskZipLocalAsrDecoder
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
+from tuntun_core.services.auth.owner_passkeys import (
+    ProductionOwnerPasskeyAuthService,
+    build_production_owner_auth_ports,
+)
+from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.models.registry import ModelRegistry
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.storage import test_owner_profile_mutations as support
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_reachy_access_sources import sources
+
+pytestmark = pytest.mark.asyncio
+pytest_plugins = ("tests.integration.storage.conftest",)
+_PATH = "/api/v1/offline"
+_WAIT_SECONDS = 2.0
+
+
+class _Clock:
+    def __init__(self) -> None:
+        self.current = support.Clock().now()
+        self.tick = 0.0
+
+    def now(self) -> datetime:
+        return self.current
+
+    def monotonic(self) -> float:
+        return self.tick
+
+
+@dataclass
+class _Runtime:
+    client: httpx.AsyncClient
+    proof_key: ec.EllipticCurvePrivateKey
+    token: str
+    nonce: str
+    engine: Any
+    household: UUID
+    clock: _Clock
+    lifecycle: OfflineAsrStatusLifecycle
+    privacy: PrivacyAuthorityStore | None
+    evidence: dict[str, int]
+
+    async def signed(self) -> httpx.Response:
+        response = await self.client.get(
+            _PATH,
+            headers={
+                "Authorization": f"Tuntun {self.token}",
+                "DPoP": _proof(
+                    self.proof_key,
+                    method="GET",
+                    url=support._HTTP_ORIGIN + _PATH,
+                    body=b"",
+                    token=self.token,
+                    nonce=self.nonce,
+                    jti=str(uuid4()),
+                ),
+            },
+        )
+        self.nonce = response.headers.get("dpop-nonce", self.nonce)
+        assert response.headers["cache-control"] == "no-store"
+        return response
+
+    def revoke_owner(self) -> None:
+        with self.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+                (str(self.household),),
+            )
+
+
+@asynccontextmanager
+async def _runtime(
+    migrated_database: Any,
+    monkeypatch: pytest.MonkeyPatch,
+    *,
+    privacy_closed: bool | None = False,
+) -> AsyncIterator[_Runtime]:
+    engine = migrated_database.engine
+    passkey = ec.generate_private_key(ec.SECP256R1())
+    household, owner = passkeys._seed_owner_and_passkey(engine, passkey)
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
+            (support._HTTP_RP_ID, support._HTTP_ORIGIN),
+        )
+    keys, clock = task1_test_identity_keys(), _Clock()
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    lifecycle = OfflineAsrStatusLifecycle(clock)
+    evidence = {"inspections": 0, "captured": 0, "finalized": 0, "terminal": 0}
+
+    def inspect(_recognizer: LocalAsrRecognizer) -> bool:
+        with pytest.raises(RuntimeError):
+            asyncio.get_running_loop()
+        evidence["inspections"] += 1
+        return True
+
+    def no_audio_or_models(*args: Any, **kwargs: Any) -> Any:
+        raise AssertionError("synthetic HTTP readiness must not use audio or model assets")
+
+    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect)
+    lifecycle.bind(
+        LocalAsrRecognizer(
+            SimpleNamespace(require_activated=no_audio_or_models), no_audio_or_models
+        )
+    )
+    try:
+        await lifecycle.start()
+        async with asyncio.timeout(_WAIT_SECONDS):
+            while lifecycle.snapshot().state != "ready":
+                await asyncio.sleep(0)
+        identity = build_task1_identity_container(
+            factory, clock, keys, action_authorities_installed=True
+        )
+        actions = build_sqlcipher_action_memory_runtime(
+            factory,
+            clock,
+            keys,
+            identity_services=identity.identity_services,
+            budget_evidence=BudgetEvidenceService(bytes(range(32)), "synthetic-budget", clock),
+        )
+        auth = build_production_owner_auth_ports(
+            uow_factory=factory,
+            clock=clock,
+            relying_party=WebAuthnRelyingParty(
+                rp_id=support._HTTP_RP_ID, origin=support._HTTP_ORIGIN, rp_name="Tuntun"
+            ),
+            local_authentication=identity.identity_services.authentication,
+            binding_root=keys.action_parameters.root_key,
+            binding_key_id=keys.action_parameters.key_id,
+        )
+        privacy = None if privacy_closed is None else PrivacyAuthorityStore(uuid4())
+        if privacy_closed and privacy is not None:
+            privacy.close_and_capture()
+        elif privacy is not None:
+            privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
+        reachy = sources(privacy_authority=privacy)
+        offline = OwnerOfflineReadSources(
+            boundary=reachy.boundary, lifecycle=lifecycle, privacy_authority=privacy
+        )
+        reads = build_owner_read_ports(
+            household_id=household,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            auth=auth,
+            memory_queries=actions.memory_queries,
+            action_proposals=actions.action_proposals,
+            consents=actions.child_memory_consents,
+            provider_budget_read_sources=support._provider_budget_sources(),
+            reachy_access_read_sources=reachy,
+            offline_read_sources=offline,
+        )
+        real_reader = reads.offline_capability_reader
+
+        async def observed_reader(context: Any) -> OwnerOfflineReadResult:
+            pending = await real_reader(context)
+            evidence["captured"] += 1
+
+            def finalize() -> Any:
+                evidence["finalized"] += 1
+                return pending.finalize()
+
+            return OwnerOfflineReadResult(finalize=finalize)
+
+        app = create_owner_app(
+            OwnerAppDependencies(
+                boundary=reachy.boundary,
+                auth=auth,
+                reads=replace(reads, offline_capability_reader=observed_reader),
+            )
+        )
+        proof_key = ec.generate_private_key(ec.SECP256R1())
+        async with httpx.AsyncClient(
+            transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47000)),
+            base_url=support._HTTP_ORIGIN,
+            headers={"Origin": support._HTTP_ORIGIN},
+        ) as client:
+            options = await client.post("/api/v1/auth/login/passkey/options", json={})
+            assert options.status_code == 200, options.text
+            challenge = json.loads(base64.b64decode(options.json()["public_key_options_json_b64"]))
+            login = await client.post(
+                "/api/v1/auth/login/passkey/verify",
+                json={
+                    "assertion": passkeys._assertion(
+                        private_key=passkey,
+                        challenge=passkeys._unb64url(challenge["challenge"]),
+                        user_handle=passkeys._user_handle(household, owner),
+                        origin=support._HTTP_ORIGIN,
+                        rp_id=support._HTTP_RP_ID,
+                    ).model_dump(mode="json"),
+                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
+                },
+            )
+            assert login.status_code == 200, login.text
+            yield _Runtime(
+                client,
+                proof_key,
+                login.json()["loopback_token"],
+                login.json()["proof_nonce"],
+                engine,
+                household,
+                clock,
+                lifecycle,
+                privacy,
+                evidence,
+            )
+    finally:
+        await asyncio.wait_for(lifecycle.stop(), timeout=_WAIT_SECONDS)
+        await factory.aclose()
+
+
+def _terminal_auth_hook(
+    runtime: _Runtime,
+    monkeypatch: pytest.MonkeyPatch,
+    effect: Callable[[], Awaitable[None]],
+    *,
+    before_authorize: bool = False,
+) -> None:
+    original = ProductionOwnerPasskeyAuthService.require_current_loopback_principal
+
+    async def checked(self: Any, principal: Any) -> Any:
+        terminal = runtime.evidence["captured"] > runtime.evidence["terminal"]
+        if terminal and before_authorize:
+            await effect()
+        current = await original(self, principal)
+        if terminal:
+            runtime.evidence["terminal"] += 1
+            if not before_authorize:
+                await effect()
+        return current
+
+    monkeypatch.setattr(
+        ProductionOwnerPasskeyAuthService, "require_current_loopback_principal", checked
+    )
+
+
+@pytest.mark.parametrize("privacy_closed", (False, True, None))
+async def test_real_authenticated_offline_projection_and_stable_source_time(
+    migrated_database: Any, monkeypatch: pytest.MonkeyPatch, privacy_closed: bool | None
+) -> None:
+    async with _runtime(migrated_database, monkeypatch, privacy_closed=privacy_closed) as runtime:
+        anonymous = await runtime.client.get(_PATH)
+        assert anonymous.status_code == 401
+        assert runtime.evidence["captured"] == runtime.evidence["finalized"] == 0
+        first = await runtime.signed()
+        assert first.status_code == 200, first.text
+        body = first.json()
+        assert set(body) == {
+            "state",
+            "initialization_state",
+            "offline_asr_available",
+            "privacy_closed",
+            "asr_observed_at",
+            "observed_at",
+            "prompt_catalog_version",
+            "prompt_tests",
+        }
+        assert body["initialization_state"] == "ready"
+        assert body["privacy_closed"] is privacy_closed
+        assert body["offline_asr_available"] is (privacy_closed is not None)
+        assert body["state"] == (
+            "unavailable"
+            if privacy_closed is None
+            else "privacy_blocked"
+            if privacy_closed
+            else "ready"
+        )
+        assert body["prompt_catalog_version"] == "guest-1"
+        assert body["prompt_tests"] == [
+            prompt.model_dump(mode="json") for prompt in OFFLINE_PROMPT_TEST_REGISTRY
+        ]
+        runtime.clock.current += timedelta(seconds=1)
+        runtime.clock.tick += 1.0
+        second = await runtime.signed()
+        assert second.status_code == 200, second.text
+        assert second.json()["asr_observed_at"] == body["asr_observed_at"]
+        assert second.json()["observed_at"] > body["observed_at"]
+        assert runtime.evidence["inspections"] == 1
+        assert runtime.evidence["captured"] == runtime.evidence["finalized"] == 2
+        runtime.revoke_owner()
+        assert (await runtime.signed()).status_code == 401
+        assert runtime.evidence["captured"] == 2
+
+
+@pytest.mark.parametrize("change", ("rebind", "expire", "stop", "privacy_word", "privacy_epoch"))
+async def test_terminal_owner_await_rejects_changed_source_or_privacy_without_partial_data(
+    migrated_database: Any, monkeypatch: pytest.MonkeyPatch, change: str
+) -> None:
+    async with _runtime(migrated_database, monkeypatch) as runtime:
+
+        async def effect() -> None:
+            assert runtime.evidence["captured"] == 1
+            assert runtime.evidence["finalized"] == 0
+            if change == "rebind":
+                runtime.lifecycle.bind(object())
+            elif change == "expire":
+                runtime.clock.tick += 301.0
+            elif change == "stop":
+                await runtime.lifecycle.stop()
+            elif change == "privacy_word":
+                assert runtime.privacy is not None
+                runtime.privacy.close_and_capture()
+                runtime.privacy.reopen_after_verified_owner(
+                    runtime.privacy.observe_closed_for_verified_owner()
+                )
+                assert runtime.privacy.is_closed is False
+            else:
+                assert runtime.privacy is not None
+                runtime.privacy._process_epoch = uuid4()
+
+        _terminal_auth_hook(runtime, monkeypatch, effect)
+        response = await runtime.signed()
+        assert response.status_code == 503, response.text
+        assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+        assert runtime.evidence["terminal"] == runtime.evidence["finalized"] == 1
+        assert runtime.evidence["inspections"] == 1
+
+
+async def test_owner_revoked_during_terminal_authorization_never_finalizes(
+    migrated_database: Any, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    async with _runtime(migrated_database, monkeypatch) as runtime:
+
+        async def revoke() -> None:
+            runtime.revoke_owner()
+
+        _terminal_auth_hook(runtime, monkeypatch, revoke, before_authorize=True)
+        response = await runtime.signed()
+        assert response.status_code == 401, response.text
+        assert runtime.evidence["captured"] == 1
+        assert runtime.evidence["finalized"] == 0
+
+
+async def test_http_cancellation_during_terminal_authorization_propagates_without_finalizing(
+    migrated_database: Any, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    async with _runtime(migrated_database, monkeypatch) as runtime:
+        entered, release = asyncio.Event(), asyncio.Event()
+
+        async def hold() -> None:
+            entered.set()
+            await release.wait()
+
+        _terminal_auth_hook(runtime, monkeypatch, hold)
+        request = asyncio.create_task(runtime.signed())
+        try:
+            await asyncio.wait_for(entered.wait(), timeout=_WAIT_SECONDS)
+            request.cancel()
+            with pytest.raises(asyncio.CancelledError):
+                await asyncio.wait_for(request, timeout=_WAIT_SECONDS)
+            assert runtime.evidence["captured"] == 1
+            assert runtime.evidence["finalized"] == 0
+        finally:
+            release.set()
+            if not request.done():
+                request.cancel()
+            await asyncio.wait_for(
+                asyncio.gather(request, return_exceptions=True), timeout=_WAIT_SECONDS
+            )
+
+
+async def test_get_never_initializes_recognizes_plays_downloads_or_starts_listeners(
+    migrated_database: Any, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    async with _runtime(migrated_database, monkeypatch) as runtime:
+        effects: list[str] = []
+
+        def forbidden(*args: Any, **kwargs: Any) -> Any:
+            effects.append("forbidden GET effect")
+            raise AssertionError("GET must be observation-only")
+
+        original_import = importlib.import_module
+        original_builtin_import = builtins.__import__
+
+        def guarded_import(name: str, *args: Any, **kwargs: Any) -> Any:
+            if name == "vosk":
+                return forbidden()
+            return original_import(name, *args, **kwargs)
+
+        def guarded_builtin_import(name: str, *args: Any, **kwargs: Any) -> Any:
+            if name == "vosk" or name.startswith("vosk."):
+                return forbidden()
+            return original_builtin_import(name, *args, **kwargs)
+
+        for target, name in (
+            (ModelRegistry, "activate"),
+            (ModelRegistry, "require_activated"),
+            (LocalAsrRecognizer, "inspect_readiness"),
+            (LocalAsrRecognizer, "recognize"),
+            (VoskZipLocalAsrDecoder, "__call__"),
+            (VoskZipLocalAsrDecoder, "verify_initialization"),
+            (local_asr, "_load_vosk_runtime"),
+            (local_asr, "_extract_vosk_archive"),
+            (OfflineAsrStatusLifecycle, "start"),
+            (OfflineAsrStatusLifecycle, "_run"),
+            (FixedPromptPlayer, "play"),
+            (urllib.request, "urlopen"),
+            (socket.socket, "connect"),
+            (socket.socket, "connect_ex"),
+            (socket.socket, "bind"),
+            (socket.socket, "listen"),
+        ):
+            monkeypatch.setattr(target, name, forbidden)
+        monkeypatch.setattr(importlib, "import_module", guarded_import)
+        monkeypatch.setattr(builtins, "__import__", guarded_builtin_import)
+        source_token = runtime.lifecycle.snapshot()
+        owned_task = runtime.lifecycle._task
+        response = await runtime.signed()
+        assert response.status_code == 200, response.text
+        assert response.json()["initialization_state"] == "ready"
+        assert effects == []
+        assert runtime.evidence["inspections"] == 1
+        assert runtime.lifecycle.snapshot() is source_token
+        assert runtime.lifecycle._task is owned_task
+        assert runtime.lifecycle._probe_future is None

## apps/admin/src/operational-status-cards.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/operational-status-cards.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.tsx
index a95e1bb..5d5a2f1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/operational-status-cards.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.tsx
@@ -7,20 +7,36 @@ type Translate = (key: MessageKey) => string;
 type Display = {locale: Locale; t: Translate};
 
 const reachyStates = {
   not_configured: "reachyStatus.notConfigured",
   ready: "reachyStatus.ready",
   privacy_blocked: "reachyStatus.privacyBlocked",
   unavailable: "reachyStatus.unavailable",
   degraded: "reachyStatus.degraded",
 } as const satisfies Record<ManagementViews["reachy"]["state"], MessageKey>;
 
+const offlineStates = {
+  ready: "offlineStatus.ready",
+  privacy_blocked: "offlineStatus.privacyBlocked",
+  unavailable: "offlineStatus.unavailable",
+} as const satisfies Record<ManagementViews["offline"]["state"], MessageKey>;
+
+const initializationStates = {
+  not_configured: "offlineStatus.notConfigured",
+  unverified: "offlineStatus.unverified",
+  checking: "offlineStatus.checking",
+  ready: "offlineStatus.initialized",
+  unavailable: "offlineStatus.initializationUnavailable",
+  stale: "offlineStatus.stale",
+  stopped: "offlineStatus.stopped",
+} as const satisfies Record<ManagementViews["offline"]["initialization_state"], MessageKey>;
+
 function Field({label, children}: {label: string; children: ReactNode}) {
   return <div><dt>{label}</dt><dd>{children}</dd></div>;
 }
 
 function observedBoolean(value: boolean | null, t: Translate): string {
   return t(value === null ? "evidence.unknown" : value ? "common.yes" : "common.no");
 }
 
 export function ReachyStatusCard({reachy, locale, t}: Display & {
   reachy: ManagementViews["reachy"];
@@ -35,20 +51,40 @@ export function ReachyStatusCard({reachy, locale, t}: Display & {
         <Field label={t("reachyStatus.session")}>{observedBoolean(reachy.authenticated_session_available, t)}</Field>
         <Field label={t("reachyStatus.privacy")}>{observedBoolean(reachy.privacy_closed, t)}</Field>
         <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, reachy.observed_at)}</Field>
       </dl>
       <p className="muted-copy">{t("reachyStatus.disclaimer")}</p>
       <p className="muted-copy">{t("evidence.lastChangeUnknown")}</p>
     </article>
   );
 }
 
+export function OfflineStatusCard({view, locale, t}: Display & {
+  view: ManagementViews["offline"];
+}) {
+  return (
+    <article className="management-card" aria-label={t("offlineStatus.heading")}>
+      <h3>{t("offlineStatus.heading")}</h3>
+      <p className={`state-pill ${view.state}`}>{t(offlineStates[view.state])}</p>
+      <dl className="detail-grid">
+        <Field label={t("offlineStatus.initialization")}>{t(initializationStates[view.initialization_state])}</Field>
+        <Field label={t("offlineStatus.available")}>{observedBoolean(view.offline_asr_available, t)}</Field>
+        <Field label={t("offlineStatus.privacy")}>{observedBoolean(view.privacy_closed, t)}</Field>
+        <Field label={t("offlineStatus.asrObserved")}>{formatTimestampForLocale(locale, view.asr_observed_at)}</Field>
+        <Field label={t("offlineStatus.observed")}>{formatTimestampForLocale(locale, view.observed_at)}</Field>
+        <Field label={t("common.catalog")}>{view.prompt_catalog_version}</Field>
+      </dl>
+      <p className="muted-copy">{t("offlineStatus.disclaimer")}</p>
+    </article>
+  );
+}
+
 export function AccessStatusCard({access, locale, t}: Display & {
   access: ManagementViews["access"];
 }) {
   return (
     <article className="management-card" aria-label={t("accessStatus.heading")}>
       <h3>{t("accessStatus.heading")}</h3>
       <dl className="detail-grid">
         <Field label={t("accessStatus.mode")}>{t("accessStatus.loopback")}</Field>
         <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, access.observed_at)}</Field>
       </dl>

## apps/admin/src/operational-status-cards.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/operational-status-cards.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
index a9ca361..1d87514 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/operational-status-cards.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
@@ -1,18 +1,39 @@
 import {act, cleanup, render, screen, waitFor, within} from "@testing-library/react";
 import {afterEach, describe, expect, it, vi} from "vitest";
 
 import {App, type AdminClient, type ManagementViews} from "./app";
 import {formatTimestampForLocale} from "./i18n";
 import referenceRouteStates from "../../../tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt?raw";
 
 const observedAt = "2026-09-21T08:09:10Z";
+const asrObservedAt = "2026-09-21T08:05:06Z";
+
+function offline(overrides: Partial<ManagementViews["offline"]> = {}): ManagementViews["offline"] {
+  return {
+    state: "ready", initialization_state: "ready", offline_asr_available: true,
+    privacy_closed: false, asr_observed_at: asrObservedAt, observed_at: observedAt,
+    prompt_catalog_version: "guest-1",
+    prompt_tests: [
+      {prompt_id: "guest_cloud_stt", language: "en", catalog_version: "guest-1", display_text: "Cloud STT consent prompt."},
+      {prompt_id: "guest_cloud_stt", language: "hi", catalog_version: "guest-1", display_text: "Cloud STT Hindi consent prompt."},
+      {prompt_id: "guest_cloud_stt", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud STT Hinglish consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "en", catalog_version: "guest-1", display_text: "Cloud reasoning consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "hi", catalog_version: "guest-1", display_text: "Cloud reasoning Hindi consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud reasoning Hinglish consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "en", catalog_version: "guest-1", display_text: "Cloud TTS consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "hi", catalog_version: "guest-1", display_text: "Cloud TTS Hindi consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud TTS Hinglish consent prompt."},
+    ],
+    ...overrides,
+  };
+}
 
 function reachy(overrides: Partial<ManagementViews["reachy"]> = {}): ManagementViews["reachy"] {
   return {
     state: "degraded",
     transport_configured: true,
     transport_ready: false,
     authenticated_session_available: true,
     privacy_closed: true,
     gesture_tests: [{gesture: "nod", display_text: "Nod once."}],
     observed_at: observedAt,
@@ -26,20 +47,118 @@ function fact(card: HTMLElement, label: string): HTMLElement {
   expect(definition?.tagName).toBe("DD");
   return definition as HTMLElement;
 }
 
 afterEach(() => {
   cleanup();
   window.history.replaceState(null, "", "/");
 });
 
 describe("independent operational status observations", () => {
+  it.each([
+    ["not_configured", "Not configured", "कॉन्फिगर नहीं है"],
+    ["unverified", "Initialization not yet verified", "आरंभीकरण अभी सत्यापित नहीं है"],
+    ["checking", "Checking initialization", "आरंभीकरण की जांच जारी है"],
+    ["ready", "Initialization observed ready", "आरंभीकरण तैयार देखा गया"],
+    ["unavailable", "Initialization unavailable", "आरंभीकरण अनुपलब्ध है"],
+    ["stale", "Initialization observation expired", "आरंभीकरण का अवलोकन पुराना हो गया है"],
+    ["stopped", "Initialization checks stopped", "आरंभीकरण की जांच बंद है"],
+  ] as const)("shows %s initialization in EN/HI without Reachy or action authority", (state, en, hi) => {
+    for (const [locale, heading, label, expected, availability, available, unavailable] of [
+      ["en", "Offline speech initialization observation", "Initialization state", en, "ASR initialization available", "yes", "no"],
+      ["hi", "ऑफलाइन वाक् आरंभीकरण का अवलोकन", "आरंभीकरण की स्थिति", hi, "ASR आरंभीकरण उपलब्ध", "हां", "नहीं"],
+    ] as const) {
+      window.history.replaceState(null, "", "/#/reachy-offline");
+      render(<App locale={locale} initialManagementViews={{offline: offline({
+        initialization_state: state,
+        state: state === "ready" ? "ready" : "unavailable",
+        offline_asr_available: state === "ready",
+      })}} />);
+      const card = screen.getByRole("article", {name: heading});
+      expect(fact(card, label)).toHaveTextContent(expected);
+      expect(fact(card, availability)).toHaveTextContent(state === "ready" ? available : unavailable);
+      expect(within(card).getByText(state === "ready"
+        ? locale === "en" ? "Offline initialization observed ready" : "ऑफलाइन आरंभीकरण तैयार देखा गया"
+        : locale === "en" ? "Offline readiness unavailable" : "ऑफलाइन तैयारी अनुपलब्ध है"))
+        .toBeVisible();
+      for (const prompt of offline().prompt_tests) {
+        expect(screen.getByRole("heading", {name: prompt.display_text})).toBeVisible();
+      }
+      expect(within(card).queryByRole("button")).not.toBeInTheDocument();
+      expect(screen.queryByRole("button", {name: "Test offline prompt"})).not.toBeInTheDocument();
+      cleanup();
+    }
+  });
+
+  it.each([
+    ["en", "Offline speech initialization observation", "Privacy authority closed", "Unknown", "ASR status observed at", "Response observed at", "Offline readiness unavailable",
+      "This is an initialization-only observation. It does not verify microphone or wake-word readiness, guarantee a future turn, or authorize prompt execution."],
+    ["hi", "ऑफलाइन वाक् आरंभीकरण का अवलोकन", "गोपनीयता अधिकार बंद", "अज्ञात", "ASR स्थिति के अवलोकन का समय", "प्रतिक्रिया के अवलोकन का समय", "ऑफलाइन तैयारी अनुपलब्ध है",
+      "यह केवल आरंभीकरण का अवलोकन है। यह माइक्रोफोन या सक्रियण शब्द की तैयारी सत्यापित नहीं करता, अगली बारी की गारंटी नहीं देता और प्रॉम्प्ट चलाने की अनुमति नहीं देता।"],
+  ] as const)("shows unknown privacy, distinct observation times and limits in %s", (locale, heading, privacy, unknown, checked, observed, unavailable, disclaimer) => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App locale={locale} initialManagementViews={{offline: offline({
+      state: "unavailable", offline_asr_available: false, privacy_closed: null,
+    })}} />);
+    const card = screen.getByRole("article", {name: heading});
+    expect(within(card).getByText(unavailable)).toBeVisible();
+    expect(fact(card, privacy)).toHaveTextContent(unknown);
+    expect(fact(card, checked)).toHaveTextContent(formatTimestampForLocale(locale, asrObservedAt));
+    expect(fact(card, observed)).toHaveTextContent(formatTimestampForLocale(locale, observedAt));
+    expect(within(card).getByText(disclaimer)).toBeVisible();
+  });
+
+  it("shows privacy blocking independently of successful initialization", () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App initialManagementViews={{offline: offline({
+      state: "privacy_blocked", privacy_closed: true,
+    })}} />);
+    const card = screen.getByRole("article", {name: "Offline speech initialization observation"});
+    expect(within(card).getByText("Blocked by privacy authority")).toBeVisible();
+    expect(fact(card, "Initialization state")).toHaveTextContent("Initialization observed ready");
+    expect(fact(card, "Privacy authority closed")).toHaveTextContent(/^yes$/u);
+    expect(fact(card, "ASR initialization available")).toHaveTextContent(/^yes$/u);
+  });
+
+  it.each(["reachy", "offline"] as const)("keeps %s visible while the other read is pending, then fails", async (successful) => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    const failed = successful === "reachy" ? "offline" : "reachy";
+    let rejectOther!: (error: Error) => void;
+    const other = new Promise<never>((_resolve, reject) => { rejectOther = reject; });
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async (key: string) => {
+        if (key === successful) return successful === "reachy" ? reachy() : offline();
+        if (key === failed) return other;
+        return new Promise(() => {});
+      }) as AdminClient["read"],
+    };
+    render(<App adminClient={client} initialCapabilities={{
+      access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
+      generated_at: observedAt, lan_https_available: false,
+      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test", "/api/v1/offline/prompts/test"],
+      owner_search_available: false, read_paths: ["/api/v1/reachy", "/api/v1/offline"],
+    }} />);
+    const heading = successful === "reachy" ? "Reachy transport observation" : "Offline speech initialization observation";
+    const card = await screen.findByRole("article", {name: heading});
+    expect(card).toBeVisible();
+    expect(screen.queryByText("Owner API unavailable")).not.toBeInTheDocument();
+    expect(screen.queryByRole("button", {name: "Test safe gesture"})).not.toBeInTheDocument();
+    expect(screen.queryByRole("button", {name: "Test offline prompt"})).not.toBeInTheDocument();
+    await act(async () => { rejectOther(new Error("Private endpoint failure")); });
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("Private endpoint failure")).not.toBeInTheDocument();
+    expect(card).toBeVisible();
+    expect(screen.queryByRole("button", {name: "Test safe gesture"})).not.toBeInTheDocument();
+    expect(screen.queryByRole("button", {name: "Test offline prompt"})).not.toBeInTheDocument();
+  });
+
   it("keeps degraded Reachy and closed privacy visible without an offline response", () => {
     window.history.replaceState(null, "", "/#/reachy-offline");
     render(<App initialManagementViews={{reachy: reachy()}} />);
 
     const card = screen.getByRole("article", {name: "Reachy transport observation"});
     expect(within(card).getByText("Transport degraded")).toBeVisible();
     expect(fact(card, "Transport configured")).toHaveTextContent(/^yes$/u);
     expect(fact(card, "Transport ready")).toHaveTextContent(/^no$/u);
     expect(fact(card, "Authenticated session available")).toHaveTextContent(/^yes$/u);
     expect(fact(card, "Privacy authority closed")).toHaveTextContent(/^yes$/u);
@@ -70,34 +189,30 @@ describe("independent operational status observations", () => {
         if (key === "reachy") return reachy();
         throw new Error("Owner API unavailable");
       }) as AdminClient["read"],
     };
     render(<App adminClient={client} />);
     const card = await screen.findByRole("article", {name: "Reachy transport observation"});
     await waitFor(() => expect(screen.getAllByText("Owner API unavailable").length).toBeGreaterThan(0));
     expect(within(card).getByText("Transport degraded")).toBeVisible();
   });
 
-  it("keeps an advertised gesture disabled without fresh owner authority", () => {
+  it("keeps advertised gesture and prompt tests disabled without fresh owner authority", () => {
     window.history.replaceState(null, "", "/#/reachy-offline");
     render(<App initialCapabilities={{
       access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
       generated_at: observedAt, lan_https_available: false,
-      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test"],
+      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test", "/api/v1/offline/prompts/test"],
       owner_search_available: false, read_paths: ["/api/v1/reachy", "/api/v1/offline"],
-    }} initialManagementViews={{reachy: reachy(), offline: {
-      offline_asr_available: true, prompt_catalog_version: "guest-1",
-      prompt_tests: [{catalog_version: "guest-1", display_text: "Cloud STT consent prompt.",
-        language: "en", prompt_id: "guest_cloud_stt"}],
-      state: "ready", updated_at: observedAt,
-    }}} />);
+    }} initialManagementViews={{reachy: reachy(), offline: offline()}} />);
     expect(screen.getByRole("button", {name: "Test safe gesture"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "Test offline prompt"})).toBeDisabled();
   });
 
   it.each([
     ["en", "Owner access configuration", "Loopback only", "Observed at"],
     ["hi", "मालिक पहुंच कॉन्फिगरेशन", "केवल इसी मशीन से पहुंच", "अवलोकन का समय"],
   ] as const)("shows %s access independently of unavailable privacy status", (locale, heading, mode, observed) => {
     window.history.replaceState(null, "", "/#/privacy-access");
     render(<App locale={locale} initialManagementViews={{access: {
       access_mode: "loopback", lan_https: null, observed_at: observedAt,
     }}} />);

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index cccffa8..514c33d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -26,21 +26,21 @@ import {
 import {isPrivateLanHost} from "./api/client";
 import {
   formatMessage,
   formatSgdMicrosExactForLocale,
   formatTimestampForLocale,
   type Locale,
   type MessageKey,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
 import {BudgetStatusCard, ProviderStatusCards} from "./provider-budget-cards";
-import {AccessStatusCard, ReachyStatusCard} from "./operational-status-cards";
+import {AccessStatusCard, OfflineStatusCard, ReachyStatusCard} from "./operational-status-cards";
 import {
   BackupPagingController,
   type BackupPagingView,
 } from "./backup-paging";
 import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
 import {ProfileConsentPanel, type ProfileConsentClient} from "./profile-consents";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
@@ -2236,34 +2236,21 @@ function ReachyOfflineView({
                 >
                   {t("action.testOfflinePrompt")}
                 </button>
               )}
             </div>
           )}
         </div>
       )}
       {offline.status === "ready" && offline.data !== null && (
         <div className="management-stack">
-          <dl className="detail-grid">
-            <div>
-              <dt>{t("reachy.offlineAsr")}</dt>
-              <dd>
-                {offline.data.offline_asr_available
-                  ? t("common.available")
-                  : t("common.unavailable")}
-              </dd>
-            </div>
-            <div>
-              <dt>{t("common.catalog")}</dt>
-              <dd>{offline.data.prompt_catalog_version}</dd>
-            </div>
-          </dl>
+          <OfflineStatusCard view={offline.data} locale={locale} t={t} />
           <div className="management-grid">
             {offline.data.prompt_tests.map((test) => (
               <article className="management-card" key={`${test.prompt_id}-${test.language}`}>
                 <h3>{test.display_text}</h3>
                 <p className="muted-copy">{test.language}</p>
               </article>
             ))}
           </div>
         </div>
       )}

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index 9c6b221..6a5ec8a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -360,20 +360,37 @@ const englishMessages = {
   "reachyStatus.configured": "Transport configured",
   "reachyStatus.transport": "Transport ready",
   "reachyStatus.session": "Authenticated session available",
   "reachyStatus.privacy": "Privacy authority closed",
   "reachyStatus.notConfigured": "Transport not configured",
   "reachyStatus.ready": "Transport and session observed ready",
   "reachyStatus.privacyBlocked": "Blocked by privacy authority",
   "reachyStatus.unavailable": "Readiness unverified",
   "reachyStatus.degraded": "Transport degraded",
   "reachyStatus.disclaimer": "This is an as-of Core observation. It does not verify audio, movement or a physical stop, and it does not authorize a gesture.",
+  "offlineStatus.heading": "Offline speech initialization observation",
+  "offlineStatus.ready": "Offline initialization observed ready",
+  "offlineStatus.privacyBlocked": "Blocked by privacy authority",
+  "offlineStatus.unavailable": "Offline readiness unavailable",
+  "offlineStatus.initialization": "Initialization state",
+  "offlineStatus.available": "ASR initialization available",
+  "offlineStatus.privacy": "Privacy authority closed",
+  "offlineStatus.asrObserved": "ASR status observed at",
+  "offlineStatus.observed": "Response observed at",
+  "offlineStatus.notConfigured": "Not configured",
+  "offlineStatus.unverified": "Initialization not yet verified",
+  "offlineStatus.checking": "Checking initialization",
+  "offlineStatus.initialized": "Initialization observed ready",
+  "offlineStatus.initializationUnavailable": "Initialization unavailable",
+  "offlineStatus.stale": "Initialization observation expired",
+  "offlineStatus.stopped": "Initialization checks stopped",
+  "offlineStatus.disclaimer": "This is an initialization-only observation. It does not verify microphone or wake-word readiness, guarantee a future turn, or authorize prompt execution.",
   "accessStatus.heading": "Owner access configuration",
   "accessStatus.mode": "Access mode",
   "accessStatus.loopback": "Loopback only",
   "accessStatus.disclaimer": "This describes the composed owner app configuration, not a running-listener or network-reachability check. LAN access is not enabled.",
   "route.aiBudget": "AI & budget",
   "route.approvals": "Approvals",
   "route.audit": "Audit",
   "route.backups": "Backups",
   "route.family": "Family + memory",
   "route.home": "Home",
@@ -836,20 +853,37 @@ const hindiMessages: Record<MessageKey, string> = {
   "reachyStatus.configured": "कनेक्शन कॉन्फिगर किया गया",
   "reachyStatus.transport": "कनेक्शन तैयार",
   "reachyStatus.session": "प्रमाणित सत्र उपलब्ध",
   "reachyStatus.privacy": "गोपनीयता अधिकार बंद",
   "reachyStatus.notConfigured": "कनेक्शन कॉन्फिगर नहीं है",
   "reachyStatus.ready": "कनेक्शन और सत्र तैयार देखे गए",
   "reachyStatus.privacyBlocked": "गोपनीयता अधिकार द्वारा बंद",
   "reachyStatus.unavailable": "तैयारी अपुष्ट है",
   "reachyStatus.degraded": "कनेक्शन में समस्या है",
   "reachyStatus.disclaimer": "यह उस समय Core का अवलोकन है। यह आवाज, गति या भौतिक रोक सत्यापित नहीं करता और किसी इशारे की अनुमति नहीं देता।",
+  "offlineStatus.heading": "ऑफलाइन वाक् आरंभीकरण का अवलोकन",
+  "offlineStatus.ready": "ऑफलाइन आरंभीकरण तैयार देखा गया",
+  "offlineStatus.privacyBlocked": "गोपनीयता अधिकार द्वारा बंद",
+  "offlineStatus.unavailable": "ऑफलाइन तैयारी अनुपलब्ध है",
+  "offlineStatus.initialization": "आरंभीकरण की स्थिति",
+  "offlineStatus.available": "ASR आरंभीकरण उपलब्ध",
+  "offlineStatus.privacy": "गोपनीयता अधिकार बंद",
+  "offlineStatus.asrObserved": "ASR स्थिति के अवलोकन का समय",
+  "offlineStatus.observed": "प्रतिक्रिया के अवलोकन का समय",
+  "offlineStatus.notConfigured": "कॉन्फिगर नहीं है",
+  "offlineStatus.unverified": "आरंभीकरण अभी सत्यापित नहीं है",
+  "offlineStatus.checking": "आरंभीकरण की जांच जारी है",
+  "offlineStatus.initialized": "आरंभीकरण तैयार देखा गया",
+  "offlineStatus.initializationUnavailable": "आरंभीकरण अनुपलब्ध है",
+  "offlineStatus.stale": "आरंभीकरण का अवलोकन पुराना हो गया है",
+  "offlineStatus.stopped": "आरंभीकरण की जांच बंद है",
+  "offlineStatus.disclaimer": "यह केवल आरंभीकरण का अवलोकन है। यह माइक्रोफोन या सक्रियण शब्द की तैयारी सत्यापित नहीं करता, अगली बारी की गारंटी नहीं देता और प्रॉम्प्ट चलाने की अनुमति नहीं देता।",
   "accessStatus.heading": "मालिक पहुंच कॉन्फिगरेशन",
   "accessStatus.mode": "पहुंच का तरीका",
   "accessStatus.loopback": "केवल इसी मशीन से पहुंच",
   "accessStatus.disclaimer": "यह तैयार मालिक ऐप का कॉन्फिगरेशन बताता है, चालू नेटवर्क सेवा या नेटवर्क पहुंच की जांच नहीं। LAN पहुंच चालू नहीं है।",
   "route.aiBudget": "एआई और बजट",
   "route.approvals": "अनुमोदन",
   "route.audit": "ऑडिट",
   "route.backups": "बैकअप",
   "route.family": "परिवार और स्मृति",
   "route.home": "होम",

## tests/e2e/phase1-management.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/e2e/phase1-management.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/phase1-management.spec.ts
index 029e948..584bec0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/e2e/phase1-management.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/phase1-management.spec.ts
@@ -3,21 +3,21 @@ import {expect, test} from "@playwright/test";
 import type {ManagementViews} from "../../apps/admin/src/app";
 import {
   completePrivacyEffects,
   loginWithMockPasskey,
   mockAdminGet,
 } from "./admin-api-fixtures";
 
 type AccessConfigView = ManagementViews["access"];
 type ApprovalListView = ManagementViews["approvals"];
 type AuditListView = ManagementViews["audit"];
-type OfflineCapabilityView = ManagementViews["offline"];
+type OwnerOfflineStatusView = ManagementViews["offline"];
 type PrivacyApiView = ManagementViews["privacy"];
 type ReachyView = ManagementViews["reachy"];
 
 test("remaining Phase 1 management routes are privacy-safe and storage-free", async ({
   context,
   page,
 }) => {
   await mockAdminGet(page, "/api/v1/approvals", {
     items: [],
     next_cursor: null,
@@ -26,32 +26,38 @@ test("remaining Phase 1 management routes are privacy-safe and storage-free", as
     gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
     privacy_closed: false,
     transport_configured: true,
     transport_ready: true,
     authenticated_session_available: true,
     state: "ready",
     observed_at: "2026-08-27T09:00:00Z",
   } satisfies ReachyView);
   await mockAdminGet(page, "/api/v1/offline", {
     offline_asr_available: true,
+    initialization_state: "ready",
+    privacy_closed: false,
+    asr_observed_at: "2026-08-27T08:59:00Z",
     prompt_catalog_version: "guest-1",
     prompt_tests: [
-      {
-        catalog_version: "guest-1",
-        display_text: "Cloud STT remains disabled in offline test",
-        language: "en",
-        prompt_id: "guest_cloud_stt",
-      },
+      {prompt_id: "guest_cloud_stt", language: "en", catalog_version: "guest-1", display_text: "Cloud STT consent prompt."},
+      {prompt_id: "guest_cloud_stt", language: "hi", catalog_version: "guest-1", display_text: "Cloud STT Hindi consent prompt."},
+      {prompt_id: "guest_cloud_stt", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud STT Hinglish consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "en", catalog_version: "guest-1", display_text: "Cloud reasoning consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "hi", catalog_version: "guest-1", display_text: "Cloud reasoning Hindi consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud reasoning Hinglish consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "en", catalog_version: "guest-1", display_text: "Cloud TTS consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "hi", catalog_version: "guest-1", display_text: "Cloud TTS Hindi consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud TTS Hinglish consent prompt."},
     ],
     state: "ready",
-    updated_at: "2026-08-27T09:00:00Z",
-  } satisfies OfflineCapabilityView);
+    observed_at: "2026-08-27T09:00:00Z",
+  } satisfies OwnerOfflineStatusView);
   await mockAdminGet(page, "/api/v1/privacy", {
     edge_acknowledged: true,
     local_authority_closed: true,
     missing_acknowledgements: [],
     privacy_effects: completePrivacyEffects(),
     state: "active",
     updated_at: "2026-08-27T09:00:00Z",
   } satisfies PrivacyApiView);
   await mockAdminGet(page, "/api/v1/access", {
     access_mode: "loopback",

## docs/superpowers/specs/2026-09-21-owner-offline-readiness-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/docs/superpowers/specs/2026-09-21-owner-offline-readiness-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-owner-offline-readiness-design.md
index e69de29..38900c3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/docs/superpowers/specs/2026-09-21-owner-offline-readiness-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-owner-offline-readiness-design.md
@@ -0,0 +1,201 @@
+# Owner offline speech readiness
+
+## Scope and authority
+
+One cohesive Phase 1 increment: genuine noncapturing initialization of the exact
+selected local recognizer, owned refresh/stop lifecycle, authenticated GET-only
+projection, strict client and English/Hindi console display. This is not installed
+or home qualification, wake-word readiness, acoustic quality or permission to act.
+Full Phase 1 remains commissioned and incomplete after this increment.
+
+Small internal changes are preapproved. Preserve the existing isolated worktree
+and all earlier edits. No Git writes, new dependencies, installs/downloads,
+network/listener/browser/SSH/VPN/real robot/provider operations, audio capture,
+installed database, Keychain, credentials or commissioning. Run only existing
+offline tools and private synthetic fixtures. Do not execute native Vosk against
+installed models during implementation or verification.
+
+## Chosen approach and alternatives
+
+Use one container-owned initialization lifecycle. It probes the actual selected
+recognizer outside requests, retaining only a bounded-age observation. A status
+request never starts work. Registry/package inventory alone cannot prove native
+initialization. Probing inside GET would add model hashing, lock creation,
+temporary extraction and native allocation to requests. Retaining loaded models
+for subsequent turns would require a larger cache/concurrency redesign and is
+not selected. Existing per-turn behavior remains, sharing initialization code.
+
+The runtime producer can use existing governed activation locks and temporary
+ZIP extraction. These are explicitly producer effects, never GET effects. A
+successful observation means both language recognizers initialized and owned
+cleanup completed at that time; it is not a promise about a future allocation.
+
+## Shared initializer
+
+`VoskZipLocalAsrDecoder.verify_initialization(model: ActivatedModelPort) -> None`
+uses the same private context-managed initialization as `__call__`: retained
+archive descriptor, bounded extraction, runtime loading, `Model`, and
+`KaldiRecognizer` at the decoder's configured sample rate. Require the governed
+distribution version `vosk==0.3.44` in the shared runtime loader. A package/version
+check alone is never success. Initialization verification never invokes
+`SetWords`, `AcceptWaveform`, `FinalResult`, audio ingestion or recognition.
+
+`LocalAsrRecognizer.inspect_readiness() -> bool` is synchronous and worker-only.
+Reject invocation from a running asyncio event loop before activation. Return
+`False` only for an unsupported decoder (`type(_decode) is not
+VoskZipLocalAsrDecoder`). Otherwise acquire BOTH exact `OFFLINE_ASR_MODEL_IDS`
+(`vosk-small-en-us-0.15`, `vosk-small-hi-0.22`) with purpose `offline_command`,
+then initialize both through that same decoder. Close every acquired lease in
+reverse order even on partial acquisition, initialization or cleanup failure.
+Return exact `True` only after successful cleanup. Failures raise; preserve a
+primary failure and report cleanup failure without leaking model content.
+
+Release owned recognizer/model references before temporary directory cleanup;
+the decode caller must not retain its yielded recognizer beyond the scope.
+Do not claim forcible native termination or control of external references.
+Preserve existing recognition, confidence, grammar and audio-zeroization behavior.
+
+## Process-owned lifecycle
+
+Create `offline/readiness.py` with `OfflineAsrStatusLifecycle` and immutable,
+redacted `OfflineAsrStatusSnapshot`. Its public lifecycle/source methods are:
+
+```python
+def bind(self, recognizer: object | None) -> None: ...
+async def start(self) -> None: ...
+async def stop(self) -> None: ...
+def snapshot(self) -> OfflineAsrStatusSnapshot: ...
+def revalidate(self, snapshot: OfflineAsrStatusSnapshot) -> None: ...
+```
+
+Constructor takes the process clock (`now()` and `monotonic()`). Binding retains
+the exact selected recognizer, never a second default stack. Unsupported custom
+recognizers remain unverified; do not call an arbitrary object's inspection
+method. `bind()` changes the binding generation synchronously, invalidates old
+evidence and signals the already-owned worker. It starts no task. Loop ownership
+must reject cross-loop/cross-thread mutation once running. Same-loop late install
+and install-before-start both work. Binding after stop is rejected.
+
+The closed initialization states are `not_configured`, `unverified`, `checking`,
+`ready`, `unavailable`, `stale`, `stopped`. Unbound means not configured. A bound
+unsupported object means unverified. Only exact `LocalAsrRecognizer` plus
+successful inspection produces ready. Ordinary probe failure means unavailable;
+exceptions are not public status text. Capture wall time after probe AND cleanup.
+
+Use 300 seconds monotonic validity and refresh after 240 seconds. At refresh
+start, replace ready with checking; no old-ready fallback after failure or cancel.
+All ordinary completed probes (including failure/unsupported) wait for the next
+refresh or binding signal; no busy retry. No configured recognizer waits for bind.
+Reject invalid/nonfinite/negative/backwards clock observations. Wall-clock
+rollback cannot extend freshness or produce a future observation. Expiry projects
+stale while retaining the original source observation timestamp.
+
+One lifecycle task owns at most one thread probe. Stop invalidates immediately,
+prevents new probes, signals the task and drains the in-flight worker and cleanup.
+Caller cancellation must not detach the probe or allow late publication. Rebind
+while a probe runs retains worker ownership until completion, discards the old
+result and processes the new generation. Duplicate start fails; stop is safe
+before start and idempotent. No hard native timeout is promised. Source tokens
+bind the exact source instance, generation and observation identity: equal-looking,
+foreign, replaced, expired or tampered tokens do not pass revalidation.
+
+The snapshot exposes `state` and `asr_observed_at`; provenance fields stay private
+and redacted. A snapshot is an observation token, not a readiness authorization:
+a current stopped/not-configured/stale observation can be revalidated as that
+negative state. A ready token that expires before revalidation is rejected.
+
+## Container and read source
+
+`ProductionContainer` constructs one lifecycle from `core.clock`, starts it last
+after existing owned lifecycles, and stops/drains it before shared resources.
+Start failure cleanup includes it; concurrent stop prevents late startup and
+binding. It is not a new mandatory global readiness dependency. The successful
+`install_simulated_guest_app` commit binds exactly the recognizer supplied to
+the selected engine and workflow; failed composition publishes no binding.
+
+Create `bootstrap/owner_offline_sources.py` with exact frozen/redacted
+`OwnerOfflineReadSources(boundary, lifecycle, privacy_authority)`. Boundary is
+the same `OwnerApiBoundaryConfig` object as the Reachy/access source and owner
+app, lifecycle is the container's exact source, privacy is the same optional
+`PrivacyAuthorityStore`. `container.owner_offline_read_sources(boundary)` only
+assembles this bundle; it performs no observations or initialization. Both owner
+builders require `offline_read_sources`; mismatched boundaries/privacy sources
+fail before composition. No fabricated absent lifecycle defaults in production.
+
+## Public GET-only contract
+
+Add `OwnerOfflineStatusView` to `api/operational_read_dtos.py` and its existing
+registry. Change only GET `/api/v1/offline` response binding. Preserve the legacy
+`OfflineCapabilityView`, all mutation models, prepared-action contracts and POSTs.
+
+Exact required fields:
+
+| Field | Type / invariant |
+| --- | --- |
+| `state` | `ready`, `privacy_blocked`, `unavailable` |
+| `initialization_state` | the seven closed lifecycle states above |
+| `offline_asr_available` | strict boolean; true iff initialization ready AND privacy known |
+| `privacy_closed` | required boolean or null; unknown is not open |
+| `asr_observed_at` | strict aware UTC time of the retained source observation |
+| `observed_at` | strict aware UTC time of final synchronous response projection; >= ASR time |
+| `prompt_catalog_version` | exact `guest-1` |
+| `prompt_tests` | exact ordered `OFFLINE_PROMPT_TEST_REGISTRY` (nine entries) |
+
+Ready initialization with known privacy projects ready/open or
+privacy_blocked/closed; every other combination projects unavailable/false.
+Presentation metadata never establishes ASR readiness or prompt execution authority.
+No worker/generation IDs, paths, exception text, model content, audio or transcript.
+
+## Authenticated reader and terminal revalidation
+
+`OwnerOfflineReader` in `adapters/sqlcipher/owner_offline_views.py` uses the same
+production owner passkey authority and rollback-only async UoW pattern as other
+owner readers. Validate exact context, household, nonzero IDs, generations,
+loopback mode and UTC session bounds. Authorize before source observation and
+again after any awaited work; do not hold SQL transactions across worker waits.
+GET does not await or schedule the worker at all.
+
+Use an exact frozen, redacted internal `OwnerOfflineReadResult` in
+`api/owner_offline_read.py`, with a single synchronous
+`finalize: Callable[[], OwnerOfflineStatusView]` callback. The production reader
+captures the exact source token and privacy snapshot (process epoch and raw word,
+not just the closed bit). It validates before handing back the result. The route
+requires the exact envelope, performs its existing final awaited owner-context
+revalidation, then calls the finalizer with NO further await. The finalizer
+revalidates source/token/freshness and privacy observation, checks current session
+time and constructs the strict DTO with the final `observed_at`. Changes deny for
+retry; no partial data or broad exception-to-ready fallback. Ordinary errors map
+to the existing sanitized unavailable response; cancellation propagates. An
+unavailable privacy source can be represented as null only if it remains
+unavailable at both bracket reads; malformed privacy observations deny.
+Finalizers are single-use, including a failed attempt. Consuming one never grants
+the underlying source token external authority.
+
+The route validates exact returned DTO type and strict field reconstruction,
+including constructed/mutated objects. The envelope/callback is internal trusted
+dependency plumbing, never accepted from HTTP or serialized. Preserve all other
+owner route behavior. No unbounded per-request token cache.
+
+## Client and presentation
+
+Generate OpenAPI and TypeScript using existing tools. Match Python's complete
+field/state/time/registry validation in the runtime client; reject old GET shapes,
+extra fields, missing nulls, coercible booleans and contradictory states.
+
+An independent offline status card shows initialization state, privacy unknown
+when appropriate, ASR status observation time and response observation time in EN/HI. Explain
+that initialization is not microphone, wake-word or future-turn assurance.
+Keep Reachy status visible when offline fails and vice versa. Preserve existing
+paired-resource, capability, prompt registry, freshness and prepared-action gates.
+Do not enable mutations, add routes or treat ready as authorization.
+
+## Acceptance
+
+- [x] Shared initializer/inspection passes focused RED/GREEN, cleanup and regression tests.
+- [x] Owned lifecycle passes race/freshness/stop/cancellation tests with synthetic runtime.
+- [x] Strict GET contract/client and unchanged legacy schemas independently reviewed.
+- [ ] Container/source/reader/real synthetic authenticated HTTP integration passes.
+- [x] EN/HI independent UI and existing mutation gates pass console tests/types/lint/build.
+- [ ] Combined verification, generated drift, baseline preservation and independent final review pass.
+
+No acceptance box implies installation, physical Reachy or full Phase 1 completion.

## docs/superpowers/plans/2026-09-21-owner-offline-readiness.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/docs/superpowers/plans/2026-09-21-owner-offline-readiness.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-owner-offline-readiness.md
index e69de29..f3a5f70 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/docs/superpowers/plans/2026-09-21-owner-offline-readiness.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-owner-offline-readiness.md
@@ -0,0 +1,196 @@
+# Owner Offline Readiness Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.
+
+**Goal:** Connect a genuinely initialized, exact-recognizer-bound offline status source to authenticated owner GET and the EN/HI console.
+
+**Architecture:** A shared noncapturing initializer feeds one container-owned lifecycle worker. Reads capture exact source/privacy tokens and finalize synchronously after terminal owner revalidation; they never trigger native/model work. A strict GET-only model preserves legacy mutation contracts.
+
+**Tech Stack:** Existing Python 3.12/asyncio/Pydantic/SQLCipher/FastAPI, Vosk boundary, TypeScript/React/Vitest and current generators; no new dependency.
+
+## Global Constraints
+
+- Small internal changes are preapproved. Preserve the existing isolated worktree and all earlier edits.
+- No Git writes, new dependencies, installs/downloads, network/listener/browser/SSH/VPN/real robot/provider operations, audio capture, installed database, Keychain, credentials or commissioning.
+- Run only existing offline tools and private synthetic fixtures. Do not execute native Vosk against installed models during implementation or verification.
+- GET performs no model activation/import/extraction/initialization, worker scheduling, audio/recognition, prompt playback or mutation.
+- Use the exact selected recognizer, exact container lifecycle, exact app boundary and same optional privacy authority. No default/manifest substitute or fabricated readiness.
+- `vosk==0.3.44`, both exact `OFFLINE_ASR_MODEL_IDS`, and `OFFLINE_ASR_PURPOSE` remain governed; initialization shares decoder rate and extraction limits.
+- Ready validity is 300 monotonic seconds; all normal refresh/retry intervals are 240 seconds. Refresh publishes checking, never stale ready fallback.
+- Preserve legacy `OfflineCapabilityView`, mutation DTOs, POSTs, receipts, prepared-action and authorization gates.
+- No installed/home/full Phase 1 completion claim. All source edits use apply_patch; generated/mechanical formatting uses existing tools.
+
+## Execution and interfaces
+
+Controlling spec: `docs/superpowers/specs/2026-09-21-owner-offline-readiness-design.md`.
+Root fully read/reconciled the 309-line lifecycle proposal and contract file map.
+The spec deliberately chooses `OwnerOfflineStatusView`, `observed_at`, explicit
+initialization/privacy facts, 240-second failure retry, and revalidatable negative
+observations; proposal names/60-second retry/non-stopped-only check do not govern.
+
+Existing linked worktree is authoritative. Baseline `owner-offline-readiness`
+captured 345 dirty paths. Existing local ASR baseline: 95 pass, one inherited
+LangGraph deprecation. No commits/worktree creation/cleanup. All paths below are
+relative to this exact worktree, not the outer checkout.
+
+Tasks 1 and 3 are independent. Task 2 may prepare lifecycle tests during Task 1
+review; production follows accepted Task 1. Task 4 follows Tasks 2/3. Task 5 uses
+disjoint UI paths after Task 3 shape freezes. One owner per file; root owns Task 4
+unless explicitly handed off. Component review precedes acceptance.
+
+### Task 1: Shared noncapturing initializer and exact recognizer inspection
+
+**Files:** modify `apps/core/src/tuntun_core/offline/local_asr.py`,
+`tests/unit/offline/test_local_asr.py`, `tests/unit/offline/test_local_asr_defensive.py`;
+create `tests/unit/offline/test_local_asr_readiness.py`.
+
+**Interfaces:**
+```python
+def LocalAsrRecognizer.inspect_readiness(self) -> bool: ...
+def VoskZipLocalAsrDecoder.verify_initialization(self, model: ActivatedModelPort) -> None: ...
+@contextlib.contextmanager
+def VoskZipLocalAsrDecoder._initialized_recognizer(
+    self, model: ActivatedModelPort
+) -> Iterator[_VoskRecognizer]: ...
+```
+
+- [x] RED: add the unsupported-decoder test below. Use the real Vosk decoder with only the native loader mocked and tiny private ZIPs for positive/failure tests. Prove acquire-both-before-init, both configured-rate constructors, zero SetWords/audio/FinalResult/recognize calls, partial acquisition cleanup, first/second Model/Kaldi failure, all reverse closes attempted, temp cleanup failure and primary+cleanup failure. Add runtime distribution mismatch/missing tests without importing installed Vosk. Async direct inspection must reject before activation.
+
+```python
+def test_custom_decoder_has_no_initialization_evidence():
+    class Registry:
+        def require_activated(self, model_id, purpose):
+            raise AssertionError("unsupported decoder must not activate")
+    def decode(model, audio):
+        raise AssertionError("readiness must not decode")
+    recognizer = LocalAsrRecognizer(Registry(), decode)
+    assert recognizer.inspect_readiness() is False
+```
+
+- [x] Run `.venv/bin/pytest tests/unit/offline/test_local_asr_readiness.py -q --tb=short`; record missing-method/behavior RED, then implement. Shared initializer performs existing archive selection/import/extraction/native construction; both methods enter it. Keep optional SetWords/audio exclusively in `__call__`, releasing the caller's local recognizer reference in finally before context exit. Inspection rejects a running event loop, returns False for unsupported exact decoder before side effects, acquires both leases, initializes both, attempts every reverse close, preserves primary failure and returns True only after cleanup. Exact version check belongs in shared `_load_vosk_runtime`, not a separate probe loader.
+- [x] GREEN/regression: `.venv/bin/pytest tests/unit/offline/test_local_asr.py tests/unit/offline/test_local_asr_defensive.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short`; Ruff check/format and strict mypy on local_asr. Adapt runtime-import fakes for version metadata without weakening recognition assertions. Record commands/output/limits in `.superpowers/sdd/owner-offline-readiness-task-1-report.md`; freeze for independent spec/quality review.
+
+### Task 2: Owned bounded-age lifecycle and observation tokens
+
+**Files:** create `apps/core/src/tuntun_core/offline/readiness.py` and
+`tests/unit/offline/test_readiness.py`. Do not edit container in this task.
+
+**Consumes:** Task 1 exact inspection. **Produces:**
+```python
+type OfflineAsrInitializationState = Literal[
+    "not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"
+]
+class OfflineAsrStatusSnapshot:
+    state: OfflineAsrInitializationState
+    asr_observed_at: datetime
+class OfflineAsrStatusLifecycle:
+    def __init__(self, clock: ClockPort) -> None: ...
+    def bind(self, recognizer: object | None) -> None: ...
+    async def start(self) -> None: ...
+    async def stop(self) -> None: ...
+    def snapshot(self) -> OfflineAsrStatusSnapshot: ...
+    def revalidate(self, snapshot: OfflineAsrStatusSnapshot) -> None: ...
+```
+
+- [x] RED: fake UTC/monotonic clock and real owned thread coordinated by events, not sleeps. Test pre-start/late bind, unbound/unsupported, checking→ready, 240 refresh/300 expiry, refresh failure, no concurrent probe, rebind late-result suppression, duplicate start, stop-before-start/idempotence/repeated cancellation drain, cross-thread/loop bind rejection, foreign/equal-looking/tampered/expired tokens, wall/monotonic rollback/nonfinite. Bound every test wait and always release thread events in finally.
+
+```python
+source = OfflineAsrStatusLifecycle(clock)
+unbound = source.snapshot()
+assert unbound.state == "not_configured"
+source.revalidate(unbound)
+source.bind(object())
+with pytest.raises((RuntimeError, PermissionError)):
+    source.revalidate(unbound)
+assert source.snapshot().state == "unverified"
+```
+
+- [x] Implement one coordinator and at most one shielded retained executor future. Bind changes private observation authority and signals the existing event, never creates work. Only exact LocalAsrRecognizer is inspected. Worker publishes checking, awaits cleanup-complete result, validates generation, publishes ready/unverified/unavailable, then waits 240 seconds or binding event. New binding preempts wait, not native work. Snapshot is frozen/redacted with private source+observation provenance and strict shape validation. Stale derives without rewriting ASR time; revalidation compares current derived state/provenance, not public equality. Stop publishes stopped first and drains through caller cancellation; no unobserved future/task errors.
+- [x] Run `.venv/bin/pytest tests/unit/offline/test_readiness.py tests/unit/offline/test_local_asr_readiness.py -q --tb=short`, Ruff/format/strict mypy. Write Task 2 report with RED/GREEN and ownership proof; freeze for independent review.
+
+### Task 3: GET-only DTO, finalizer seam, strict client and generated contracts
+
+**Files:** 12-path contract set in `.superpowers/sdd/owner-offline-contract-file-map.md`,
+plus new `apps/core/src/tuntun_core/api/owner_offline_read.py`. Owns owner_reads.py
+and routes/owner_reads.py. UI files are Task 5, not this task.
+
+**Produces:**
+```python
+class OwnerOfflineStatusView(OwnerApiModel):
+    state: Literal["ready", "privacy_blocked", "unavailable"]
+    initialization_state: Literal["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"]
+    offline_asr_available: bool
+    privacy_closed: bool | None
+    asr_observed_at: UtcDatetime
+    observed_at: UtcDatetime
+    prompt_catalog_version: Literal["guest-1"]
+    prompt_tests: tuple[OfflinePromptOptionView, ...]
+@dataclass(frozen=True, slots=True, repr=False)
+class OwnerOfflineReadResult:
+    finalize: Callable[[], OwnerOfflineStatusView]
+type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OwnerOfflineReadResult]]
+```
+
+- [x] RED: capture legacy OfflineCapabilityView/prompt mutation schema hashes before change. Test seven states×privacy true/false/null, exact nine-entry registry/order/text, required null/strict bool/time/extra keys, unknown states/reverse times/old GET rejection. Route tests prove exact envelope/model checks, finalizer runs after owner revalidation, constructed/tampered DTO rejection, revoked owner never finalizes and cancellation propagates. Preserve authenticated fixtures.
+- [x] DTO validator computes `available = initialization_state == "ready" and privacy_closed is not None`; expected state unavailable if false, otherwise privacy_blocked iff closed, else ready. Enforce exact registry/ordered UTC times. Change only GET response binding. Specialized helper reads exact envelope, awaits existing owner revalidation, synchronously finalizes, exact/strict reconstructs the DTO, then returns without further await. Validate callable; redact repr; reject async finalizer results. Production callback single-use is Task 4, never a public token schema.
+- [x] Generate `.venv/bin/python scripts/generate_openapi.py --write && node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`. Match complete Python validation in runtime client, exercising real client.read with all malformed states. Preserve mutations/receipts/legacy schemas.
+- [x] Run mapped contract/app suites and focused client tests/type/lint. Explicitly report temporary Task 5 fixture type failures, never suppress them. Write Task 3 report; freeze independent review packet.
+
+### Task 4: Container/source ownership, authenticated reader and HTTP integration
+
+**Files:** create `apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py`,
+`apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py`; modify
+`bootstrap/container.py`, `bootstrap/owner_read_views.py`, `bootstrap/owner_mutations.py`
+under that same package. Create `tests/unit/api/test_owner_offline_sources.py`,
+`tests/integration/storage/test_owner_offline_views.py`, `tests/integration/test_owner_offline_http.py`.
+Update concrete builder fixtures found with `rg -l 'build_owner_read_ports|build_owner_profile_mutation_runtime' tests`, only required source arguments/unavailable count.
+Extend `tests/integration/identity/test_production_container_wiring.py` and existing
+container lifecycle order tests. One assigned worker owns all container edits.
+
+**Consumes:** accepted Tasks 1–3. **Produces:**
+```python
+@dataclass(frozen=True, slots=True, repr=False)
+class OwnerOfflineReadSources:
+    boundary: OwnerApiBoundaryConfig
+    lifecycle: OfflineAsrStatusLifecycle
+    privacy_authority: PrivacyAuthorityStore | None
+class OwnerOfflineReader:
+    def __init__(self, *, household_id: UUID,
+                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
+                 authority: OwnerMetadataAuthority, sources: OwnerOfflineReadSources): ...
+    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult: ...
+```
+
+- [ ] RED: exact/no-I/O source tests; same recognizer in linear/LangGraph/workflow binds only after successful install; pre-start/late install/stopped binding; stop drains before lower resources. Real synthetic SQLCipher/passkey authority and private native privacy tests cover invalid/revoked/wrong household context, rollback-only/no-DML, every projection row, stable ASR time, finalizer single use, source rebind/refresh/expiry/stop and privacy raw-word/epoch changes during final auth await, backward/session-expiry time. GET tripwires reject activation/import/extract/worker/recognize/playback/download/listener.
+- [ ] Add container-owned lifecycle slot/constructor/start/failure cleanup/stop. Bind immediately before installed-app assignment with no await; validate stopped/loop state before publication. Start last/stop first, no mandatory readiness dependency. `owner_offline_read_sources(boundary)` only assembles exact owned references. Both builders require source bundle and same boundary/privacy identity as Reachy/access before composition.
+- [ ] Reader follows existing exact-context/UTC/session/shared-passkey and rollback-only UoW pattern. Observe source/privacy after initial auth, authorize again, validate tokens, return single-use synchronous closure. Finalizer validates exact source token/current privacy epoch/raw word, checks current time/session, and constructs DTO. Unknown privacy stays null only when both observations unknown; malformed values deny. No per-request model work or retained token map.
+- [ ] Run focused source/reader/HTTP/container tests and every changed builder suite; report RED/GREEN, warnings, cancellation behavior and statics. Freeze independent review. Source count becomes 13/19 only after whole-increment acceptance; six unrelated ports stay unavailable.
+
+### Task 5: Independent EN/HI offline observation card
+
+**Files:** `apps/admin/src/operational-status-cards.tsx`,
+`apps/admin/src/operational-status-cards.test.tsx`, `apps/admin/src/app.tsx`,
+`apps/admin/src/i18n.ts`, `tests/e2e/phase1-management.spec.ts`.
+
+**Consumes:** generated OwnerOfflineStatusView from Task 3.
+
+- [x] RED: real DOM tests for ready/checking/stale/unsupported/stopped, unknown privacy, distinct ASR/response times, EN/HI copy, independent pending/error in both directions. Retain stale-gesture/prompt authority assertions; migrate both typed fixtures to nine exact canonical prompt entries.
+- [x] Implement `OfflineStatusCard({view, t})` with closed translated labels, explicit unknown privacy, both timestamps and initialization-only limitation. Render successful offline independently of Reachy. Keep mutations inside existing paired-ready/capability/freshness/registry/prepared-action gates; ready grants no authority.
+- [x] Run focused card/app/i18n, then full console once, whole TS/ESLint and private-output Vite. No browser/listener. Write Task 5 report and freeze independent review.
+
+### Task 6: Combined acceptance and preservation
+
+**Files:** spec/plan acceptance boxes and scratch checkpoint/reports; production
+only for independently reviewed defects with RED/GREEN.
+
+- [ ] Root combined backend covers all new tests, legacy/new contracts/OpenAPI/registry, owner app/changed builders, container lifecycle/composition and synthetic installed Guest PTT. Include all actual changed fixture suites; after freezes run once and poll same live handle.
+- [ ] Full console/types/lint/private Vite; changed Python Ruff/format/strict mypy; explicit generator `--check` and TS byte comparison. Record inherited warnings honestly.
+- [ ] Unique baseline-relative whole-increment diff/hash packet, independent final review, focused findings fixes/rereview, final source hashes and original345 preservation/unchanged HEAD/empty index. Close evidenced boxes/update recovery and leave full Phase 1 goal active.
+
+## Root self-review
+
+Coverage: initializer→1; lifecycle/freshness/drain→2; strict GET/terminal auth
+closure→3+4; exact stack/container ownership→4; UI/mutation preservation→5;
+whole proof→6. Names/fields match the spec. Private tokens do not enter generated
+API. Legacy schema hashes are separate from current GET routing. No new authority
+model or other major design change is needed for this internal increment.

## tests/integration/test_installed_guest_ptt_offline.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_installed_guest_ptt_offline.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
index 0c0a155..eacb7c2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_installed_guest_ptt_offline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
@@ -19,21 +19,24 @@ from uuid import uuid4
 
 import httpx
 import pytest
 from alembic import command
 from alembic.config import Config
 from alembic.script import ScriptDirectory
 from tuntun_contracts.base import canonical_bytes
 from tuntun_contracts.poc.framing import (
     ControlFrame,
     ControlKind,
+    ErrorPayload,
     PcmFrame,
+    PttControl,
+    PttErrorReason,
     PttInputMode,
     PttSessionOutcome,
 )
 from tuntun_core.adapters.keychain.provider import SECRET_IDS
 from tuntun_core.adapters.openai import client as openai_client
 from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
 from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime
 from tuntun_core.adapters.sqlcipher.connection import _registry_snapshot
 from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.bootstrap import container as container_module
@@ -57,37 +60,64 @@ from tuntun_core.services.providers.tts_activation import (
 )
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_testing.openai_runtime_identity import (
     TestProductionMacOSKeychainSecretProvider as FixtureKeychain,
 )
 from tuntun_testing.openai_runtime_identity import (
     installed_test_production_openai_runtime_identity,
 )
 
 from tests.fixtures import reachy_a05_commissioning as commissioning
-from tests.fixtures.offline_reachy_ptt import install_offline_ptt_boundary
+from tests.fixtures.offline_reachy_ptt import (
+    InMemoryPttProcess,
+    _BoundaryEdgeTransport,
+    install_offline_ptt_boundary,
+)
 from tests.integration.providers.test_route_authorization_once import _openai_review
 from tests.integration.providers.test_sql_cloud_activation_evidence_store import (
     _cloud_stt_evidence,
     _cloud_tts_evidence,
 )
 from tests.integration.test_installed_live_cloud_context_sql import (
     DEVICE_ID,
     HOUSEHOLD_ID,
     _seed_installed_scope,
 )
 
 NOW = datetime(2026, 9, 20, 4, tzinfo=UTC)
 PURPOSES = ["cloud_stt", "cloud_reasoning", "cloud_tts"]
 DATABASE_KEY = bytes([1]) * 32
 
 
+def _control_summary(frame: ControlFrame) -> tuple[str, str | None]:
+    payload = frame.control.payload
+    reason = payload.reason_code.value if isinstance(payload, ErrorPayload) else None
+    return frame.control.kind.value, reason
+
+
+@pytest.mark.parametrize("kind", [ControlKind.ERROR, ControlKind.ABORT])
+def test_ptt_failure_diagnostics_preserve_the_payload_reason(kind: ControlKind) -> None:
+    control = (
+        PttControl.error(uuid4(), PttErrorReason.SESSION_TIMEOUT)
+        if kind is ControlKind.ERROR
+        else PttControl.abort(uuid4(), PttErrorReason.SESSION_TIMEOUT)
+    )
+    frame = ControlFrame(turn_id=control.turn_id, sequence=1, control=control)
+    assert _control_summary(frame) == (kind.value, "session_timeout")
+
+
+def test_ptt_failure_diagnostics_omit_non_error_payloads() -> None:
+    control = PttControl.session_open(uuid4(), PttInputMode.CORE_TERMINAL_TOGGLE)
+    frame = ControlFrame(turn_id=control.turn_id, sequence=1, control=control)
+    assert _control_summary(frame) == ("session_open", None)
+
+
 @pytest.fixture
 def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
     def deny_external(*args: object, **kwargs: object) -> Any:
         raise AssertionError("offline rehearsal attempted external I/O")
 
     for name in ("connect", "connect_ex", "bind", "listen"):
         monkeypatch.setattr(socket.socket, name, deny_external)
     monkeypatch.setattr(socket, "getaddrinfo", deny_external)
     monkeypatch.setattr(subprocess, "Popen", deny_external)
     monkeypatch.setattr(asyncio, "create_subprocess_exec", deny_external)
@@ -134,21 +164,54 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
         background_tasks=[],
         factories=[],
         transports=[],
         clients=[],
         events=[],
         requests=[],
         presentations=[],
         decisions=[],
         activations=[],
         consent_snapshots=[],
+        control_trace=[],
     )
+    trace_origin: float | None = None
+
+    def trace_controls(direction: str, frames: list[ControlFrame | PcmFrame]) -> None:
+        nonlocal trace_origin
+        now = asyncio.get_running_loop().time()
+        if trace_origin is None:
+            trace_origin = now
+        for frame in frames:
+            if isinstance(frame, ControlFrame):
+                state.control_trace.append(
+                    (
+                        round(now - trace_origin, 6),
+                        direction,
+                        *_control_summary(frame),
+                    )
+                )
+
+    original_write = InMemoryPttProcess.write
+    original_send = _BoundaryEdgeTransport.send
+
+    async def write(process: InMemoryPttProcess, data: bytes) -> None:
+        before = len(process.core_frames)
+        await original_write(process, data)
+        trace_controls("core", process.core_frames[before:])
+
+    async def send(transport: _BoundaryEdgeTransport, frame: bytes) -> None:
+        before = len(transport._edge_frames)
+        await original_send(transport, frame)
+        trace_controls("edge", transport._edge_frames[before:])
+
+    monkeypatch.setattr(InMemoryPttProcess, "write", write)
+    monkeypatch.setattr(_BoundaryEdgeTransport, "send", send)
     monkeypatch.setattr(installed._SystemClock, "now", lambda self: state.now)
     monkeypatch.setattr(installed, "_installed_application_root", lambda: paths.root)
     monkeypatch.setattr(installed, "MacOSKeychainSecretProvider", FixtureKeychain)
     monkeypatch.setattr(
         live_cloud_bundle, "_resource_materialization_parent", lambda: resource_parent
     )
     monkeypatch.setattr(
         installed,
         "sys",
         SimpleNamespace(
@@ -568,21 +631,25 @@ def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
                         *state.background_tasks,
                         *state.boundary.edge_tasks,
                         *(asyncio.all_tasks() - preexisting_tasks),
                     }
                     for task in owned:
                         if not task.done():
                             task.cancel()
                     await asyncio.gather(*owned, return_exceptions=True)
 
     outcomes = asyncio.run(rehearse())
-    assert outcomes == [PttSessionOutcome.COMPLETED]
+    assert outcomes == [PttSessionOutcome.COMPLETED], {
+        "control_trace": state.control_trace,
+        "edge_outcomes": state.boundary.edge_outcomes,
+        "provider_requests": state.requests,
+    }
     assert len(state.containers) == len(state.factories) == len(state.clients) == 1
     assert state.presentations == state.decisions == PURPOSES
     assert state.activations[-1].observed_at > state.activations[-2].observed_at
     assert state.events[:3] == ["credential", "transport", "client"]
     assert len(state.consent_snapshots) >= 6
     assert len(set(state.consent_snapshots)) == 1
     assert state.requests == [
         ("POST", "/v1/audio/transcriptions", "gpt-transcribe", None),
         ("POST", "/v1/responses", "gpt-5.6-sol", False),
         ("POST", "/v1/audio/speech", "tts-1", None),
