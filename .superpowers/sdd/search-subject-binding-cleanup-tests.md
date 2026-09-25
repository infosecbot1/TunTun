# Shared search subject binding: cleanup regression appendix

2026-09-24, ROOT source-only. Not implementation/runtime authorization and not
executed evidence. Integrate with the complete binding plan before dispatch.

Target new file: `tests/integration/search/test_search_subject_preparation_cleanup.py`.
This module exercises the actual context provider, bridge and both runners with
an explicitly synthetic neutral source port. It does **not** prove production
source registration, authenticated identity, SQL admission, status completion,
quiescence or restart. Those remain separate mandatory integration gates.

These new-interface supporting tests are not the primary behavioral RED proof:
missing module/constructor/method errors on the old source are setup failures.
The main plan must supply the genuine existing-path identity-race RED separately.

Complete proposed module follows. No SQL, filesystem writes, provider transport,
credentials, native authentication, listener, robot or installed state is used.
Prompt files are read through the existing local PersonaBuilder. Test clocks and
identity facts are synthetic. Every spawned task has finite event waits and a
finally cancel/join path. There are eight selected cases (2 + 1 + 1 + 4).

```python
"""Bounded preparation lifetime; synthetic source, real provider/bridge/runners."""

# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from tuntun_contracts.identity import PersonaProjection
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    ActiveSessionContext,
    PersonalizedTurnContextProvider,
    SessionLanguageRegistry,
    TranscribedTurn,
)
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.search.subject_binding import SearchSubjectSnapshot
from tuntun_core.workflows.conversation import (
    SYNTHETIC_NO_PROVIDER_TRANSPORT,
    LinearConversationEngine,
    TurnRequest,
)
from tuntun_core.workflows.langgraph_adapter import LangGraphConversationEngine

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 9, 24, tzinfo=UTC)
GUEST = PersonaProjection(
    role="guest", context="general", tone="neutral", depth="brief", learning_level="none"
)
TRANSCRIPT = TranscribedTurn("Hello", "en")


class _Clock:
    def now(self):
        return NOW


class _Sessions:
    """Deterministic lease exit boundary, not a session-admission authority."""

    def __init__(self):
        self.context = ActiveSessionContext(uuid4(), uuid4())
        self.gate_exit = False
        self.exit_entered = asyncio.Event()
        self.exit_release = asyncio.Event()
        self.exit_error = None

    @asynccontextmanager
    async def active_context_lease(self, turn_id):
        del turn_id
        try:
            yield self.context
        finally:
            if self.gate_exit:
                self.exit_entered.set()
                await self.exit_release.wait()
            if self.exit_error is not None:
                raise self.exit_error


class _ForbiddenFallback:
    async def require_current_for_turn(self, turn_id):
        raise AssertionError("bound source must not read independent identity")

    async def get_persona_projection(self, *args):
        raise AssertionError("bound source must not read independent profile")


class _Source:
    """Synthetic port; uses genuine bridge captures without claiming production issuance."""

    def __init__(self):
        self.bridge = _SearchStatusBridge(process_epoch=uuid4(), clock=_Clock())
        self.bridge._configure_subject_source(self)
        self.producer = None
        self.context = None
        self.capture = None
        self.bound = False
        self.hold_next = False
        self.prepare_entered = asyncio.Event()
        self.prepare_release = asyncio.Event()
        self.turn_releases = []

    def bind_producer(self, producer):
        assert self.producer is None
        self.producer = producer

    async def prepare_subject(self, producer, session, turn_id):
        assert producer is self.producer
        capture = self.bridge._prepare_subject(self, session.household_id, turn_id, session.id)
        self.capture = capture
        self.bridge._set_subject(
            self,
            capture,
            SearchSubjectSnapshot(
                session.household_id, turn_id, session.id, "guest", None,
                None, ProfileClass.GUEST, NOW + timedelta(minutes=1),
            ),
        )
        try:
            if self.hold_next:
                self.hold_next = False
                self.prepare_entered.set()
                await self.prepare_release.wait()
            return GUEST, capture
        except BaseException:
            self.bridge._release_subject_capture(self, capture)
            raise

    def bind_context(self, producer, capture, context):
        assert producer is self.producer
        self.bridge._bind_subject_context(self, capture, context)
        self.context = context
        self.bound = True

    def release_capture(self, producer, capture):
        assert producer is self.producer
        self.bridge._release_subject_capture(self, capture)

    def release_turn(self, producer, turn_id):
        assert producer is self.producer
        self.turn_releases.append(turn_id)
        self.bridge._release_subject_preparation(self, turn=turn_id)

    def release_session(self, producer, session_id):
        assert producer is self.producer
        self.bridge._release_subject_preparation(self, session=session_id)


def _case():
    sessions, source = _Sessions(), _Source()
    provider = PersonalizedTurnContextProvider(
        sessions, _ForbiddenFallback(), _ForbiddenFallback(), SessionLanguageRegistry(),
        ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))), _Clock(),
        search_subjects=source,
    )
    return provider, sessions, source


@pytest.mark.parametrize("failure", ("cancel", "exit_error"))
async def test_preparation_is_retired_when_lease_exit_does_not_return(failure):
    provider, sessions, source = _case()
    turn_id = uuid4()
    sessions.gate_exit = True
    expected_error = RuntimeError("synthetic lease exit failure")
    if failure == "exit_error":
        sessions.exit_error = expected_error
    task = asyncio.create_task(provider.prepare(turn_id, TRANSCRIPT))
    try:
        await asyncio.wait_for(sessions.exit_entered.wait(), 2)
        assert source.bound
        assert source.bridge._subject_preparation is not None
        if failure == "cancel":
            task.cancel("synthetic exit cancellation")
            with pytest.raises(asyncio.CancelledError, match="synthetic exit cancellation"):
                await asyncio.wait_for(task, 2)
        else:
            sessions.exit_release.set()
            with pytest.raises(RuntimeError) as caught:
                await asyncio.wait_for(task, 2)
            assert caught.value is expected_error
        assert source.bridge._subject_preparation is None
        assert source.bridge._slot is None
    finally:
        sessions.exit_release.set()
        if not task.done():
            task.cancel()
        await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), 2)


async def test_late_builder_cannot_publish_or_clear_replacement_capture():
    provider, _sessions, source = _case()
    turn_id = uuid4()
    source.hold_next = True
    late = asyncio.create_task(provider.prepare(turn_id, TRANSCRIPT))
    try:
        await asyncio.wait_for(source.prepare_entered.wait(), 2)
        old_capture = source.capture
        provider.on_turn_ended(turn_id)
        current = await asyncio.wait_for(provider.prepare(turn_id, TRANSCRIPT), 2)
        current_capture = source.capture
        assert current_capture is not old_capture
        source.prepare_release.set()
        with pytest.raises(PermissionError):
            await asyncio.wait_for(late, 2)
        # A late source/provider finally must not erase the newer same-turn token.
        assert source.bridge._subject_preparation.capture is current_capture
        assert source.bridge._subject_for_context(turn_id, current).kind == "guest"
        assert source.bridge._slot is None
    finally:
        source.prepare_release.set()
        if not late.done():
            late.cancel()
        await asyncio.wait_for(asyncio.gather(late, return_exceptions=True), 2)
        provider.on_turn_ended(turn_id)


async def test_session_end_retires_capture_and_clears_language_without_status():
    provider, sessions, source = _case()
    turn_id = uuid4()
    await provider.prepare(turn_id, TRANSCRIPT)
    assert provider._languages.contains(sessions.context.id)
    await provider.on_session_ended(sessions.context.id)
    assert not provider._languages.contains(sessions.context.id)
    assert source.bridge._subject_preparation is None
    assert source.bridge._slot is None


class _Ports:
    def __init__(self):
        self.finished = []
        self.generated = 0

    async def start(self, turn_id):
        pass

    async def transcribe(self, wav):
        return TRANSCRIPT

    async def generate(self, context):
        self.generated += 1
        return "Synthetic answer"

    async def synthesize(self, answer):
        return b"synthetic-pcm"

    async def play(self, turn_id, pcm):
        pass

    async def finish(self, turn_id):
        self.finished.append(turn_id)


class _UnreachedSearch:
    async def decide(self, turn_id, context):
        raise AssertionError("rejected results must not start a search decision")

    async def answer(self, turn_id, plan):
        raise AssertionError("rejected results must not answer")

    async def close_turn(self, turn_id, reason):
        raise AssertionError("preparation-only cleanup must not invent a search owner")


@pytest.mark.parametrize("runner", ("linear", "langgraph"))
@pytest.mark.parametrize("stop_before_search", (True, False))
async def test_runner_always_retires_preparation(runner, stop_before_search):
    provider, _sessions, source = _case()
    ports, turn_id = _Ports(), uuid4()
    engine_type = LinearConversationEngine if runner == "linear" else LangGraphConversationEngine
    engine = engine_type(
        ports,
        context_provider=provider,
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        controlled_search=_UnreachedSearch() if stop_before_search else None,
        accepts_results=lambda _turn: not (stop_before_search and source.bound),
    )
    result = await asyncio.wait_for(engine.run(TurnRequest(turn_id, b"synthetic-wav")), 3)
    assert result.spoken is (not stop_before_search)
    assert ports.generated == (0 if stop_before_search else 1)
    assert ports.finished == [turn_id]
    assert source.turn_releases == [turn_id]
    assert source.bridge._subject_preparation is None
    assert source.bridge._slot is None
    assert not engine.cleanup_reason_codes
    if runner == "langgraph":
        assert engine.checkpoint_count() == 0
        assert engine.cancellation_count() == 0
```

After the primary existing-path RED and implementation, the finite gate is:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q tests/integration/search/test_search_subject_preparation_cleanup.py
```

The main plan must add this exact path to its lint/format checks. No production
claim follows from a synthetic source port alone. A passing run must retain all
raw command/results and show no surviving task handle before runtime handback.
