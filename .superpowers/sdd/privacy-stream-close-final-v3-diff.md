# privacy-stream-close incremental review final-v3

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/providers/attempts.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/apps/core/src/tuntun_core/services/providers/attempts.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/attempts.py
index cf97f67..7591309 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/apps/core/src/tuntun_core/services/providers/attempts.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/attempts.py
@@ -1,33 +1,33 @@
 from __future__ import annotations
 
 import asyncio
 from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Mapping
 from dataclasses import dataclass, replace
 from datetime import datetime
-from inspect import isawaitable
-from typing import Any, Literal, TypeVar, cast
+from typing import Any, Literal, Never, TypeVar, cast
 from uuid import UUID, uuid4
 
 from tuntun_contracts.base import Commitment, Sensitivity
 from tuntun_contracts.budget import (
     BudgetReservationRequest,
     BudgetSettlementRequest,
     TransportProof,
     UsageUnits,
 )
 from tuntun_contracts.provider import (
     RouteAuthorization,
     RouteAuthorizationRequest,
     RouteConsumption,
 )
 from tuntun_contracts.speech import SpeechChunk
+from tuntun_core.services.providers._stream_cleanup import close_streams, join_cleanup
 from tuntun_core.services.providers.gateway import (
     ProviderNotSentCancellation,
     ProviderNotSentError,
 )
 from tuntun_core.services.providers.route_verifier import (
     authorization_from_request,
     verify_route_consumption,
 )
 from tuntun_core.services.resilience import CircuitBreaker, CircuitBreakerPermit, ProviderCircuitKey
 
@@ -141,20 +141,27 @@ AuthorizationPreparer = Callable[[AttemptAuthorizationContext], Awaitable[UUID]]
 class _AttemptState:
     route: RouteAuthorization
     consumption: RouteConsumption
     turn_id: UUID
     reservation_id: UUID
     attempt_id: UUID
     tracked: bool
     terminalized: bool = False
 
 
+@dataclass(frozen=True, slots=True)
+class _StreamOutcome:
+    kind: Literal["success", "not_sent", "transient", "cancelled", "failure"]
+    error: BaseException | None = None
+    evidence_code: str | None = None
+
+
 class AttemptRunner:
     def __init__(
         self,
         authority: Any,
         budget: Any,
         turn_attempts: Any,
         clock: Any,
         *,
         pre_reservation_authorizer: Callable[[AttemptTemplate], Awaitable[None]] | None = None,
         provider_circuit_breakers: Mapping[ProviderCircuitKey, CircuitBreaker] | None = None,
@@ -263,146 +270,314 @@ class AttemptRunner:
                 state = await self._prepare_attempt(
                     template,
                     prepare_authorization=prepare_authorization,
                     prepared_receipt_ids=prepared_receipt_ids,
                 )
             except BaseException:
                 await self._record_provider_abort(permit)
                 raise
             first_payload_sent = False
             expected_sequence = 0
+            source: object | None = None
+            iterator: AsyncIterator[SpeechChunk] | None = None
             try:
-                stream = invoke(state.route, state.consumption)
-            except ProviderNotSentCancellation as error:
-                try:
-                    await self._handle_not_sent(state, error)
-                finally:
-                    await self._record_provider_abort(permit)
-                raise error.cause from None
-            except ProviderNotSentError as error:
-                try:
-                    await self._handle_not_sent(state, error)
-                finally:
-                    await self._record_provider_abort(permit)
-                raise error.cause from None
-            except TransientProviderError as error:
-                terminal = await self._terminalize_transient(state, error)
-                await self._record_provider_transient_failure(permit)
-                if (
-                    error.disposition == "never_sent"
-                    and terminal == "released"
-                    and self._retryable(error)
-                    and attempt_index + 1 < policy.max_attempts
+                source = invoke(state.route, state.consumption)
+                iterator = source.__aiter__()
+            except BaseException as error:
+                outcome = self._stream_error_outcome(error)
+                terminal = await join_cleanup(
+                    self._finish_stream_attempt(state, permit, source, iterator, outcome)
+                )
+                if self._should_retry_stream(
+                    outcome,
+                    terminal,
+                    first_payload_sent=False,
+                    attempt_index=attempt_index,
+                    policy=policy,
                 ):
                     await self._delay(policy, attempt_index)
                     attempt_index += 1
                     continue
-                raise
-            except BaseException as error:
-                await self._release_or_settle(state, type(error).__name__)
-                await self._record_provider_non_transient(permit)
-                raise
+                self._raise_stream_outcome(outcome)
 
-            iterator = stream.__aiter__()
             while True:
+                read_outcome: _StreamOutcome | None
                 try:
                     chunk = await iterator.__anext__()
                 except StopAsyncIteration as error:
-                    await self._aclose(iterator)
-                    await self._release_or_settle(state, "stream_closed_without_terminal")
-                    await self._record_provider_non_transient(permit)
-                    raise RuntimeError("provider_stream_missing_terminal_chunk") from error
-                except ProviderNotSentCancellation as error:
-                    try:
-                        await self._handle_not_sent(state, error)
-                    finally:
-                        await self._record_provider_abort(permit)
-                    raise error.cause from None
-                except ProviderNotSentError as error:
-                    try:
-                        await self._handle_not_sent(state, error)
-                    finally:
-                        await self._record_provider_abort(permit)
-                    raise error.cause from None
-                except TransientProviderError as error:
-                    terminal = await self._terminalize_transient(state, error)
-                    await self._record_provider_transient_failure(permit)
-                    if (
-                        not first_payload_sent
-                        and error.disposition == "never_sent"
-                        and terminal == "released"
-                        and self._retryable(error)
-                        and attempt_index + 1 < policy.max_attempts
+                    missing = RuntimeError("provider_stream_missing_terminal_chunk")
+                    missing.__cause__ = error
+                    read_outcome = _StreamOutcome(
+                        "failure",
+                        missing,
+                        "stream_closed_without_terminal",
+                    )
+                except BaseException as error:
+                    read_outcome = self._stream_error_outcome(error)
+                else:
+                    read_outcome = None
+
+                if read_outcome is not None:
+                    terminal = await join_cleanup(
+                        self._finish_stream_attempt(
+                            state,
+                            permit,
+                            source,
+                            iterator,
+                            read_outcome,
+                        )
+                    )
+                    if self._should_retry_stream(
+                        read_outcome,
+                        terminal,
+                        first_payload_sent=first_payload_sent,
+                        attempt_index=attempt_index,
+                        policy=policy,
                     ):
-                        await self._aclose(iterator)
                         await self._delay(policy, attempt_index)
                         attempt_index += 1
                         break
-                    raise
-                except (asyncio.CancelledError, GeneratorExit):
-                    await self._release_or_settle(state, "stream_cancelled")
-                    await self._record_provider_abort(permit)
-                    raise
-                except BaseException as error:
-                    await self._release_or_settle(state, type(error).__name__)
-                    await self._record_provider_non_transient(permit)
-                    raise
+                    self._raise_stream_outcome(read_outcome)
 
                 if type(chunk) is not SpeechChunk:
-                    await self._release_or_settle(state, "invalid_speech_chunk")
-                    await self._record_provider_non_transient(permit)
-                    raise TypeError("invalid speech chunk")
+                    outcome = _StreamOutcome(
+                        "failure",
+                        TypeError("invalid speech chunk"),
+                        "invalid_speech_chunk",
+                    )
+                    await join_cleanup(
+                        self._finish_stream_attempt(
+                            state,
+                            permit,
+                            source,
+                            iterator,
+                            outcome,
+                        )
+                    )
+                    self._raise_stream_outcome(outcome)
                 if chunk.request_id != template.request_id or chunk.sequence != expected_sequence:
-                    await self._release_or_settle(state, "speech_chunk_sequence_mismatch")
-                    await self._record_provider_non_transient(permit)
-                    raise ValueError("speech chunk sequence mismatch")
+                    outcome = _StreamOutcome(
+                        "failure",
+                        ValueError("speech chunk sequence mismatch"),
+                        "speech_chunk_sequence_mismatch",
+                    )
+                    await join_cleanup(
+                        self._finish_stream_attempt(
+                            state,
+                            permit,
+                            source,
+                            iterator,
+                            outcome,
+                        )
+                    )
+                    self._raise_stream_outcome(outcome)
                 expected_sequence += 1
                 if chunk.final:
                     if chunk.pcm or not first_payload_sent:
-                        await self._aclose(iterator)
-                        await self._release_or_settle(state, "invalid_terminal_speech_chunk")
-                        await self._record_provider_non_transient(permit)
-                        raise ValueError("invalid terminal speech chunk")
+                        outcome = _StreamOutcome(
+                            "failure",
+                            ValueError("invalid terminal speech chunk"),
+                            "invalid_terminal_speech_chunk",
+                        )
+                        await join_cleanup(
+                            self._finish_stream_attempt(
+                                state,
+                                permit,
+                                source,
+                                iterator,
+                                outcome,
+                            )
+                        )
+                        self._raise_stream_outcome(outcome)
                     try:
                         extra = await iterator.__anext__()
                     except StopAsyncIteration:
                         pass
+                    except BaseException as error:
+                        outcome = self._stream_error_outcome(error)
+                        await join_cleanup(
+                            self._finish_stream_attempt(
+                                state,
+                                permit,
+                                source,
+                                iterator,
+                                outcome,
+                            )
+                        )
+                        self._raise_stream_outcome(outcome)
                     else:
                         del extra
-                        await self._aclose(iterator)
-                        await self._release_or_settle(state, "duplicate_terminal_speech_chunk")
-                        await self._record_provider_non_transient(permit)
-                        raise RuntimeError("provider_stream_extra_after_terminal")
-                    await self._settle(state)
-                    await self._record_provider_success(permit)
-                    try:
-                        yield chunk
-                    finally:
-                        await self._aclose(iterator)
+                        outcome = _StreamOutcome(
+                            "failure",
+                            RuntimeError("provider_stream_extra_after_terminal"),
+                            "duplicate_terminal_speech_chunk",
+                        )
+                        await join_cleanup(
+                            self._finish_stream_attempt(
+                                state,
+                                permit,
+                                source,
+                                iterator,
+                                outcome,
+                            )
+                        )
+                        self._raise_stream_outcome(outcome)
+                    await join_cleanup(
+                        self._finish_stream_attempt(
+                            state,
+                            permit,
+                            source,
+                            iterator,
+                            _StreamOutcome("success"),
+                        )
+                    )
+                    yield chunk
                     return
                 if not chunk.pcm:
-                    await self._release_or_settle(state, "empty_nonterminal_speech_chunk")
-                    await self._record_provider_non_transient(permit)
-                    raise ValueError("empty nonterminal speech chunk")
+                    outcome = _StreamOutcome(
+                        "failure",
+                        ValueError("empty nonterminal speech chunk"),
+                        "empty_nonterminal_speech_chunk",
+                    )
+                    await join_cleanup(
+                        self._finish_stream_attempt(
+                            state,
+                            permit,
+                            source,
+                            iterator,
+                            outcome,
+                        )
+                    )
+                    self._raise_stream_outcome(outcome)
                 first_payload_sent = True
                 try:
                     yield chunk
-                except (asyncio.CancelledError, GeneratorExit):
-                    await self._aclose(iterator)
-                    await self._release_or_settle(state, "stream_cancelled_after_payload")
-                    await self._record_provider_abort(permit)
-                    raise
-            else:
-                return
+                except BaseException as error:
+                    outcome = self._stream_error_outcome(
+                        error,
+                        cancellation_evidence="stream_cancelled_after_payload",
+                    )
+                    await join_cleanup(
+                        self._finish_stream_attempt(state, permit, source, iterator, outcome)
+                    )
+                    self._raise_stream_outcome(outcome)
             continue
         raise RuntimeError("retry policy exhausted")
 
+    @staticmethod
+    def _stream_error_outcome(
+        error: BaseException,
+        *,
+        cancellation_evidence: str = "stream_cancelled",
+    ) -> _StreamOutcome:
+        if isinstance(error, (ProviderNotSentCancellation, ProviderNotSentError)):
+            return _StreamOutcome("not_sent", error)
+        if isinstance(error, TransientProviderError):
+            return _StreamOutcome("transient", error)
+        if isinstance(error, (asyncio.CancelledError, GeneratorExit)):
+            return _StreamOutcome("cancelled", error, cancellation_evidence)
+        return _StreamOutcome("failure", error, type(error).__name__)
+
+    def _should_retry_stream(
+        self,
+        outcome: _StreamOutcome,
+        terminal: str,
+        *,
+        first_payload_sent: bool,
+        attempt_index: int,
+        policy: RetryPolicy,
+    ) -> bool:
+        if outcome.kind != "transient":
+            return False
+        error = cast(TransientProviderError, outcome.error)
+        return (
+            not first_payload_sent
+            and error.disposition == "never_sent"
+            and terminal == "released"
+            and self._retryable(error)
+            and attempt_index + 1 < policy.max_attempts
+        )
+
+    @staticmethod
+    def _raise_stream_outcome(outcome: _StreamOutcome) -> Never:
+        if outcome.kind == "not_sent":
+            not_sent_error = cast(
+                ProviderNotSentCancellation | ProviderNotSentError,
+                outcome.error,
+            )
+            raise not_sent_error.cause from None
+        outcome_error = outcome.error
+        if outcome_error is None:
+            raise AssertionError("stream outcome missing error")
+        raise outcome_error
+
+    @staticmethod
+    def _retain_stream_error_context(
+        primary: BaseException,
+        secondary: BaseException,
+    ) -> None:
+        current = primary
+        seen = {id(primary)}
+        while True:
+            linked = current.__cause__ or current.__context__
+            if linked is None or id(linked) in seen:
+                break
+            seen.add(id(linked))
+            current = linked
+        current.__context__ = secondary
+
+    async def _finish_stream_attempt(
+        self,
+        state: _AttemptState,
+        permit: CircuitBreakerPermit | None,
+        source: object | None,
+        iterator: object | None,
+        outcome: _StreamOutcome,
+    ) -> str:
+        try:
+            await close_streams(iterator, source)
+        except BaseException as close_error:
+            try:
+                await self._record_provider_abort(permit)
+            except BaseException as abort_error:
+                self._retain_stream_error_context(close_error, abort_error)
+            if outcome.error is not None:
+                self._retain_stream_error_context(close_error, outcome.error)
+            raise
+
+        if outcome.kind == "success":
+            await self._settle(state)
+            await self._record_provider_success(permit)
+            return "settled"
+        if outcome.kind == "not_sent":
+            not_sent_error = cast(
+                ProviderNotSentCancellation | ProviderNotSentError,
+                outcome.error,
+            )
+            try:
+                await self._handle_not_sent(state, not_sent_error)
+            finally:
+                await self._record_provider_abort(permit)
+            return "terminal"
+        if outcome.kind == "transient":
+            transient_error = cast(TransientProviderError, outcome.error)
+            terminal = await self._terminalize_transient(state, transient_error)
+            await self._record_provider_transient_failure(permit)
+            return terminal
+        if outcome.kind == "cancelled":
+            await self._release_or_settle(state, cast(str, outcome.evidence_code))
+            await self._record_provider_abort(permit)
+        else:
+            await self._release_or_settle(state, cast(str, outcome.evidence_code))
+            await self._record_provider_non_transient(permit)
+        return "terminal"
+
     async def _prepare_attempt(
         self,
         template: AttemptTemplate,
         *,
         prepare_authorization: AuthorizationPreparer | None,
         prepared_receipt_ids: set[UUID],
     ) -> _AttemptState:
         if self._pre_reservation_authorizer is not None:
             await self._pre_reservation_authorizer(template)
         attempt_id = uuid4()
@@ -682,40 +857,11 @@ class AttemptRunner:
         if permit is not None:
             await permit.record_aborted()
 
     @staticmethod
     async def _delay(policy: RetryPolicy, attempt_index: int) -> None:
         if policy.base_delay_ms:
             await asyncio.sleep((policy.base_delay_ms / 1_000) * (2**attempt_index))
 
     @staticmethod
     async def _shield_terminal(awaitable: Coroutine[Any, Any, None]) -> None:
-        task: asyncio.Task[None] = asyncio.create_task(awaitable)
-        cancellation: asyncio.CancelledError | None = None
-        while not task.done():
-            try:
-                await asyncio.shield(task)
-            except asyncio.CancelledError as error:
-                if cancellation is None:
-                    cancellation = error
-        task.result()
-        if cancellation is not None:
-            raise cancellation
-
-    @staticmethod
-    async def _aclose(iterator: AsyncIterator[SpeechChunk]) -> None:
-        close = getattr(iterator, "aclose", None)
-        if close is not None:
-            result = close()
-            if not isawaitable(result):
-                raise TypeError("invalid async close")
-            task: asyncio.Future[None] = asyncio.ensure_future(cast(Awaitable[None], result))
-            cancellation: asyncio.CancelledError | None = None
-            while not task.done():
-                try:
-                    await asyncio.shield(task)
-                except asyncio.CancelledError as error:
-                    if cancellation is None:
-                        cancellation = error
-            task.result()
-            if cancellation is not None:
-                raise cancellation
+        await join_cleanup(awaitable)

## apps/core/src/tuntun_core/services/providers/_stream_cleanup.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/apps/core/src/tuntun_core/services/providers/_stream_cleanup.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/_stream_cleanup.py
index e69de29..8c25b4b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/apps/core/src/tuntun_core/services/providers/_stream_cleanup.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/_stream_cleanup.py
@@ -0,0 +1,57 @@
+from __future__ import annotations
+
+import asyncio
+from collections.abc import Coroutine
+from inspect import isawaitable
+from typing import Any, cast
+
+
+async def join_cleanup[T](operation: Coroutine[Any, Any, T]) -> T:
+    try:
+        task = asyncio.create_task(operation)
+    except BaseException:
+        operation.close()
+        raise
+    cancellation: asyncio.CancelledError | None = None
+    while not task.done():
+        try:
+            await asyncio.shield(task)
+        except asyncio.CancelledError as error:
+            if cancellation is None:
+                cancellation = error
+    result = task.result()
+    if cancellation is not None:
+        raise cancellation
+    return result
+
+
+async def close_streams(*sources: object) -> None:
+    distinct: list[object] = []
+    for source in sources:
+        if any(source is existing for existing in distinct):
+            continue
+        distinct.append(source)
+
+    first_error: BaseException | None = None
+    first_traceback = None
+    last_error: BaseException | None = None
+    for source in distinct:
+        try:
+            close = getattr(source, "aclose", None)
+            if close is None:
+                continue
+            result = close()
+            if not isawaitable(result):
+                raise TypeError("invalid async close")
+            await cast(Any, result)
+        except BaseException as error:
+            if first_error is None:
+                first_error = error
+                first_traceback = error.__traceback__
+            else:
+                last_error = error
+
+    if first_error is not None:
+        if last_error is not None:
+            raise first_error.with_traceback(first_traceback) from last_error
+        raise first_error.with_traceback(first_traceback)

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

## tests/integration/providers/test_attempt_stream_cleanup.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/tests/integration/providers/test_attempt_stream_cleanup.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_attempt_stream_cleanup.py
index e69de29..68f32d9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/tests/integration/providers/test_attempt_stream_cleanup.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_attempt_stream_cleanup.py
@@ -0,0 +1,474 @@
+from __future__ import annotations
+
+import asyncio
+import inspect
+from collections.abc import AsyncGenerator, AsyncIterator
+from datetime import UTC, datetime
+from typing import Any, cast
+
+import pytest
+from tuntun_contracts.speech import SpeechChunk
+from tuntun_core.services.providers._stream_cleanup import close_streams, join_cleanup
+from tuntun_core.services.providers.attempts import (
+    AttemptRunner,
+    RetryPolicy,
+    TransientProviderError,
+)
+from tuntun_core.services.providers.gateway import ProviderNotSentError
+from tuntun_testing.fake_clock import FakeClock
+from tuntun_testing.fake_providers import (
+    RecordingBudget,
+    RecordingRouteAuthorizer,
+    RecordingTurnAttempts,
+)
+
+from tests.integration.providers.test_attempt_runner import _BlockingSettlementBudget, _tts_template
+
+WAIT_SECONDS = 1.0
+
+
+class _ReadFailureSource(AsyncIterator[SpeechChunk]):
+    def __init__(self, request_id, budget: RecordingBudget) -> None:
+        self._request_id = request_id
+        self._budget = budget
+        self._route = None
+        self._reads = 0
+        self.closed = False
+
+    def bind(self, route) -> None:
+        self._route = route
+
+    def __aiter__(self) -> _ReadFailureSource:
+        return self
+
+    async def __anext__(self) -> SpeechChunk:
+        self._reads += 1
+        if self._reads == 1:
+            assert self._route is not None
+            await self._budget.mark_sent(
+                self._route.budget_reservation_id,
+                self._route.attempt_id,
+            )
+            return SpeechChunk(
+                request_id=self._request_id,
+                sequence=0,
+                pcm=b"pcm",
+                final=False,
+            )
+        raise ValueError("source read failed")
+
+    async def aclose(self) -> None:
+        self.closed = True
+
+
+@pytest.mark.asyncio
+async def test_attempt_stream_closes_source_before_failed_read_accounting() -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = RecordingBudget(clock)
+    attempts = RecordingTurnAttempts(budget)
+    template = _tts_template()
+    source = _ReadFailureSource(template.request_id, budget)
+    runner = AttemptRunner(
+        RecordingRouteAuthorizer(clock),
+        budget,
+        attempts,
+        clock,
+    )
+
+    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
+        source.bind(route)
+        return source
+
+    stream = runner.stream(
+        template,
+        RetryPolicy(max_attempts=1, base_delay_ms=0),
+        invoke,
+    )
+    try:
+        first = await anext(stream)
+        assert first.pcm == b"pcm"
+        with pytest.raises(ValueError, match="source read failed"):
+            await anext(stream)
+        assert source.closed
+        assert attempts.all_completions_after_budget_commit(budget)
+    finally:
+        await source.aclose()
+        await stream.aclose()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("kind", ("typed", "transient"))
+async def test_injected_typed_failure_is_not_swallowed_after_payload(kind: str) -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = RecordingBudget(clock)
+    attempts = RecordingTurnAttempts(budget)
+    template = _tts_template()
+    source = _ReadFailureSource(template.request_id, budget)
+    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)
+
+    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
+        source.bind(route)
+        return source
+
+    stream = cast(
+        AsyncGenerator[SpeechChunk, None],
+        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
+    )
+    assert (await anext(stream)).pcm == b"pcm"
+    if kind == "typed":
+        assert source._route is not None
+        error: BaseException = ProviderNotSentError(
+            source._route.budget_reservation_id,
+            source._route.attempt_id,
+            "injected_not_sent",
+            RuntimeError("injected typed cause"),
+        )
+        expected = RuntimeError
+        match = "injected typed cause"
+    else:
+        error = TransientProviderError(503, "never_sent", "injected transient")
+        expected = TransientProviderError
+        match = "injected transient"
+
+    with pytest.raises(expected, match=match):
+        await stream.athrow(error)
+    assert source.closed
+    assert len(budget.terminal_pairs) == len(attempts.completed) == 1
+
+
+class _GatedCloseSource(AsyncIterator[SpeechChunk]):
+    def __init__(self, request_id, budget: RecordingBudget) -> None:
+        self._request_id = request_id
+        self._budget = budget
+        self._route = None
+        self._read = False
+        self.read_started = asyncio.Event()
+        self.close_started = asyncio.Event()
+        self.allow_close = asyncio.Event()
+        self.close_count = 0
+
+    def bind(self, route) -> None:
+        self._route = route
+
+    def __aiter__(self) -> _GatedCloseSource:
+        return self
+
+    async def __anext__(self) -> SpeechChunk:
+        if self._read:
+            self.read_started.set()
+            await asyncio.Event().wait()
+            raise AssertionError("unreachable")
+        self._read = True
+        assert self._route is not None
+        await self._budget.mark_sent(
+            self._route.budget_reservation_id,
+            self._route.attempt_id,
+        )
+        return SpeechChunk(
+            request_id=self._request_id,
+            sequence=0,
+            pcm=b"pcm",
+            final=False,
+        )
+
+    async def aclose(self) -> None:
+        self.close_count += 1
+        self.close_started.set()
+        await self.allow_close.wait()
+
+
+@pytest.mark.asyncio
+async def test_repeated_cancellation_joins_close_then_settlement() -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = _BlockingSettlementBudget(clock)
+    attempts = RecordingTurnAttempts(budget)
+    template = _tts_template()
+    source = _GatedCloseSource(template.request_id, budget)
+    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)
+
+    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
+        source.bind(route)
+        return source
+
+    stream = cast(
+        AsyncGenerator[SpeechChunk, None],
+        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
+    )
+    assert (await anext(stream)).pcm == b"pcm"
+    stop = asyncio.create_task(anext(stream))
+    try:
+        await asyncio.wait_for(source.read_started.wait(), WAIT_SECONDS)
+        stop.cancel()
+        await asyncio.wait_for(source.close_started.wait(), WAIT_SECONDS)
+        stop.cancel()
+        stop.cancel()
+        await asyncio.sleep(0)
+        assert not stop.done()
+
+        source.allow_close.set()
+        await asyncio.wait_for(budget.settle_started.wait(), WAIT_SECONDS)
+        stop.cancel()
+        stop.cancel()
+        await asyncio.sleep(0)
+        assert not stop.done()
+
+        budget.allow_settle.set()
+        with pytest.raises(asyncio.CancelledError):
+            await asyncio.wait_for(stop, WAIT_SECONDS)
+        assert source.close_count == 1
+        assert len(budget.terminal_pairs) == len(attempts.completed) == 1
+        assert attempts.all_completions_after_budget_commit(budget)
+    finally:
+        source.allow_close.set()
+        budget.allow_settle.set()
+        if not stop.done():
+            await asyncio.gather(stop, return_exceptions=True)
+
+
+class _BodyAndCloseFailureSource(AsyncIterator[SpeechChunk]):
+    def __init__(self, request_id, budget: RecordingBudget) -> None:
+        self._request_id = request_id
+        self._budget = budget
+        self._route = None
+        self._reads = 0
+        self.close_attempted = False
+
+    def bind(self, route) -> None:
+        self._route = route
+
+    def __aiter__(self) -> _BodyAndCloseFailureSource:
+        return self
+
+    async def __anext__(self) -> SpeechChunk:
+        self._reads += 1
+        if self._reads == 1:
+            assert self._route is not None
+            await self._budget.mark_sent(
+                self._route.budget_reservation_id,
+                self._route.attempt_id,
+            )
+            return SpeechChunk(
+                request_id=self._request_id,
+                sequence=0,
+                pcm=b"pcm",
+                final=False,
+            )
+        raise ValueError("body failed")
+
+    async def aclose(self) -> None:
+        self.close_attempted = True
+        raise RuntimeError("close failed")
+
+
+@pytest.mark.asyncio
+async def test_close_failure_wins_and_leaves_attempt_unresolved_with_body_as_cause() -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = RecordingBudget(clock)
+    attempts = RecordingTurnAttempts(budget)
+    template = _tts_template()
+    source = _BodyAndCloseFailureSource(template.request_id, budget)
+    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)
+
+    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
+        source.bind(route)
+        return source
+
+    stream = runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke)
+    assert (await anext(stream)).pcm == b"pcm"
+    with pytest.raises(RuntimeError, match="close failed") as caught:
+        await anext(stream)
+    assert source.close_attempted
+    assert isinstance(caught.value.__context__, ValueError)
+    assert budget.terminal_pairs == set()
+    assert attempts.completed == []
+
+
+class _DistinctFailingSource:
+    def __init__(self, request_id, budget: RecordingBudget) -> None:
+        self.request_id = request_id
+        self.budget = budget
+        self.route = None
+        self.source_close_attempted = False
+        self.iterator = _DistinctFailingIterator(self)
+
+    def bind(self, route) -> None:
+        self.route = route
+
+    def __aiter__(self) -> _DistinctFailingIterator:
+        return self.iterator
+
+    async def aclose(self) -> None:
+        self.source_close_attempted = True
+        raise RuntimeError("source close failed")
+
+
+class _DistinctFailingIterator(AsyncIterator[SpeechChunk]):
+    def __init__(self, source: _DistinctFailingSource) -> None:
+        self.source = source
+        self.reads = 0
+        self.iterator_close_attempted = False
+
+    def __aiter__(self) -> _DistinctFailingIterator:
+        return self
+
+    async def __anext__(self) -> SpeechChunk:
+        self.reads += 1
+        if self.reads == 1:
+            assert self.source.route is not None
+            await self.source.budget.mark_sent(
+                self.source.route.budget_reservation_id,
+                self.source.route.attempt_id,
+            )
+            return SpeechChunk(
+                request_id=self.source.request_id,
+                sequence=0,
+                pcm=b"pcm",
+                final=False,
+            )
+        raise OSError("body read failed")
+
+    async def aclose(self) -> None:
+        self.iterator_close_attempted = True
+        raise ValueError("iterator close failed")
+
+
+@pytest.mark.asyncio
+async def test_distinct_close_failures_and_body_error_remain_chained() -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = RecordingBudget(clock)
+    attempts = RecordingTurnAttempts(budget)
+    template = _tts_template()
+    source = _DistinctFailingSource(template.request_id, budget)
+    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)
+
+    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
+        source.bind(route)
+        return source
+
+    stream = runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke)
+    assert (await anext(stream)).pcm == b"pcm"
+    with pytest.raises(ValueError, match="iterator close failed") as caught:
+        await anext(stream)
+
+    assert source.iterator.iterator_close_attempted
+    assert source.source_close_attempted
+    second_close = caught.value.__cause__
+    assert isinstance(second_close, RuntimeError)
+    assert isinstance(second_close.__context__, OSError)
+    assert budget.terminal_pairs == set()
+    assert attempts.completed == []
+
+
+class _CloseProbe:
+    def __init__(
+        self,
+        name: str,
+        events: list[str],
+        *,
+        failure: BaseException | None = None,
+        invalid_result: bool = False,
+    ) -> None:
+        self.name = name
+        self.events = events
+        self.failure = failure
+        self.invalid_result = invalid_result
+
+    def aclose(self):
+        self.events.append(self.name)
+        if self.failure is not None:
+            raise self.failure
+        if self.invalid_result:
+            return None
+
+        async def complete() -> None:
+            return None
+
+        return complete()
+
+
+class _BrokenCloseLookup:
+    @property
+    def aclose(self):
+        raise LookupError("close lookup failed")
+
+
+class _NonCallableClose:
+    aclose = object()
+
+
+@pytest.mark.asyncio
+async def test_close_streams_attempts_distinct_handles_in_order_after_first_failure() -> None:
+    events: list[str] = []
+    first = _CloseProbe("iterator", events, failure=ValueError("first close"))
+    second = _CloseProbe("source", events, failure=RuntimeError("later close"))
+
+    with pytest.raises(ValueError, match="first close") as caught:
+        await close_streams(first, first, second)
+
+    assert events == ["iterator", "source"]
+    assert isinstance(caught.value.__cause__, RuntimeError)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("mode", ("invalid", "missing"))
+async def test_close_streams_accepts_missing_hook_but_rejects_invalid_result(mode: str) -> None:
+    events: list[str] = []
+    source: object = (
+        object()
+        if mode == "missing"
+        else _CloseProbe(
+            "invalid",
+            events,
+            invalid_result=True,
+        )
+    )
+    if mode == "missing":
+        await close_streams(source)
+    else:
+        with pytest.raises(TypeError, match="invalid async close"):
+            await close_streams(source)
+        assert events == ["invalid"]
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("broken", "expected", "message"),
+    (
+        (_BrokenCloseLookup(), LookupError, "close lookup failed"),
+        (_NonCallableClose(), TypeError, "not callable"),
+    ),
+)
+async def test_close_streams_continues_after_hook_lookup_or_call_failure(
+    broken: object,
+    expected: type[BaseException],
+    message: str,
+) -> None:
+    events: list[str] = []
+    following = _CloseProbe("following", events)
+
+    with pytest.raises(expected, match=message):
+        await close_streams(broken, following)
+
+    assert events == ["following"]
+
+
+@pytest.mark.asyncio
+async def test_join_cleanup_closes_coroutine_when_task_factory_rejects(
+    monkeypatch: pytest.MonkeyPatch,
+    recwarn: pytest.WarningsRecorder,
+) -> None:
+    async def operation() -> None:
+        raise AssertionError("must not start")
+
+    coroutine = operation()
+
+    def reject(candidate: Any) -> asyncio.Task[Any]:
+        assert candidate is coroutine
+        raise RuntimeError("task factory rejected")
+
+    monkeypatch.setattr(asyncio, "create_task", reject)
+    with pytest.raises(RuntimeError, match="task factory rejected"):
+        await join_cleanup(coroutine)
+
+    assert inspect.getcoroutinestate(coroutine) == inspect.CORO_CLOSED
+    assert not [warning for warning in recwarn if "was never awaited" in str(warning.message)]

## tests/integration/providers/test_stream_protocol_cleanup.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/tests/integration/providers/test_stream_protocol_cleanup.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_stream_protocol_cleanup.py
index e69de29..d77527a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/tests/integration/providers/test_stream_protocol_cleanup.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_stream_protocol_cleanup.py
@@ -0,0 +1,469 @@
+from __future__ import annotations
+
+import asyncio
+from collections.abc import AsyncGenerator, AsyncIterator, Sequence
+from datetime import UTC, datetime
+from typing import cast
+from uuid import UUID, uuid4
+
+import pytest
+from tuntun_contracts.provider import RouteAuthorization, RouteConsumption
+from tuntun_contracts.speech import SpeechChunk
+from tuntun_core.services.providers.attempts import (
+    AttemptRunner,
+    RetryPolicy,
+    TransientProviderError,
+)
+from tuntun_core.services.providers.gateway import ProviderNotSentError
+from tuntun_testing.fake_clock import FakeClock
+from tuntun_testing.fake_providers import (
+    RecordingBudget,
+    RecordingRouteAuthorizer,
+    RecordingTurnAttempts,
+)
+
+from tests.integration.providers.test_attempt_runner import _tts_template
+
+WAIT_SECONDS = 1.0
+
+
+class _CloseCheckedIterator:
+    def __init__(
+        self,
+        actions: Sequence[object],
+        budget: RecordingBudget,
+        attempts: RecordingTurnAttempts,
+        events: list[str],
+        *,
+        close_name: str = "iterator",
+        sent_pair: tuple[UUID, UUID] | None = None,
+    ) -> None:
+        self._actions = iter(actions)
+        self._budget = budget
+        self._attempts = attempts
+        self._events = events
+        self._close_name = close_name
+        self._sent_pair = sent_pair
+        self._marked_sent = False
+        self.close_count = 0
+
+    def __aiter__(self) -> _CloseCheckedIterator:
+        return self
+
+    def bind_sent_pair(self, reservation_id: UUID, attempt_id: UUID) -> None:
+        self._sent_pair = (reservation_id, attempt_id)
+
+    async def __anext__(self) -> SpeechChunk:
+        if self._sent_pair is not None and not self._marked_sent:
+            await self._budget.mark_sent(*self._sent_pair)
+            self._marked_sent = True
+        try:
+            action = next(self._actions)
+        except StopIteration:
+            raise StopAsyncIteration from None
+        if isinstance(action, BaseException):
+            raise action
+        return cast(SpeechChunk, action)
+
+    async def aclose(self) -> None:
+        assert not self._budget.terminal_pairs
+        assert not self._attempts.completed
+        self.close_count += 1
+        self._events.append(f"close:{self._close_name}")
+
+    def __eq__(self, other: object) -> bool:
+        del other
+        raise AssertionError("stream cleanup must use identity, not equality")
+
+    def __hash__(self) -> int:
+        raise AssertionError("stream cleanup must not hash stream owners")
+
+
+class _DistinctSource:
+    def __init__(
+        self,
+        iterator: AsyncIterator[SpeechChunk],
+        budget: RecordingBudget,
+        attempts: RecordingTurnAttempts,
+        events: list[str],
+    ) -> None:
+        self._iterator = iterator
+        self._budget = budget
+        self._attempts = attempts
+        self._events = events
+        self.close_count = 0
+
+    def __aiter__(self) -> AsyncIterator[SpeechChunk]:
+        return self._iterator
+
+    async def aclose(self) -> None:
+        assert not self._budget.terminal_pairs
+        assert not self._attempts.completed
+        self.close_count += 1
+        self._events.append("close:source")
+
+    def __eq__(self, other: object) -> bool:
+        del other
+        raise AssertionError("stream cleanup must use identity, not equality")
+
+    def __hash__(self) -> int:
+        raise AssertionError("stream cleanup must not hash stream owners")
+
+
+class _FailingAiterSource:
+    def __init__(
+        self,
+        budget: RecordingBudget,
+        attempts: RecordingTurnAttempts,
+        events: list[str],
+    ) -> None:
+        self._budget = budget
+        self._attempts = attempts
+        self._events = events
+        self.close_count = 0
+
+    def __aiter__(self) -> AsyncIterator[SpeechChunk]:
+        raise RuntimeError("synthetic __aiter__ failure")
+
+    async def aclose(self) -> None:
+        assert not self._budget.terminal_pairs
+        assert not self._attempts.completed
+        self.close_count += 1
+        self._events.append("close:source")
+
+
+class _NoCloseIterator:
+    def __init__(
+        self,
+        chunks: Sequence[SpeechChunk],
+        budget: RecordingBudget,
+    ) -> None:
+        self._chunks = iter(chunks)
+        self._budget = budget
+        self._sent_pair: tuple[UUID, UUID] | None = None
+        self._marked_sent = False
+
+    def bind_sent_pair(self, reservation_id: UUID, attempt_id: UUID) -> None:
+        self._sent_pair = (reservation_id, attempt_id)
+
+    def __aiter__(self) -> _NoCloseIterator:
+        return self
+
+    async def __anext__(self) -> SpeechChunk:
+        if self._sent_pair is not None and not self._marked_sent:
+            await self._budget.mark_sent(*self._sent_pair)
+            self._marked_sent = True
+        try:
+            return next(self._chunks)
+        except StopIteration:
+            raise StopAsyncIteration from None
+
+
+def _runtime() -> tuple[RecordingBudget, RecordingTurnAttempts, AttemptRunner]:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = RecordingBudget(clock)
+    attempts = RecordingTurnAttempts(budget)
+    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)
+    return budget, attempts, runner
+
+
+def _assert_one_terminal_pair(
+    budget: RecordingBudget,
+    attempts: RecordingTurnAttempts,
+) -> None:
+    assert len(budget.terminal_pairs) == 1
+    assert attempts.completed == attempts.tracked
+    assert len(attempts.completed) == 1
+    assert attempts.all_completions_after_budget_commit(budget)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("case", "expected_type", "expected_message"),
+    (
+        ("malformed", TypeError, "invalid speech chunk"),
+        ("request_mismatch", ValueError, "speech chunk sequence mismatch"),
+        ("sequence_mismatch", ValueError, "speech chunk sequence mismatch"),
+        ("empty_nonfinal", ValueError, "empty nonterminal speech chunk"),
+        ("final_with_bytes", ValueError, "invalid terminal speech chunk"),
+        ("final_without_payload", ValueError, "invalid terminal speech chunk"),
+        ("missing_terminal", RuntimeError, "provider_stream_missing_terminal_chunk"),
+        ("extra_after_final", RuntimeError, "provider_stream_extra_after_terminal"),
+    ),
+)
+async def test_protocol_exit_closes_before_terminalization_without_retry(
+    case: str,
+    expected_type: type[BaseException],
+    expected_message: str,
+) -> None:
+    budget, attempts, runner = _runtime()
+    template = _tts_template()
+    payload = SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=False)
+    final = SpeechChunk(request_id=template.request_id, sequence=1, pcm=b"", final=True)
+    actions_by_case: dict[str, Sequence[object]] = {
+        "malformed": (object(),),
+        "request_mismatch": (SpeechChunk(request_id=uuid4(), sequence=0, pcm=b"pcm", final=False),),
+        "sequence_mismatch": (
+            SpeechChunk(request_id=template.request_id, sequence=1, pcm=b"pcm", final=False),
+        ),
+        "empty_nonfinal": (
+            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"", final=False),
+        ),
+        "final_with_bytes": (
+            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=True),
+        ),
+        "final_without_payload": (
+            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"", final=True),
+        ),
+        "missing_terminal": (payload,),
+        "extra_after_final": (payload, final, object()),
+    }
+    events: list[str] = []
+    source = _CloseCheckedIterator(actions_by_case[case], budget, attempts, events)
+    calls = 0
+
+    def invoke(
+        route: RouteAuthorization,
+        _consumption: RouteConsumption,
+    ) -> AsyncIterator[SpeechChunk]:
+        nonlocal calls
+        calls += 1
+        source.bind_sent_pair(route.budget_reservation_id, route.attempt_id)
+        return source
+
+    stream = cast(
+        AsyncGenerator[SpeechChunk, None],
+        runner.stream(template, RetryPolicy(max_attempts=2, base_delay_ms=0), invoke),
+    )
+    try:
+        with pytest.raises(expected_type, match=expected_message):
+            await asyncio.wait_for(_collect(stream), WAIT_SECONDS)
+    finally:
+        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)
+
+    assert calls == 1
+    assert source.close_count == 1
+    assert events == ["close:iterator"]
+    _assert_one_terminal_pair(budget, attempts)
+
+
+async def _collect(stream: AsyncIterator[SpeechChunk]) -> list[SpeechChunk]:
+    return [chunk async for chunk in stream]
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("kind", ("ordinary", "typed", "transient", "cancellation"))
+async def test_terminal_lookahead_error_closes_before_terminalization_without_retry(
+    kind: str,
+) -> None:
+    budget, attempts, runner = _runtime()
+    template = _tts_template()
+    events: list[str] = []
+    owners: list[_CloseCheckedIterator] = []
+    calls = 0
+
+    def invoke(
+        route: RouteAuthorization,
+        _consumption: RouteConsumption,
+    ) -> AsyncIterator[SpeechChunk]:
+        nonlocal calls
+        calls += 1
+        errors: dict[str, BaseException] = {
+            "ordinary": RuntimeError("ordinary lookahead failure"),
+            "typed": ProviderNotSentError(
+                route.budget_reservation_id,
+                route.attempt_id,
+                "typed_lookahead_failure",
+                RuntimeError("typed lookahead cause"),
+            ),
+            "transient": TransientProviderError(503, "never_sent", "transient lookahead"),
+            "cancellation": asyncio.CancelledError("lookahead cancellation"),
+        }
+        owner = _CloseCheckedIterator(
+            (
+                SpeechChunk(
+                    request_id=template.request_id,
+                    sequence=0,
+                    pcm=b"pcm",
+                    final=False,
+                ),
+                SpeechChunk(
+                    request_id=template.request_id,
+                    sequence=1,
+                    pcm=b"",
+                    final=True,
+                ),
+                errors[kind],
+            ),
+            budget,
+            attempts,
+            events,
+            sent_pair=(route.budget_reservation_id, route.attempt_id),
+        )
+        owners.append(owner)
+        return owner
+
+    expected: dict[str, tuple[type[BaseException], str]] = {
+        "ordinary": (RuntimeError, "ordinary lookahead failure"),
+        "typed": (RuntimeError, "typed lookahead cause"),
+        "transient": (TransientProviderError, "transient lookahead"),
+        "cancellation": (asyncio.CancelledError, "lookahead cancellation"),
+    }
+    stream = cast(
+        AsyncGenerator[SpeechChunk, None],
+        runner.stream(template, RetryPolicy(max_attempts=2, base_delay_ms=0), invoke),
+    )
+    try:
+        with pytest.raises(expected[kind][0], match=expected[kind][1]):
+            await asyncio.wait_for(_collect(stream), WAIT_SECONDS)
+    finally:
+        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)
+
+    assert calls == 1
+    assert len(owners) == 1 and owners[0].close_count == 1
+    assert events == ["close:iterator"]
+    _assert_one_terminal_pair(budget, attempts)
+
+
+@pytest.mark.asyncio
+async def test_error_injected_at_payload_yield_closes_before_terminalization() -> None:
+    budget, attempts, runner = _runtime()
+    template = _tts_template()
+    events: list[str] = []
+    source = _CloseCheckedIterator(
+        (SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=False),),
+        budget,
+        attempts,
+        events,
+    )
+
+    def invoke(
+        route: RouteAuthorization,
+        _consumption: RouteConsumption,
+    ) -> AsyncIterator[SpeechChunk]:
+        source.bind_sent_pair(route.budget_reservation_id, route.attempt_id)
+        return source
+
+    stream = cast(
+        AsyncGenerator[SpeechChunk, None],
+        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
+    )
+    try:
+        first = await asyncio.wait_for(anext(stream), WAIT_SECONDS)
+        assert first.pcm == b"pcm"
+        with pytest.raises(RuntimeError, match="consumer injected failure"):
+            await asyncio.wait_for(
+                stream.athrow(RuntimeError("consumer injected failure")),
+                WAIT_SECONDS,
+            )
+    finally:
+        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)
+
+    assert source.close_count == 1
+    assert events == ["close:iterator"]
+    _assert_one_terminal_pair(budget, attempts)
+
+
+@pytest.mark.asyncio
+async def test_aiter_failure_closes_acquired_source_before_terminalization() -> None:
+    budget, attempts, runner = _runtime()
+    template = _tts_template()
+    events: list[str] = []
+    source = _FailingAiterSource(budget, attempts, events)
+
+    def invoke(
+        route: RouteAuthorization,
+        _consumption: RouteConsumption,
+    ) -> AsyncIterator[SpeechChunk]:
+        del route
+        return cast(AsyncIterator[SpeechChunk], source)
+
+    stream = cast(
+        AsyncGenerator[SpeechChunk, None],
+        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
+    )
+    try:
+        with pytest.raises(RuntimeError, match="synthetic __aiter__ failure"):
+            await asyncio.wait_for(anext(stream), WAIT_SECONDS)
+    finally:
+        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)
+
+    assert source.close_count == 1
+    assert events == ["close:source"]
+    _assert_one_terminal_pair(budget, attempts)
+
+
+@pytest.mark.asyncio
+async def test_distinct_iterator_and_source_close_in_owner_order_before_final_exposure() -> None:
+    budget, attempts, runner = _runtime()
+    template = _tts_template()
+    events: list[str] = []
+    iterator = _CloseCheckedIterator(
+        (
+            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=False),
+            SpeechChunk(request_id=template.request_id, sequence=1, pcm=b"", final=True),
+        ),
+        budget,
+        attempts,
+        events,
+    )
+    source = _DistinctSource(iterator, budget, attempts, events)
+
+    def invoke(
+        route: RouteAuthorization,
+        _consumption: RouteConsumption,
+    ) -> AsyncIterator[SpeechChunk]:
+        iterator.bind_sent_pair(route.budget_reservation_id, route.attempt_id)
+        return cast(AsyncIterator[SpeechChunk], source)
+
+    stream = cast(
+        AsyncGenerator[SpeechChunk, None],
+        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
+    )
+    try:
+        payload = await asyncio.wait_for(anext(stream), WAIT_SECONDS)
+        assert payload.pcm == b"pcm" and events == []
+        final = await asyncio.wait_for(anext(stream), WAIT_SECONDS)
+        assert final.final and final.pcm == b""
+        assert events == ["close:iterator", "close:source"]
+        _assert_one_terminal_pair(budget, attempts)
+        with pytest.raises(StopAsyncIteration):
+            await asyncio.wait_for(anext(stream), WAIT_SECONDS)
+    finally:
+        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)
+
+    assert iterator.close_count == 1
+    assert source.close_count == 1
+
+
+@pytest.mark.asyncio
+async def test_iterator_without_aclose_is_legal_and_preserves_accounting() -> None:
+    budget, attempts, runner = _runtime()
+    template = _tts_template()
+    source = _NoCloseIterator(
+        (
+            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=False),
+            SpeechChunk(request_id=template.request_id, sequence=1, pcm=b"", final=True),
+        ),
+        budget,
+    )
+
+    def invoke(
+        route: RouteAuthorization,
+        _consumption: RouteConsumption,
+    ) -> AsyncIterator[SpeechChunk]:
+        source.bind_sent_pair(route.budget_reservation_id, route.attempt_id)
+        return source
+
+    stream = cast(
+        AsyncGenerator[SpeechChunk, None],
+        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
+    )
+    try:
+        chunks = await asyncio.wait_for(_collect(stream), WAIT_SECONDS)
+    finally:
+        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)
+
+    assert [chunk.pcm for chunk in chunks] == [b"pcm", b""]
+    assert chunks[-1].final
+    _assert_one_terminal_pair(budget, attempts)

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

## docs/superpowers/specs/2026-09-21-provider-stream-close-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/docs/superpowers/specs/2026-09-21-provider-stream-close-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-provider-stream-close-design.md
index e69de29..9e38b47 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/docs/superpowers/specs/2026-09-21-provider-stream-close-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-provider-stream-close-design.md
@@ -0,0 +1,112 @@
+# Joined provider-stream closure and accounting
+
+## Scope and evidence
+
+Internal repair under the user's approval for small design changes. Preserve the
+full Phase 1 goal. This prerequisite makes actual stream ownership truthful before
+adding operation-lifetime tracking; it does not itself provide global quiescence.
+
+The actual OutputPipeline/AttemptRunner diagnostic retained original generators,
+consumed one payload and closed the outer generator. It observed outer closed,
+runner/provider still open, one reservation, zero terminal accounting/completions.
+Explicit inner cleanup subsequently completed accounting. AttemptRunner inspection
+also found missing close on read/validation/lookahead errors and iterator acquisition.
+Its current close helper rethrows caller cancellation after joining, so a following
+accounting statement can be skipped. Final-marker settlement currently precedes
+explicit provider close.
+
+Chosen approach: joined lexical ownership at both existing boundaries. Pipeline
+explicitly closes its acquired runner; runner closes all acquired provider handles
+before one accounting/completion/breaker sequence. A plain finally around only
+close leaves cancellation between close and accounting. A detached controller or
+GC cleanup cannot prove completion at owner return and is not introduced.
+
+No Git writes, dependencies, network/listeners/browser/SSH/VPN/provider/Reachy,
+installed database, real credentials or commissioning. Existing offline tools and
+private synthetic fixtures only; preserve the captured384 prior dirty paths.
+
+## Owner-local join utility
+
+Add private providers/_stream_cleanup.py with generic join_cleanup(coroutine) and
+close_streams(*sources). The join creates one child for a finite lexical cleanup,
+retains it locally, repeatedly shields it to actual terminal state, retrieves its
+result, then propagates the first deferred caller cancellation. A cleanup failure
+takes precedence over deferred caller cancellation, preserving existing behavior.
+No child escapes a successful/ordinary-cancelled join. Rejecting a coroutine before
+scheduling must explicitly close it; surface failure, not success. No inline
+fallback claims cancellation resistance. The tested task-factory fault rejects
+before creating work; create-then-throw is not an observable supported contract.
+
+close_streams joins available aclose hooks in supplied order, deduplicating by
+identity without hashing objects. No aclose is legal under the unchanged iterator
+protocol. A present hook must return an awaitable; synchronous/async hook failure
+or non-awaitable return is a real failure. Attempt every distinct acquired handle
+even if an earlier close fails; preserve the first failure and chain later failure
+without embedding data. This function runs inside a joined cleanup owner. Directly
+await a returned Future/awaitable: do not invent a second task or dispose live work.
+
+## Runner boundary
+
+Keep AsyncIterator[SpeechChunk] public signatures and existing retry ceilings,
+authorization/budget/route rules and backpressure. Retain returned source before
+calling __aiter__, and retain the actual iterator. Preserve existing permissive
+distinct-iterator consumption but own both identities: iterator first, source
+second. __aiter__ failure still closes the acquired source. Do not repeatedly
+acquire iterators or inspect private provider fields.
+
+One per-attempt exit sequence covers acquisition, every read, validation, payload
+yield exceptions, terminal lookahead and retry. Successful ordered completion is:
+provider close -> existing budget release/settlement -> actual turn reservation
+completion -> breaker outcome -> final marker/exception/retry. Join this entire
+sequence under caller cancellation, not individual adjacent awaits alone.
+
+Normal final validation still requires prior nonempty payload, empty final marker,
+correct request/sequence and exhausted lookahead. A final marker now proves close
+as well as accounting/completion. Once terminalized, closing/resuming that final
+yield must not run cleanup/accounting twice. No second segment/attempt can start
+before the prior owned sequence finishes. Preserve no-prefetch backpressure.
+
+Preserve typed not-sent cause and scope-mismatch rules, transient disposition and
+release-denied behavior. Retry only before the first payload, for existing allowed
+never-sent transient status, after successful release and available attempts.
+Lookahead failures and ordinary exceptions injected at yields follow the same
+classification as reads; no retry after payload. Preserve stable validation error
+messages. Cancellation/GeneratorExit aborts; unrelated failures are non-transient.
+
+If provider close fails, termination is unproven: surface failure with the original
+body error retained as context; do not account/mark the reservation complete, emit
+final, retry or record success. Keep unresolved reservation visible for existing
+recovery. Release breaker probe via aborted outcome when possible without hiding
+the close failure. Budget/completion failures similarly cannot become success.
+No hidden-background-work guarantee is made for a non-closeable custom iterator;
+the current port contract does not offer one. Future lifetime coverage must retain
+or fault unresolved work, not infer success from this exceptional owner return.
+
+Reuse the join utility in existing _shield_terminal so a pre-scheduling rejection
+does not leak its coroutine. Do not change run's classification/retry policy. Remove
+obsolete scattered close logic only after the complete stream boundary replaces it.
+
+## Pipeline boundary
+
+Retain the actual per-segment AttemptRunner generator in a local variable. Forward
+inside try/finally and await join_cleanup(close_streams(stream)) on every exit.
+Preserve all consent, DLP, response scope, segment and route binding checks. Closing
+an unstarted outer generator must acquire nothing. No wrapper substitutes for the
+actual runner or source in production or regression assertions.
+
+## Verification
+
+- [x] Actual outer early-close regression fails before implementation, then proves
+  inner/provider close and accounting before return with strong references, no GC.
+- [x] Runner covers reads, acquisition, validation, lookahead, injected yield error,
+  normal final and early close; actual provider close precedes terminal accounting.
+- [x] Repeated cancellation during both close and settlement cannot skip either or
+  release the caller early; first cancellation propagates after owned completion.
+- [x] Missing hook, distinct iterator/source, hook failure/invalid result and
+  pre-scheduling factory failure preserve explicit ownership/failure semantics.
+- [x] Existing retry/budget/typed-cause/terminal-barrier/backpressure tests pass.
+- [x] Integrated provider/PTT/session regressions, statics, independent task/final
+  reviews, hashes and prior-work preservation pass before source/offline acceptance.
+
+No installed/home/global privacy acceptance is implied. Full operation tracker,
+PTT/search producer attachment and genuine global budget/audit composition remain.

## docs/superpowers/plans/2026-09-21-provider-stream-close.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/docs/superpowers/plans/2026-09-21-provider-stream-close.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-provider-stream-close.md
index e69de29..d2f15f7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-stream-close-review-before/docs/superpowers/plans/2026-09-21-provider-stream-close.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-provider-stream-close.md
@@ -0,0 +1,233 @@
+# Provider Stream Close Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.
+
+**Goal:** Make actual nested stream owners join provider closure and accounting
+before returning or exposing a successful terminal marker.
+
+**Architecture:** One finite joined cleanup per existing owner, with a private
+shared join/close utility. Runner owns provider identities and accounting; pipeline
+owns its real per-segment runner. No new detached controller.
+
+**Tech Stack:** Existing Python/asyncio, pytest synthetic provider/budget fixtures,
+Ruff and mypy. No dependencies or public API changes.
+
+## Global Constraints
+
+- No Git writes, dependencies, network/listeners/browser/SSH/VPN/provider/Reachy, installed database, real credentials or commissioning.
+- Existing offline tools and private synthetic fixtures only; preserve the captured384 prior dirty paths.
+- Keep AsyncIterator[SpeechChunk] public signatures and existing retry ceilings, authorization/budget/route rules and backpressure.
+- Successful ordered completion is provider close -> budget release/settlement -> turn reservation completion -> breaker outcome -> final marker/exception/retry.
+- If provider close fails, do not account/mark reservation complete, emit final, retry or record success. Surface failure and preserve original body error context.
+- Repeated caller cancellation waits for the entire owned close/accounting sequence; no fire-and-forget cleanup or GC proof.
+- Completion means SOURCE/OFFLINE acceptance only, not full Phase 1/global privacy/home readiness.
+
+## Ownership and baseline
+
+Prefix privacy-stream-close captures384 prior dirty paths before these docs/source.
+Task1 worker owns attempts.py, private utility and its new regression module. Root
+Task2 owns output_pipeline.py and its new actual-pipeline regression module. Task2
+first writes behavioral RED while Task1 tests/refactors independently, and adds the
+utility import only after its interface is present. No shared-file edits. Root
+owns docs, combined verification and ledger. Use apply_patch for manual edits.
+
+Parallel refinement: Task1B owns only new
+tests/integration/providers/test_stream_protocol_cleanup.py for Task1 Step3's
+validation/lookahead/acquisition/distinct-source/no-hook/injected-yield matrix.
+It uses independent actual-runner fixtures; no production or shared-test edits.
+Task1 retains direct-error/cancellation/factory/close-failure cases and all source.
+Include this additional test module in Task1 covering and Task3 final/static gates;
+the final packet is six source/test plus two docs (three source files unchanged).
+
+### Task 1: Joined provider-attempt completion
+
+**Files:**
+- Modify: apps/core/src/tuntun_core/services/providers/attempts.py
+- Create: apps/core/src/tuntun_core/services/providers/_stream_cleanup.py
+- Create: tests/integration/providers/test_attempt_stream_cleanup.py
+
+**Interfaces:**
+- private `async def join_cleanup(operation: Coroutine[Any, Any, T]) -> T`
+- private `async def close_streams(*sources: object) -> None`
+- unchanged AttemptRunner.run/stream, RetryPolicy and provider port signatures.
+- Root pipeline consumes these exact two utility functions. No public export.
+
+- [x] **Step 1: Add deterministic behavioral RED with actual AttemptRunner.**
+
+Use existing test_attempt_runner._tts_template, RecordingBudget,
+RecordingTurnAttempts, RecordingRouteAuthorizer, FakeClock. A custom provider
+iterator must not self-close on __anext__ failure. Return one valid payload, then
+raise a known error; record its explicit aclose event and actual budget/completion.
+The essential failure assertion is:
+
+```python
+with pytest.raises(ValueError, match="source read failed"):
+    await anext(stream)
+assert source.closed  # currently false: real runner did not close it
+assert attempts.all_completions_after_budget_commit(budget)
+```
+
+Keep strong references; release Event gates/join tasks/close sources in finally.
+Run `.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py -q --tb=short`.
+Expected RED is source not closed or wrong close/accounting order, not import/setup.
+Before changing source record actual output in the task report.
+
+- [x] **Step 2: Implement the private joined owner and acquisition/close boundary.**
+
+Implement generic join using this control flow, preserving cleanup result priority:
+
+```python
+try:
+    task = asyncio.create_task(operation)
+except BaseException:
+    operation.close()
+    raise
+cancellation = None
+while not task.done():
+    try:
+        await asyncio.shield(task)
+    except asyncio.CancelledError as error:
+        if cancellation is None:
+            cancellation = error
+result = task.result()
+if cancellation is not None:
+    raise cancellation
+return result
+```
+
+close_streams obtains each optional aclose once, requires an awaitable, and awaits
+it directly; identity-deduplicate the small acquired-source tuple (not a hash set).
+Attempt every distinct handle in iterator/source order even after failure; surface
+the first failure, retaining later failure as exception context. No new tasks
+inside close_streams. Missing hooks remain legal; noncallable hooks fail normally.
+
+Refactor stream per-attempt ownership so acquired source is retained before aiter,
+one whole terminal coroutine closes iterator/source then performs exactly the
+existing error-specific financial/breaker outcome. The exact invocation shape is:
+
+```python
+terminal_result = await join_cleanup(
+    self._finish_stream_attempt(state, permit, source, iterator, outcome)
+)
+```
+
+Use a small private outcome representation/helper as needed; it must distinguish
+validated success, typed not-sent, transient, cancellation/GeneratorExit and other
+errors. Preserve validation evidence codes and stable exceptions. Returned terminal
+result supplies existing released-vs-settled retry decision; no retry after payload.
+The helper awaits close_streams first; close failure attempts breaker abort, leaves
+budget/completion unresolved and propagates close failure with body context. Do
+not flatten typed causes, confuse caller cancellation with provider close failure,
+or allow an exception from final-marker lookahead to bypass this boundary.
+
+At valid final marker, join terminal completion before yielding. Track completion
+locally so resume/close after final does not reclose or reaccount. On payload yield
+exceptions (including ordinary exceptions) join failure completion before rethrow.
+Reuse join_cleanup in _shield_terminal to dispose rejected unstarted coroutines;
+remove now-unused _aclose if no caller remains. Do not change ordinary run policy.
+
+- [x] **Step 3: Exercise all exits and cancellation/failure ownership.**
+
+Parameterize actual runner cases: missing terminal, invalid chunk type, mismatched
+request/sequence, empty payload, final with bytes/no prior payload, extra final item,
+lookahead ordinary/typed/transient/cancellation errors, injected ordinary yield
+exception; invoke-time versus read-time typed/transient outcomes. Existing tests
+remain the baseline for exact budget/retry behavior. Add normal final explicit
+close-before-accounting assertion using a custom exhausted-but-closeable iterator.
+
+Use two Events for close and budget settlement; after each gate starts cancel the
+request twice and assert it stays pending, then release and assert one terminal
+pair/completion and eventual CancelledError. Cover distinct iterator/source close
+order, aiter failure source close, no hook, sync/async close failure, invalid close
+return, both identities attempted when first close fails, and task-factory rejection
+before scheduling. Assert no false completion/success/retry and no unawaited
+coroutine warnings; do not use GC as a completion witness.
+
+- [x] **Step 4: Cover, freeze and report.**
+
+Run `.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py tests/integration/providers/test_attempt_runner.py -q --tb=short` plus Ruff/format on allthree owned files and strict mypy on both source files.
+Append exact RED/GREEN/covering/statics, changed paths and concerns to
+.superpowers/sdd/privacy-stream-close-task-1-report.md. Freeze for independent
+spec/quality review; no commit. Tell root when helper interface is present.
+
+### Task 2: Real output-pipeline nested ownership
+
+**Files:**
+- Modify: apps/core/src/tuntun_core/services/providers/output_pipeline.py
+- Create: tests/integration/providers/test_output_stream_cleanup.py
+
+**Interfaces:** Import join_cleanup and close_streams from Task1 private utility;
+unchanged actual AttemptRunner.stream and output_pipeline_case fixture from
+tests/integration/providers/test_output_pipeline.py.
+
+- [x] **Step 1: Convert actual strong-reference diagnostic into RED.**
+
+Capture-only wrappers retain/return original real runner/provider generators. Use
+actual fixture validation, real pipeline and runner, synthetic provider/budget.
+
+```python
+validated = await pipeline.validate(response, route)
+outer = pipeline.synthesize(validated, context)
+assert (await anext(outer)).pcm
+await outer.aclose()
+assert retained_runner.ag_frame is None
+assert retained_source.ag_frame is None
+assert len(budget.terminal_pairs) == len(attempts.completed) == 1
+```
+
+Assert immediately without GC/sleep; finally close all retained handles. Run
+`.venv/bin/pytest tests/integration/providers/test_output_stream_cleanup.py -q --tb=short`.
+Expected RED: retained real runner/source remains open after outerclose. Add gated
+provider close and settlement for repeated-cancellation matrix after basic proof.
+
+- [x] **Step 2: Join actual per-segment owner close.**
+
+Replace only bare forwarding loop with this ownership boundary and utility import:
+
+```python
+stream = self._attempt_runner.stream(
+    attempt.template,
+    RetryPolicy(max_attempts=2, base_delay_ms=1),
+    invoke,
+    prepare_authorization=attempt.authorization_preparer,
+)
+try:
+    async for chunk in stream:
+        yield chunk
+finally:
+    await join_cleanup(close_streams(stream))
+```
+
+Keep all existing DLP/consent/binding behavior and synchronous segment factory
+semantics. No fake runner, detached controller or new provider hook.
+
+- [x] **Step 3: Gate early/final/failed close and preserve segment sequencing.**
+
+Test strong-reference early close, close after final marker, full multi-segment
+exhaustion, unstarted outer close, ordinary exception injected into outer yield,
+and source-close failure no second segment/no false completion. For cancellation,
+separately gate provider close and budget settlement in actual real-owner path,
+cancel caller twice at each stage, prove pending until release and one completion.
+Use Events and watchdog wait_for; robust finally cleanup. Existing tests prove
+consent/DLP/backpressure; do not weaken those checks.
+
+Run both pipeline modules and both runner modules; Ruff/format both ownedfiles and
+strict output_pipeline mypy. Record exact results in
+.superpowers/sdd/privacy-stream-close-task-2-report.md, freeze and review.
+
+### Task 3: Integrated source/offline acceptance
+
+**Files:** two specs/plans, scratch evidence/ledger and outer recovery handoff only.
+
+- [x] Run all five runner/pipeline suites plus tests/unit/poc/test_openai_poc_voice.py,
+  tests/integration/test_live_voice_sql_sessions.py,
+  tests/integration/test_installed_guest_context_lifecycle.py,
+  tests/integration/providers/test_native_privacy_routes.py,
+  tests/integration/test_native_session_admission.py,
+  tests/integration/test_native_session_admission_queue.py and
+  tests/integration/budget/test_turn_cancellation_drain.py. Persist unique JUnit,
+  run six-file Ruff/format and strict threesource mypy/full diff check.
+- [x] Resolve independent task and fresh integrated review findings against exact
+  six-source/test plus two-doc packet. Inspect all cross-task owner obligations.
+- [x] Verify reviewed hashes and384-path preservation with authorized overlaps only;
+  close checkboxes after acceptance, leave full Phase1 goal active. No Git writes.
