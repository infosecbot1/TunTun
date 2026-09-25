# provider-operation-drain incremental review task-3-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/providers/attempts.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/providers/attempts.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/attempts.py
index 7591309..43bf335 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/providers/attempts.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/attempts.py
@@ -1,32 +1,38 @@
 from __future__ import annotations
 
 import asyncio
-from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Mapping
+from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Iterator, Mapping
+from contextlib import contextmanager
 from dataclasses import dataclass, replace
 from datetime import datetime
 from typing import Any, Literal, Never, TypeVar, cast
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
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    OperationLease,
+    PrivacyOperationTracker,
+)
 from tuntun_core.services.providers._stream_cleanup import close_streams, join_cleanup
 from tuntun_core.services.providers.gateway import (
     ProviderNotSentCancellation,
     ProviderNotSentError,
 )
 from tuntun_core.services.providers.route_verifier import (
     authorization_from_request,
     verify_route_consumption,
 )
 from tuntun_core.services.resilience import CircuitBreaker, CircuitBreakerPermit, ProviderCircuitKey
@@ -148,327 +154,390 @@ class _AttemptState:
     terminalized: bool = False
 
 
 @dataclass(frozen=True, slots=True)
 class _StreamOutcome:
     kind: Literal["success", "not_sent", "transient", "cancelled", "failure"]
     error: BaseException | None = None
     evidence_code: str | None = None
 
 
+@dataclass(slots=True)
+class _SourceLifetime:
+    closed: bool = True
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
+        operations: PrivacyOperationTracker | None = None,
     ) -> None:
+        if operations is not None and type(operations) is not PrivacyOperationTracker:
+            raise TypeError("operations must be an exact PrivacyOperationTracker")
+        self._operations = operations
         if provider_circuit_breakers is not None:
             for key, breaker in provider_circuit_breakers.items():
                 if type(key) is not ProviderCircuitKey:
                     raise TypeError("provider circuit key must be exact")
                 if type(breaker) is not CircuitBreaker:
                     raise TypeError("provider circuit breaker must be exact")
         self._authority = authority
         self._budget = budget
         self._turn_attempts = turn_attempts
         self._clock = clock
         self._pre_reservation_authorizer = pre_reservation_authorizer
         self._provider_circuit_breakers = provider_circuit_breakers or {}
 
+    @contextmanager
+    def _operation(
+        self, template: AttemptTemplate, source_lifetime: _SourceLifetime | None = None
+    ) -> Iterator[OperationLease | None]:
+        tracker = self._operations
+        if tracker is None:
+            yield None
+            return
+        binding = tracker.require_active_turn(
+            household_id=template.household_id, turn_id=template.turn_id
+        )
+        lease = tracker.enter(binding)
+        try:
+            yield lease
+        finally:
+            if source_lifetime is not None and not source_lifetime.closed:
+                tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+            lease.finish_body()
+
     async def run(
         self,
         template: AttemptTemplate,
         policy: RetryPolicy,
         invoke: Callable[[RouteAuthorization, RouteConsumption], Awaitable[ResultT]],
         *,
         prepare_authorization: AuthorizationPreparer | None = None,
     ) -> ResultT:
         if type(template) is not AttemptTemplate:
             raise TypeError("template must be an exact AttemptTemplate")
         if type(policy) is not RetryPolicy:
             raise TypeError("policy must be an exact RetryPolicy")
         if prepare_authorization is not None and not callable(prepare_authorization):
             raise TypeError("prepare_authorization must be callable")
         self._validate_policy(template, policy)
-        breaker = self._provider_breaker_for(template)
-        prepared_receipt_ids: set[UUID] = set()
-        for attempt_index in range(policy.max_attempts):
-            permit = await self._admit_provider(breaker)
-            try:
-                state = await self._prepare_attempt(
-                    template,
-                    prepare_authorization=prepare_authorization,
-                    prepared_receipt_ids=prepared_receipt_ids,
-                )
-            except BaseException:
-                await self._record_provider_abort(permit)
-                raise
-            try:
-                result = await invoke(state.route, state.consumption)
-            except ProviderNotSentCancellation as error:
+        with self._operation(template) as operation:
+            breaker = self._provider_breaker_for(template)
+            prepared_receipt_ids: set[UUID] = set()
+            for attempt_index in range(policy.max_attempts):
+                if operation is not None:
+                    operation.require_active()
+                permit = await self._admit_provider(breaker)
                 try:
-                    await self._handle_not_sent(state, error)
-                finally:
+                    state = await self._prepare_attempt(
+                        template,
+                        prepare_authorization=prepare_authorization,
+                        prepared_receipt_ids=prepared_receipt_ids,
+                    )
+                except BaseException:
                     await self._record_provider_abort(permit)
-                raise error.cause from None
-            except ProviderNotSentError as error:
+                    raise
                 try:
-                    await self._handle_not_sent(state, error)
-                finally:
+                    result = await invoke(state.route, state.consumption)
+                except ProviderNotSentCancellation as error:
+                    try:
+                        await self._handle_not_sent(state, error)
+                    finally:
+                        await self._record_provider_abort(permit)
+                    raise error.cause from None
+                except ProviderNotSentError as error:
+                    try:
+                        await self._handle_not_sent(state, error)
+                    finally:
+                        await self._record_provider_abort(permit)
+                    raise error.cause from None
+                except TransientProviderError as error:
+                    terminal = await self._terminalize_transient(state, error)
+                    await self._record_provider_transient_failure(permit)
+                    if (
+                        error.disposition == "never_sent"
+                        and terminal == "released"
+                        and self._retryable(error)
+                        and attempt_index + 1 < policy.max_attempts
+                    ):
+                        await self._delay(policy, attempt_index)
+                        continue
+                    raise
+                except asyncio.CancelledError:
+                    await self._release_or_settle(state, "cancelled_before_success")
                     await self._record_provider_abort(permit)
-                raise error.cause from None
-            except TransientProviderError as error:
-                terminal = await self._terminalize_transient(state, error)
-                await self._record_provider_transient_failure(permit)
-                if (
-                    error.disposition == "never_sent"
-                    and terminal == "released"
-                    and self._retryable(error)
-                    and attempt_index + 1 < policy.max_attempts
-                ):
-                    await self._delay(policy, attempt_index)
-                    continue
-                raise
-            except asyncio.CancelledError:
-                await self._release_or_settle(state, "cancelled_before_success")
-                await self._record_provider_abort(permit)
-                raise
-            except BaseException as error:
-                await self._release_or_settle(state, type(error).__name__)
-                await self._record_provider_non_transient(permit)
-                raise
-            await self._settle(state)
-            await self._record_provider_success(permit)
-            return result
-        raise RuntimeError("retry policy exhausted")
+                    raise
+                except BaseException as error:
+                    await self._release_or_settle(state, type(error).__name__)
+                    await self._record_provider_non_transient(permit)
+                    raise
+                await self._settle(state)
+                await self._record_provider_success(permit)
+                return result
+            raise RuntimeError("retry policy exhausted")
 
     async def stream(
         self,
         template: AttemptTemplate,
         policy: RetryPolicy,
         invoke: Callable[[RouteAuthorization, RouteConsumption], AsyncIterator[SpeechChunk]],
         *,
         prepare_authorization: AuthorizationPreparer | None = None,
     ) -> AsyncIterator[SpeechChunk]:
         if type(template) is not AttemptTemplate:
             raise TypeError("template must be an exact AttemptTemplate")
         if type(policy) is not RetryPolicy:
             raise TypeError("policy must be an exact RetryPolicy")
         if prepare_authorization is not None and not callable(prepare_authorization):
             raise TypeError("prepare_authorization must be callable")
         self._validate_policy(template, policy)
-        breaker = self._provider_breaker_for(template)
-        attempt_index = 0
-        prepared_receipt_ids: set[UUID] = set()
-        while attempt_index < policy.max_attempts:
-            permit = await self._admit_provider(breaker)
-            try:
-                state = await self._prepare_attempt(
-                    template,
-                    prepare_authorization=prepare_authorization,
-                    prepared_receipt_ids=prepared_receipt_ids,
-                )
-            except BaseException:
-                await self._record_provider_abort(permit)
-                raise
-            first_payload_sent = False
-            expected_sequence = 0
-            source: object | None = None
-            iterator: AsyncIterator[SpeechChunk] | None = None
-            try:
-                source = invoke(state.route, state.consumption)
-                iterator = source.__aiter__()
-            except BaseException as error:
-                outcome = self._stream_error_outcome(error)
-                terminal = await join_cleanup(
-                    self._finish_stream_attempt(state, permit, source, iterator, outcome)
-                )
-                if self._should_retry_stream(
-                    outcome,
-                    terminal,
-                    first_payload_sent=False,
-                    attempt_index=attempt_index,
-                    policy=policy,
-                ):
-                    await self._delay(policy, attempt_index)
-                    attempt_index += 1
-                    continue
-                self._raise_stream_outcome(outcome)
-
-            while True:
-                read_outcome: _StreamOutcome | None
+        source_lifetime = _SourceLifetime()
+        with self._operation(template, source_lifetime) as operation:
+            breaker = self._provider_breaker_for(template)
+            attempt_index = 0
+            prepared_receipt_ids: set[UUID] = set()
+            while attempt_index < policy.max_attempts:
+                if operation is not None:
+                    operation.require_active()
+                permit = await self._admit_provider(breaker)
                 try:
-                    chunk = await iterator.__anext__()
-                except StopAsyncIteration as error:
-                    missing = RuntimeError("provider_stream_missing_terminal_chunk")
-                    missing.__cause__ = error
-                    read_outcome = _StreamOutcome(
-                        "failure",
-                        missing,
-                        "stream_closed_without_terminal",
+                    state = await self._prepare_attempt(
+                        template,
+                        prepare_authorization=prepare_authorization,
+                        prepared_receipt_ids=prepared_receipt_ids,
                     )
+                except BaseException:
+                    await self._record_provider_abort(permit)
+                    raise
+                first_payload_sent = False
+                expected_sequence = 0
+                source: object | None = None
+                iterator: AsyncIterator[SpeechChunk] | None = None
+                try:
+                    source = invoke(state.route, state.consumption)
+                    source_lifetime.closed = False
+                    iterator = source.__aiter__()
                 except BaseException as error:
-                    read_outcome = self._stream_error_outcome(error)
-                else:
-                    read_outcome = None
-
-                if read_outcome is not None:
+                    outcome = self._stream_error_outcome(error)
                     terminal = await join_cleanup(
                         self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            read_outcome,
+                            source_lifetime, state, permit, source, iterator, outcome
                         )
                     )
                     if self._should_retry_stream(
-                        read_outcome,
+                        outcome,
                         terminal,
-                        first_payload_sent=first_payload_sent,
+                        first_payload_sent=False,
                         attempt_index=attempt_index,
                         policy=policy,
                     ):
                         await self._delay(policy, attempt_index)
                         attempt_index += 1
-                        break
-                    self._raise_stream_outcome(read_outcome)
-
-                if type(chunk) is not SpeechChunk:
-                    outcome = _StreamOutcome(
-                        "failure",
-                        TypeError("invalid speech chunk"),
-                        "invalid_speech_chunk",
-                    )
-                    await join_cleanup(
-                        self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            outcome,
-                        )
-                    )
+                        continue
                     self._raise_stream_outcome(outcome)
-                if chunk.request_id != template.request_id or chunk.sequence != expected_sequence:
-                    outcome = _StreamOutcome(
-                        "failure",
-                        ValueError("speech chunk sequence mismatch"),
-                        "speech_chunk_sequence_mismatch",
-                    )
-                    await join_cleanup(
-                        self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            outcome,
+
+                while True:
+                    read_outcome: _StreamOutcome | None
+                    try:
+                        chunk = await iterator.__anext__()
+                    except StopAsyncIteration as error:
+                        missing = RuntimeError("provider_stream_missing_terminal_chunk")
+                        missing.__cause__ = error
+                        read_outcome = _StreamOutcome(
+                            "failure",
+                            missing,
+                            "stream_closed_without_terminal",
                         )
-                    )
-                    self._raise_stream_outcome(outcome)
-                expected_sequence += 1
-                if chunk.final:
-                    if chunk.pcm or not first_payload_sent:
+                    except BaseException as error:
+                        read_outcome = self._stream_error_outcome(error)
+                    else:
+                        read_outcome = None
+
+                    if read_outcome is not None:
+                        terminal = await join_cleanup(
+                            self._finish_stream_attempt(
+                                source_lifetime,
+                                state,
+                                permit,
+                                source,
+                                iterator,
+                                read_outcome,
+                            )
+                        )
+                        if self._should_retry_stream(
+                            read_outcome,
+                            terminal,
+                            first_payload_sent=first_payload_sent,
+                            attempt_index=attempt_index,
+                            policy=policy,
+                        ):
+                            await self._delay(policy, attempt_index)
+                            attempt_index += 1
+                            break
+                        self._raise_stream_outcome(read_outcome)
+
+                    if type(chunk) is not SpeechChunk:
                         outcome = _StreamOutcome(
                             "failure",
-                            ValueError("invalid terminal speech chunk"),
-                            "invalid_terminal_speech_chunk",
+                            TypeError("invalid speech chunk"),
+                            "invalid_speech_chunk",
                         )
                         await join_cleanup(
                             self._finish_stream_attempt(
+                                source_lifetime,
                                 state,
                                 permit,
                                 source,
                                 iterator,
                                 outcome,
                             )
                         )
                         self._raise_stream_outcome(outcome)
-                    try:
-                        extra = await iterator.__anext__()
-                    except StopAsyncIteration:
-                        pass
-                    except BaseException as error:
-                        outcome = self._stream_error_outcome(error)
+                    if (
+                        chunk.request_id != template.request_id
+                        or chunk.sequence != expected_sequence
+                    ):
+                        outcome = _StreamOutcome(
+                            "failure",
+                            ValueError("speech chunk sequence mismatch"),
+                            "speech_chunk_sequence_mismatch",
+                        )
                         await join_cleanup(
                             self._finish_stream_attempt(
+                                source_lifetime,
                                 state,
                                 permit,
                                 source,
                                 iterator,
                                 outcome,
                             )
                         )
                         self._raise_stream_outcome(outcome)
-                    else:
-                        del extra
+                    expected_sequence += 1
+                    if chunk.final:
+                        if chunk.pcm or not first_payload_sent:
+                            outcome = _StreamOutcome(
+                                "failure",
+                                ValueError("invalid terminal speech chunk"),
+                                "invalid_terminal_speech_chunk",
+                            )
+                            await join_cleanup(
+                                self._finish_stream_attempt(
+                                    source_lifetime,
+                                    state,
+                                    permit,
+                                    source,
+                                    iterator,
+                                    outcome,
+                                )
+                            )
+                            self._raise_stream_outcome(outcome)
+                        try:
+                            extra = await iterator.__anext__()
+                        except StopAsyncIteration:
+                            pass
+                        except BaseException as error:
+                            outcome = self._stream_error_outcome(error)
+                            await join_cleanup(
+                                self._finish_stream_attempt(
+                                    source_lifetime,
+                                    state,
+                                    permit,
+                                    source,
+                                    iterator,
+                                    outcome,
+                                )
+                            )
+                            self._raise_stream_outcome(outcome)
+                        else:
+                            del extra
+                            outcome = _StreamOutcome(
+                                "failure",
+                                RuntimeError("provider_stream_extra_after_terminal"),
+                                "duplicate_terminal_speech_chunk",
+                            )
+                            await join_cleanup(
+                                self._finish_stream_attempt(
+                                    source_lifetime,
+                                    state,
+                                    permit,
+                                    source,
+                                    iterator,
+                                    outcome,
+                                )
+                            )
+                            self._raise_stream_outcome(outcome)
+                        await join_cleanup(
+                            self._finish_stream_attempt(
+                                source_lifetime,
+                                state,
+                                permit,
+                                source,
+                                iterator,
+                                _StreamOutcome("success"),
+                            )
+                        )
+                        if operation is not None:
+                            operation.suspend_body()
+                        try:
+                            yield chunk
+                        finally:
+                            if operation is not None:
+                                operation.resume_body()
+                        return
+                    if not chunk.pcm:
                         outcome = _StreamOutcome(
                             "failure",
-                            RuntimeError("provider_stream_extra_after_terminal"),
-                            "duplicate_terminal_speech_chunk",
+                            ValueError("empty nonterminal speech chunk"),
+                            "empty_nonterminal_speech_chunk",
                         )
                         await join_cleanup(
                             self._finish_stream_attempt(
+                                source_lifetime,
                                 state,
                                 permit,
                                 source,
                                 iterator,
                                 outcome,
                             )
                         )
                         self._raise_stream_outcome(outcome)
-                    await join_cleanup(
-                        self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            _StreamOutcome("success"),
+                    first_payload_sent = True
+                    try:
+                        if operation is not None:
+                            operation.suspend_body()
+                        try:
+                            yield chunk
+                        finally:
+                            if operation is not None:
+                                operation.resume_body()
+                    except BaseException as error:
+                        outcome = self._stream_error_outcome(
+                            error,
+                            cancellation_evidence="stream_cancelled_after_payload",
                         )
-                    )
-                    yield chunk
-                    return
-                if not chunk.pcm:
-                    outcome = _StreamOutcome(
-                        "failure",
-                        ValueError("empty nonterminal speech chunk"),
-                        "empty_nonterminal_speech_chunk",
-                    )
-                    await join_cleanup(
-                        self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            outcome,
+                        await join_cleanup(
+                            self._finish_stream_attempt(
+                                source_lifetime, state, permit, source, iterator, outcome
+                            )
                         )
-                    )
-                    self._raise_stream_outcome(outcome)
-                first_payload_sent = True
-                try:
-                    yield chunk
-                except BaseException as error:
-                    outcome = self._stream_error_outcome(
-                        error,
-                        cancellation_evidence="stream_cancelled_after_payload",
-                    )
-                    await join_cleanup(
-                        self._finish_stream_attempt(state, permit, source, iterator, outcome)
-                    )
-                    self._raise_stream_outcome(outcome)
-            continue
-        raise RuntimeError("retry policy exhausted")
+                        self._raise_stream_outcome(outcome)
+                continue
+            raise RuntimeError("retry policy exhausted")
 
     @staticmethod
     def _stream_error_outcome(
         error: BaseException,
         *,
         cancellation_evidence: str = "stream_cancelled",
     ) -> _StreamOutcome:
         if isinstance(error, (ProviderNotSentCancellation, ProviderNotSentError)):
             return _StreamOutcome("not_sent", error)
         if isinstance(error, TransientProviderError):
@@ -520,37 +589,39 @@ class AttemptRunner:
         while True:
             linked = current.__cause__ or current.__context__
             if linked is None or id(linked) in seen:
                 break
             seen.add(id(linked))
             current = linked
         current.__context__ = secondary
 
     async def _finish_stream_attempt(
         self,
+        source_lifetime: _SourceLifetime,
         state: _AttemptState,
         permit: CircuitBreakerPermit | None,
         source: object | None,
         iterator: object | None,
         outcome: _StreamOutcome,
     ) -> str:
         try:
             await close_streams(iterator, source)
         except BaseException as close_error:
             try:
                 await self._record_provider_abort(permit)
             except BaseException as abort_error:
                 self._retain_stream_error_context(close_error, abort_error)
             if outcome.error is not None:
                 self._retain_stream_error_context(close_error, outcome.error)
             raise
 
+        source_lifetime.closed = True
         if outcome.kind == "success":
             await self._settle(state)
             await self._record_provider_success(permit)
             return "settled"
         if outcome.kind == "not_sent":
             not_sent_error = cast(
                 ProviderNotSentCancellation | ProviderNotSentError,
                 outcome.error,
             )
             try:

## tests/integration/providers/test_attempt_operation_lifetime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/providers/test_attempt_operation_lifetime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_attempt_operation_lifetime.py
index e69de29..329a813 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/providers/test_attempt_operation_lifetime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_attempt_operation_lifetime.py
@@ -0,0 +1,273 @@
+from __future__ import annotations
+
+import asyncio
+from datetime import UTC, datetime
+
+import pytest
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
+from tuntun_core.services.providers.attempts import (
+    AttemptRunner,
+    RetryPolicy,
+    TransientProviderError,
+)
+from tuntun_testing.fake_clock import FakeClock
+from tuntun_testing.fake_providers import (
+    RecordingBudget,
+    RecordingRouteAuthorizer,
+    RecordingTurnAttempts,
+)
+
+from tests.integration.providers.test_attempt_runner import (
+    _BlockingSettlementBudget,
+    _reasoning_template,
+    _tts_template,
+)
+from tests.integration.providers.test_attempt_stream_cleanup import _ReadFailureSource
+from tests.integration.providers.test_output_pipeline import output_pipeline_case
+from tests.integration.providers.test_output_stream_cleanup import _retain_actual_streams
+
+
+@pytest.mark.asyncio
+async def test_drain_covers_preauthorization_and_ends_before_caller() -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = RecordingBudget(clock)
+    tracker = PrivacyOperationTracker(None)
+    template = _reasoning_template()
+    binding = tracker.admit_turn(
+        household_id=template.household_id, turn_id=template.turn_id, permit=None
+    )
+    entered, release, returned, caller_release = (asyncio.Event() for _ in range(4))
+
+    async def preauthorize(_template):
+        entered.set()
+        await release.wait()
+
+    async def invoke(_route, _consumption):
+        return "ok"
+
+    runner = AttemptRunner(
+        RecordingRouteAuthorizer(clock),
+        budget,
+        RecordingTurnAttempts(budget),
+        clock,
+        pre_reservation_authorizer=preauthorize,
+        operations=tracker,
+    )
+
+    async def caller():
+        assert await runner.run(template, RetryPolicy(1, 0), invoke) == "ok"
+        returned.set()
+        await caller_release.wait()
+
+    task = asyncio.create_task(caller())
+    try:
+        await asyncio.wait_for(entered.wait(), 1)
+        drain = tracker.seal_turn(binding)
+        assert budget.reservation_ids == []
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        release.set()
+        await asyncio.wait_for(returned.wait(), 1)
+        drain.require_drained()
+        assert not task.done()
+    finally:
+        release.set()
+        caller_release.set()
+        await task
+
+
+def _setup(template, budget_type=RecordingBudget):
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = budget_type(clock)
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(
+        household_id=template.household_id, turn_id=template.turn_id, permit=None
+    )
+    runner = AttemptRunner(
+        RecordingRouteAuthorizer(clock),
+        budget,
+        RecordingTurnAttempts(budget),
+        clock,
+        operations=tracker,
+    )
+    return runner, budget, tracker, binding
+
+
+@pytest.mark.asyncio
+async def test_repeated_cancellation_holds_terminal_settlement() -> None:
+    template = _reasoning_template()
+    runner, budget, tracker, binding = _setup(template, _BlockingSettlementBudget)
+
+    async def invoke(_route, _consumption):
+        return "ok"
+
+    task = asyncio.create_task(runner.run(template, RetryPolicy(1, 0), invoke))
+    await asyncio.wait_for(budget.settle_started.wait(), 1)
+    drain = tracker.seal_turn(binding)
+    for _ in range(2):
+        task.cancel()
+        await asyncio.sleep(0)
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+    budget.allow_settle.set()
+    with pytest.raises(asyncio.CancelledError):
+        await task
+    drain.require_drained()
+
+
+@pytest.mark.asyncio
+async def test_retry_delay_is_covered_and_seal_denies_second_attempt(monkeypatch) -> None:
+    template = _reasoning_template()
+    runner, budget, tracker, binding = _setup(template)
+    entered, release = asyncio.Event(), asyncio.Event()
+
+    async def delay(_policy, _index):
+        entered.set()
+        await release.wait()
+
+    monkeypatch.setattr(runner, "_delay", delay)
+
+    async def invoke(_route, _consumption):
+        raise TransientProviderError(503, "never_sent", "retry")
+
+    task = asyncio.create_task(runner.run(template, RetryPolicy(2, 0), invoke))
+    await asyncio.wait_for(entered.wait(), 1)
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    release.set()
+    with pytest.raises(RuntimeError, match="operation_turn_sealed"):
+        await task
+    assert len(budget.reservation_ids) == 1
+    drain.require_drained()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("close_kind", ["normal", "failure", "factory_rejection"])
+async def test_suspended_stream_migrates_driver_and_closes_after_seal(close_kind) -> None:
+    template = _tts_template()
+    runner, budget, tracker, binding = _setup(template)
+    source = _ReadFailureSource(template.request_id, budget)
+
+    def invoke(route, _consumption):
+        source.bind(route)
+        return source
+
+    stream = runner.stream(template, RetryPolicy(1, 0), invoke)
+
+    async def first_driver():
+        return await anext(stream)
+
+    chunk = await asyncio.create_task(first_driver())
+    assert chunk.pcm == b"pcm"
+    await asyncio.sleep(0)
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+    failure = RuntimeError("close rejected")
+
+    async def failing_close():
+        raise failure
+
+    def rejecting_factory(_loop, coroutine, **kwargs):
+        raise failure
+
+    try:
+        if close_kind == "failure":
+            source.aclose = failing_close
+        elif close_kind == "factory_rejection":
+            loop.set_task_factory(rejecting_factory)
+        if close_kind == "normal":
+            await stream.aclose()
+            assert source.closed
+            drain.require_drained()
+        else:
+            with pytest.raises(RuntimeError) as caught:
+                await stream.aclose()
+            assert caught.value is failure
+            with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+                drain.require_drained()
+    finally:
+        loop.set_task_factory(original_factory)
+
+
+@pytest.mark.asyncio
+async def test_never_started_stream_enters_nothing() -> None:
+    template = _tts_template()
+    runner, budget, tracker, binding = _setup(template)
+
+    def invoke(_route, _consumption):
+        raise AssertionError("must not invoke")
+
+    stream = runner.stream(template, RetryPolicy(1, 0), invoke)
+    tracker.seal_turn(binding).require_drained()
+    await stream.aclose()
+    assert budget.reservation_ids == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("exit_point", ["payload", "final", "injected_error"])
+async def test_actual_output_pipeline_preserves_original_streams_across_drivers(
+    monkeypatch, exit_point
+) -> None:
+    pipeline, _, response, route, context, budget, attempts = output_pipeline_case.__wrapped__()
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(
+        household_id=context.household_id, turn_id=context.turn_id, permit=None
+    )
+    pipeline._attempt_runner._operations = tracker
+    runners, sources = _retain_actual_streams(pipeline, monkeypatch)
+    outer = pipeline.synthesize(await pipeline.validate(response, route), context)
+
+    async def drive():
+        return await anext(outer)
+
+    try:
+        assert (await asyncio.create_task(drive())).pcm
+        if exit_point == "final":
+            assert (await asyncio.create_task(drive())).final
+        await asyncio.sleep(0)
+        drain = tracker.seal_turn(binding)
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        if exit_point == "injected_error":
+            error = RuntimeError("consumer failed")
+            with pytest.raises(RuntimeError) as caught:
+                await outer.athrow(error)
+            assert caught.value is error
+        else:
+            await outer.aclose()
+        drain.require_drained()
+        assert len(runners) == len(sources) == 1
+        assert runners[0].ag_frame is sources[0].ag_frame is None
+        assert len(budget.terminal_pairs) == len(attempts.completed) == 1
+    finally:
+        await outer.aclose()
+
+
+@pytest.mark.asyncio
+async def test_completion_failure_after_proven_source_close_does_not_poison_tracker() -> None:
+    template = _tts_template()
+    runner, budget, tracker, binding = _setup(template)
+    source = _ReadFailureSource(template.request_id, budget)
+    failure = RuntimeError("completion failed")
+
+    def complete(*_args):
+        raise failure
+
+    runner._turn_attempts.complete_reservation = complete
+
+    def invoke(route, _consumption):
+        source.bind(route)
+        return source
+
+    stream = runner.stream(template, RetryPolicy(1, 0), invoke)
+    await anext(stream)
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError) as caught:
+        await stream.aclose()
+    assert caught.value is failure
+    assert source.closed
+    drain.require_drained()
