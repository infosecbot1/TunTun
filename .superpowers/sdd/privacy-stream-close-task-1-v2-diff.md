# privacy-stream-close incremental review task-1-v2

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
