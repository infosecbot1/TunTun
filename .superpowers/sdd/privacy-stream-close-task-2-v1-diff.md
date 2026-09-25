# privacy-stream-close incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/providers/output_pipeline.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/apps/core/src/tuntun_core/services/providers/output_pipeline.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/output_pipeline.py
index 833210b..e139029 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/apps/core/src/tuntun_core/services/providers/output_pipeline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/output_pipeline.py
@@ -4,20 +4,21 @@ from collections.abc import AsyncIterator
 from dataclasses import dataclass
 from datetime import datetime
 from typing import Any, Literal, Protocol, cast
 from unicodedata import category, name, normalize
 from uuid import UUID
 
 from tuntun_contracts.base import Commitment, Sensitivity, parse_contract_json
 from tuntun_contracts.budget import TtsUsageUnits
 from tuntun_contracts.provider import ProviderResponse, RouteAuthorization, RouteConsumption
 from tuntun_contracts.speech import AuthorizedSynthesisRequest, SpeechChunk
+from tuntun_core.services.providers._stream_cleanup import close_streams, join_cleanup
 from tuntun_core.services.providers.attempts import (
     AttemptTemplate,
     AuthorizationPreparer,
     RetryPolicy,
 )
 from tuntun_core.services.providers.consent_guard import ConsentEvidence
 from tuntun_core.services.providers.output_validator import AssistantTurn
 from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
 from tuntun_core.services.providers.tts_wire import build_openai_tts_wire_request
 
@@ -235,23 +236,21 @@ class BoundedSentenceSegmenter:
                 remaining = remaining[boundary:].strip()
             if not segment or len(segment) > max_chars:
                 raise ValueError("assistant output segment boundary")
             segments.append(segment)
         return tuple(segments)
 
     @classmethod
     def _preferred_boundary(cls, text: str, maximum: int) -> int:
         sentence_boundary = 0
         for index, character in enumerate(text[:maximum], start=1):
-            if character in cls._TERMINATORS and (
-                index == len(text) or text[index].isspace()
-            ):
+            if character in cls._TERMINATORS and (index == len(text) or text[index].isspace()):
                 sentence_boundary = index
         if sentence_boundary:
             return sentence_boundary
         whitespace_boundary = max(
             (index for index in range(1, maximum + 1) if text[index - 1].isspace()),
             default=0,
         )
         if whitespace_boundary:
             return whitespace_boundary
         boundary = maximum
@@ -423,27 +422,31 @@ class OutputPipeline:
                 raise PermissionError("tts_segment_evidence_mismatch")
 
             def invoke(
                 route: RouteAuthorization,
                 _consumption: RouteConsumption,
                 request_attempt: TtsSegmentAttempt = attempt,
             ) -> AsyncIterator[SpeechChunk]:
                 request = request_attempt.bind(route)
                 return cast(AsyncIterator[SpeechChunk], self._tts.synthesize(request))
 
-            async for chunk in self._attempt_runner.stream(
+            stream = self._attempt_runner.stream(
                 attempt.template,
                 RetryPolicy(max_attempts=2, base_delay_ms=1),
                 invoke,
                 prepare_authorization=attempt.authorization_preparer,
-            ):
-                yield chunk
+            )
+            try:
+                async for chunk in stream:
+                    yield chunk
+            finally:
+                await join_cleanup(close_streams(stream))
 
 
 def _require_tts_consent_evidence(
     candidate: object,
     *,
     context: OutputContext,
     checked_at: object,
 ) -> tuple[UUID, ...]:
     if (
         type(candidate) is not tuple

## tests/integration/providers/test_output_stream_cleanup.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/tests/integration/providers/test_output_stream_cleanup.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_output_stream_cleanup.py
index e69de29..917d19f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/tests/integration/providers/test_output_stream_cleanup.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_output_stream_cleanup.py
@@ -0,0 +1,229 @@
+from __future__ import annotations
+
+import asyncio
+from collections.abc import AsyncGenerator
+
+import pytest
+from tuntun_contracts.speech import SpeechChunk
+
+from tests.integration.providers.test_output_pipeline import (
+    output_pipeline_case as _output_pipeline_case,
+)
+
+
+@pytest.fixture(name="output_pipeline_case")
+def _actual_pipeline_case():
+    return _output_pipeline_case.__wrapped__()
+
+
+def _retain_actual_streams(pipeline, monkeypatch: pytest.MonkeyPatch):
+    runners: list[AsyncGenerator[SpeechChunk, None]] = []
+    sources: list[AsyncGenerator[SpeechChunk, None]] = []
+    original_runner = pipeline._attempt_runner.stream  # noqa: SLF001
+    original_source = pipeline._tts.synthesize  # noqa: SLF001
+
+    def record_runner(*args, **kwargs):
+        stream = original_runner(*args, **kwargs)
+        runners.append(stream)
+        return stream
+
+    def record_source(*args, **kwargs):
+        stream = original_source(*args, **kwargs)
+        sources.append(stream)
+        return stream
+
+    monkeypatch.setattr(pipeline._attempt_runner, "stream", record_runner)  # noqa: SLF001
+    monkeypatch.setattr(pipeline._tts, "synthesize", record_source)  # noqa: SLF001
+    return runners, sources
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("exit_point", ("payload", "final", "injected_error"))
+async def test_outer_exit_joins_actual_nested_streams(
+    output_pipeline_case, monkeypatch: pytest.MonkeyPatch, exit_point: str
+) -> None:
+    pipeline, _, response, route, context, budget, attempts = output_pipeline_case
+    runners, sources = _retain_actual_streams(pipeline, monkeypatch)
+    validated = await pipeline.validate(response, route)
+    outer = pipeline.synthesize(validated, context)
+    try:
+        assert (await anext(outer)).pcm
+        if exit_point == "final":
+            assert (await anext(outer)).final
+        if exit_point == "injected_error":
+            with pytest.raises(RuntimeError, match="consumer failed"):
+                await outer.athrow(RuntimeError("consumer failed"))
+        else:
+            await outer.aclose()
+
+        assert len(runners) == len(sources) == 1
+        assert runners[0].ag_frame is None
+        assert sources[0].ag_frame is None
+        assert len(budget.reservation_ids) == 1
+        assert len(budget.terminal_pairs) == len(attempts.completed) == 1
+        assert attempts.all_completions_after_budget_commit(budget)
+    finally:
+        await outer.aclose()
+        for stream in (*runners, *sources):
+            await stream.aclose()
+
+
+@pytest.mark.asyncio
+async def test_pipeline_finishes_previous_real_stream_before_next_segment(
+    output_pipeline_case, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    pipeline, captures, response, route, context, budget, attempts = output_pipeline_case
+    original_source = pipeline._tts.synthesize  # noqa: SLF001
+
+    def check_previous_owner(request):
+        assert all(stream.ag_frame is None for stream in runners[:-1])
+        assert all(stream.ag_frame is None for stream in sources)
+        assert len(budget.terminal_pairs) == len(attempts.completed) == len(sources)
+        return original_source(request)
+
+    monkeypatch.setattr(pipeline._tts, "synthesize", check_previous_owner)  # noqa: SLF001
+    runners, sources = _retain_actual_streams(pipeline, monkeypatch)
+    validated = await pipeline.validate(response, route)
+    outer = pipeline.synthesize(validated, context)
+    try:
+        chunks = [chunk async for chunk in outer]
+        assert sum(chunk.final for chunk in chunks) == 3
+        assert len(runners) == len(sources) == 3
+        assert all(stream.ag_frame is None for stream in (*runners, *sources))
+        assert len(budget.terminal_pairs) == len(attempts.completed) == 3
+        assert captures.output_dlp_calls == captures.tts_consent_checks == 3
+    finally:
+        await outer.aclose()
+        for stream in (*runners, *sources):
+            await stream.aclose()
+
+
+@pytest.mark.asyncio
+async def test_unstarted_outer_close_acquires_no_inner_stream(
+    output_pipeline_case, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    pipeline, captures, response, route, context, budget, attempts = output_pipeline_case
+    runners, sources = _retain_actual_streams(pipeline, monkeypatch)
+    validated = await pipeline.validate(response, route)
+    outer = pipeline.synthesize(validated, context)
+    await outer.aclose()
+    assert runners == sources == []
+    assert budget.reservation_ids == attempts.completed == []
+    assert captures.output_dlp_calls == captures.tts_consent_checks == 0
+
+
+async def _cancel_twice_while_pending(task: asyncio.Task[None]) -> None:
+    for _ in range(2):
+        assert task.cancel()
+        scheduled = asyncio.Event()
+        asyncio.get_running_loop().call_soon(scheduled.set)
+        await scheduled.wait()
+        assert not task.done()
+
+
+@pytest.mark.asyncio
+async def test_outer_close_joins_source_and_accounting_despite_repeated_cancellation(
+    output_pipeline_case, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    pipeline, _, response, route, context, budget, attempts = output_pipeline_case
+    close_started, allow_close = asyncio.Event(), asyncio.Event()
+    settle_started, allow_settle = asyncio.Event(), asyncio.Event()
+    events: list[str] = []
+    original_settle = budget.settle
+
+    def gated_source(request):
+        async def source():
+            try:
+                await budget.mark_sent(
+                    request.route.budget_reservation_id, request.route.attempt_id
+                )
+                yield SpeechChunk(
+                    request_id=request.request_id, sequence=0, pcm=b"pcm", final=False
+                )
+            finally:
+                events.append("close_entered")
+                close_started.set()
+                await allow_close.wait()
+                events.append("closed")
+
+        return source()
+
+    async def gated_settle(request):
+        events.append("settle_entered")
+        settle_started.set()
+        await allow_settle.wait()
+        result = await original_settle(request)
+        events.append("settled")
+        return result
+
+    monkeypatch.setattr(pipeline._tts, "synthesize", gated_source)  # noqa: SLF001
+    monkeypatch.setattr(budget, "settle", gated_settle)
+    runners, sources = _retain_actual_streams(pipeline, monkeypatch)
+    validated = await pipeline.validate(response, route)
+    outer = pipeline.synthesize(validated, context)
+    closing: asyncio.Task[None] | None = None
+    try:
+        assert (await anext(outer)).pcm
+        closing = asyncio.create_task(outer.aclose())
+        await asyncio.wait_for(close_started.wait(), timeout=2)
+        await _cancel_twice_while_pending(closing)
+        assert events == ["close_entered"]
+        assert not budget.terminal_pairs and not attempts.completed
+        allow_close.set()
+        await asyncio.wait_for(settle_started.wait(), timeout=2)
+        await _cancel_twice_while_pending(closing)
+        assert events == ["close_entered", "closed", "settle_entered"]
+        assert not budget.terminal_pairs and not attempts.completed
+        allow_settle.set()
+        with pytest.raises(asyncio.CancelledError):
+            await asyncio.wait_for(closing, timeout=2)
+        assert events == ["close_entered", "closed", "settle_entered", "settled"]
+        assert all(stream.ag_frame is None for stream in (*runners, *sources))
+        assert len(runners) == len(sources) == len(budget.reservation_ids) == 1
+        assert len(budget.terminal_pairs) == len(attempts.completed) == 1
+        assert attempts.all_completions_after_budget_commit(budget)
+    finally:
+        allow_close.set()
+        allow_settle.set()
+        if closing is not None:
+            await asyncio.wait_for(asyncio.gather(closing, return_exceptions=True), timeout=2)
+        await outer.aclose()
+        for stream in (*runners, *sources):
+            await stream.aclose()
+
+
+@pytest.mark.asyncio
+async def test_outer_close_failure_cannot_publish_completion_or_start_next_segment(
+    output_pipeline_case, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    pipeline, _, response, route, context, budget, attempts = output_pipeline_case
+
+    def failing_close_source(request):
+        async def source():
+            try:
+                await budget.mark_sent(
+                    request.route.budget_reservation_id, request.route.attempt_id
+                )
+                yield SpeechChunk(
+                    request_id=request.request_id, sequence=0, pcm=b"pcm", final=False
+                )
+            finally:
+                raise RuntimeError("source close failed")
+
+        return source()
+
+    monkeypatch.setattr(pipeline._tts, "synthesize", failing_close_source)  # noqa: SLF001
+    runners, sources = _retain_actual_streams(pipeline, monkeypatch)
+    validated = await pipeline.validate(response, route)
+    outer = pipeline.synthesize(validated, context)
+    try:
+        assert (await anext(outer)).pcm
+        with pytest.raises(RuntimeError, match="source close failed"):
+            await outer.aclose()
+        assert len(runners) == len(sources) == len(budget.reservation_ids) == 1
+        assert not budget.terminal_pairs and not attempts.completed
+        assert all(stream.ag_frame is None for stream in (*runners, *sources))
+    finally:
+        await outer.aclose()
+        for stream in (*runners, *sources):
+            await stream.aclose()
