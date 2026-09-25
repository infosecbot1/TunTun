# Shared Search Subject Binding First Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Admit production controlled search only from the exact context produced from one frozen trusted identity observation, with a current subject/deletion check in its original start writer.

**Architecture:** Preserve `prepare()` and `decide(ProviderTurnContext)`. One bridge-owned preparation slot binds the original context by object identity, then transfers immutable subject facts into the original start permit. Production composition connects the same authority adapter to personalization and search; service layers contain no SQL/bootstrap imports.

**Tech Stack:** Python `==3.12.*`, existing pytest/pytest-asyncio, SQLCipher and `.venv`; no dependency changes.

## Global Constraints

- SOURCE-ONLY drafting. This evolving plan is not runtime or implementation authorization.
- Required cwd: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Accepted strict-read dependency: container SHA256 `bd65faabfd26b52d0795c58915a4ff6ac8a5eb5253b15c58286f605f4415390a`; preserve unrelated dirty changes.
- ROOT-owned prerequisite discovered by the genuine baseline: real adult/owner ProfileService defaults `general/neutral/standard/none` must be admitted by PersonaBuilder's closed matrix. ROOT owns that separate narrow repair and test; do not change profile defaults, use a fake projection, or include persona_builder.py in this task's edits. Require its accepted evidence before claiming the binding RED/GREEN.
- No migration, sidecar, target quiesce, deletion completion, restart authority, installed recognition, external/provider/network, credentials, listener, robot, VPN, dependency or Git actions.
- Installed `_GuestOnlyIdentity` serves the separate live-voice path. Leave it and that composition unchanged; do not enable controlled search there.
- Generic controlled-search identity injection remains a trusted composition dependency. Raw UUID, SQL absence, `AuthContext`, arbitrary `None`, or context equality is not an identity producer.
- One preparation slot and one existing original operation slot; no capture dictionary or retained context history.
- Clearing preparation never clears an operation slot, transaction, native original, provider/accounting owner or unresolved acknowledgment.
- Every body below is proposed code, not observed running behavior. ROOT reviews the complete plan and test source before dispatch.

---

## Scope and source reconciliation

ROOT approved the exact-context-by-private-slot refinement after reviewing
`.superpowers/sdd/profile-search-context-binding-integration-map.md`. No public
wrapper or new public `ProviderTurnContext` field is needed. Both runners still
pass the original context to `decide`; their unconditional terminal cleanup now
retires preparations even before the existing search-decision flag is set.

`compose_controlled_search` and `install_simulated_guest_app` are separate real
composition points. The latter must use the former's exact identity/profile
objects and reject an independent prebuilt provider. Low-level synthetic status
fixtures remain unconfigured and make no binding claim; there is no public
`allow_unbound` flag and every real production composition installs mandatory
binding on its existing bridge.

The accepted strict read remains a tested compatibility boundary. Its SQL parser
is moved into a private SQLCipher adapter function used by both the existing
method and the start writer, avoiding diverging definitions of current authority.

## File map

All production paths start with `apps/core/src/tuntun_core/`.

- Create `services/search/subject_binding.py`: immutable facts and opaque token only.
- Create `adapters/sqlcipher/search_subject_authority.py`: existing strict query/parser, no new authority API.
- Modify `services/personalized_turn_context.py`: optional private producer port; exact emitted context bind; synchronous preparation retirement.
- Modify `services/search/status_writes.py`: one preparation slot and transfer to real start permit, native claim-bound read facet.
- Modify `services/search/operation_handoff.py`: forward original context into existing begin.
- Modify `services/search/workflow.py`: authority before start, compare frozen facts, reuse prepared authority.
- Modify `adapters/sqlcipher/search_status_repository.py`: same-original-writer expiry/current-generation/deletion recheck before sequence allocation.
- Modify `bootstrap/container.py`: shared producer, exact composition enforcement; no installed live-voice edit.
- Modify `workflows/conversation.py` and `workflows/langgraph_adapter.py`: synchronous preparation-only cleanup in both unconditional finally paths. `nodes.py` keeps passing the unchanged exact object.
- New focused tests and existing composition corrections are specified below.

### Task 1: End-to-end current-process capture and admission binding

This task is indivisible at the production activation boundary. Do not activate
the new producer without the start-writer check, or enforce production binding
without both runner cleanup paths. Current-process proof only; no restart claim.

**Interfaces:** `SearchSubjectSnapshot` is immutable data, never permission by
itself. `SearchSubjectCapture` is bridge-issued and compared by `is`. Only the
configured production source may publish the actual producer's original context.
`_WorkerFacet.subject_for_start` requires the genuine existing claimed original
transaction before returning its retained facts.

- [ ] **Step 1: Add the focused tests supplied in this plan and observe the selected RED gates before production edits.**
- [ ] **Step 2: Add the complete neutral value module.**

`services/search/subject_binding.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from tuntun_core.domain.profile import ProfileClass


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class SearchSubjectCapture:
    def __init__(self) -> None:
        raise TypeError("search_subject_capture_opaque")


@dataclass(frozen=True, slots=True)
class SearchSubjectSnapshot:
    household_id: UUID
    turn_id: UUID
    context_session_id: UUID
    kind: Literal["verified", "guest"]
    subject_id: UUID | None
    subject_authority_generation: int | None
    profile_class: ProfileClass
    expires_at: datetime

    def __post_init__(self) -> None:
        for value in (self.household_id, self.turn_id, self.context_session_id):
            if type(value) is not UUID or value.int == 0:
                raise ValueError("search_subject_binding_invalid")
        if (
            type(self.expires_at) is not datetime
            or self.expires_at.tzinfo is None
            or self.expires_at.utcoffset() is None
            or type(self.profile_class) is not ProfileClass
        ):
            raise ValueError("search_subject_binding_invalid")
        if self.kind == "guest":
            valid = (
                self.subject_id is None
                and self.subject_authority_generation is None
                and self.profile_class is ProfileClass.GUEST
            )
        elif self.kind == "verified":
            valid = (
                type(self.subject_id) is UUID
                and self.subject_id.int != 0
                and type(self.subject_authority_generation) is int
                and 1 <= self.subject_authority_generation <= (1 << 63) - 1
                and self.profile_class is not ProfileClass.GUEST
            )
        else:
            valid = False
        if type(self.kind) is not str or not valid:
            raise ValueError("search_subject_binding_invalid")
```

- [ ] **Step 3: Add the shared SQL adapter parser and reuse it from the accepted method.**

`adapters/sqlcipher/search_subject_authority.py`:

```python
from uuid import UUID

from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


def require_current_search_subject(
    transaction: UnitOfWorkProtocol, *, household_id: UUID, subject_id: UUID
) -> tuple[str, int]:
    if any(type(value) is not UUID or value.int == 0 for value in (household_id, subject_id)):
        raise PermissionError("search_subject_authority_unavailable")
    row = transaction.exec_driver_sql(
        "SELECT s.profile_class,s.active,s.revoked_at,s.authority_generation,"
        "EXISTS(SELECT 1 FROM idempotency_receipts AS jobs "
        "WHERE jobs.operation='profile.delete' AND jobs.scope=?) "
        "FROM subjects AS s WHERE s.id=? AND s.household_id=?",
        (f"profile:{subject_id}", str(subject_id), str(household_id)),
    ).fetchone()
    if row is None:
        raise PermissionError("search_subject_authority_unavailable")
    profile_value, active, revoked_at, generation, deletion_exists = row
    if (
        type(profile_value) is not str
        or profile_value not in {"owner", "adult", "k2", "n1"}
        or type(active) is not int
        or active != 1
        or revoked_at is not None
        or type(generation) is not int
        or not 1 <= generation <= 9_223_372_036_854_775_807
        or type(deletion_exists) is not int
        or deletion_exists not in (0, 1)
    ):
        raise PermissionError("search_subject_authority_unavailable")
    if deletion_exists == 1:
        raise PermissionError("search_subject_deletion_pending")
    return profile_value, generation
```

In `bootstrap/container.py` add this import:

```python
from tuntun_core.adapters.sqlcipher.search_subject_authority import require_current_search_subject
```

Replace only the nested `require_subject` function of the accepted
`_subject_authority` method with:

```python
        def require_subject(transaction: UnitOfWorkProtocol) -> tuple[str, int]:
            return require_current_search_subject(
                transaction, household_id=session.household_id, subject_id=subject_id
            )
```

Its existing exact argument checks, persona projection, rollback and on-loop
ProfileClass construction remain unchanged.

- [ ] **Step 4: Implement the one-slot bridge owner and native facet.**

In `status_writes.py` add imports:

```python
from tuntun_core.services.personalized_turn_context import ProviderTurnContext
from tuntun_core.services.search.subject_binding import SearchSubjectCapture, SearchSubjectSnapshot
```

Add this field to `SearchStatusStartPermit` after `_admitted_at`:

```python
    _subject: SearchSubjectSnapshot | None
```

Add this dataclass before `_StatusSlot`:

```python
@dataclass(slots=True)
class _SubjectPreparation:
    capture: SearchSubjectCapture
    household_id: UUID
    turn_id: UUID
    context_session_id: UUID
    subject: SearchSubjectSnapshot | None = None
    context: ProviderTurnContext | None = None
```

Add these two constructor assignments after `self._facet = _WorkerFacet(self)`:

```python
        self._subject_source: object | None = None
        self._subject_preparation: _SubjectPreparation | None = None
```

Add these methods to `_SearchStatusBridge`:

```python
    def _configure_subject_source(self, source: object) -> None:
        if source is None:
            _reject()
        with self._lock:
            if self._subject_source is not None or self._slot is not None:
                _reject()
            self._subject_source = source

    def _require_subject_source(self, source: object) -> None:
        with self._lock:
            if self._subject_source is None or self._subject_source is not source:
                _reject()

    def _prepare_subject(
        self, source: object, household: UUID, turn: UUID, session: UUID
    ) -> SearchSubjectCapture:
        for value in (household, turn, session):
            _uuid(value)
        with self._lock:
            if source is None or self._subject_source is not source or self._subject_preparation is not None:
                _reject()
            slot = self._slot
            if slot is not None and (
                not slot.retired
                or slot.route_removal is not None
                or (slot.attempt is not None and slot.attempt.original is not None)
            ):
                _reject()
            capture = object.__new__(SearchSubjectCapture)
            self._subject_preparation = _SubjectPreparation(capture, household, turn, session)
            return capture

    def _set_subject(
        self, source: object, capture: SearchSubjectCapture, subject: SearchSubjectSnapshot
    ) -> None:
        if type(subject) is not SearchSubjectSnapshot:
            _reject()
        with self._lock:
            prepared = self._subject_preparation
            if (
                self._subject_source is not source
                or prepared is None
                or prepared.capture is not capture
                or prepared.subject is not None
                or (prepared.household_id, prepared.turn_id, prepared.context_session_id)
                != (subject.household_id, subject.turn_id, subject.context_session_id)
            ):
                _reject()
            prepared.subject = subject

    def _bind_subject_context(
        self, source: object, capture: SearchSubjectCapture, context: ProviderTurnContext
    ) -> None:
        if type(context) is not ProviderTurnContext:
            _reject()
        now = self.clock.now()
        with self._lock:
            prepared = self._subject_preparation
            if (
                self._subject_source is not source
                or prepared is None
                or prepared.capture is not capture
                or prepared.subject is None
                or prepared.context is not None
                or prepared.subject.expires_at <= now
            ):
                _reject()
            prepared.context = context

    def _release_subject_capture(self, source: object, capture: SearchSubjectCapture) -> None:
        with self._lock:
            if self._subject_source is not source:
                _reject()
            prepared = self._subject_preparation
            if prepared is not None and prepared.capture is capture:
                self._subject_preparation = None

    def _subject_for_context(
        self, turn: UUID, context: ProviderTurnContext
    ) -> SearchSubjectSnapshot | None:
        with self._lock:
            if self._subject_source is None:
                return None
            prepared = self._subject_preparation
            if (
                prepared is None
                or prepared.turn_id != turn
                or prepared.context is not context
                or prepared.subject is None
            ):
                _reject()
            return prepared.subject

    def _release_subject_preparation(
        self, source: object, *, turn: UUID | None = None, session: UUID | None = None
    ) -> None:
        with self._lock:
            if self._subject_source is not source:
                _reject()
            prepared = self._subject_preparation
            if prepared is not None and (
                (turn is not None and prepared.turn_id == turn)
                or (session is not None and prepared.context_session_id == session)
            ):
                self._subject_preparation = None

    def _release_subject_context(self, turn: UUID, context: ProviderTurnContext) -> None:
        with self._lock:
            prepared = self._subject_preparation
            if prepared is not None and prepared.turn_id == turn and prepared.context is context:
                self._subject_preparation = None

    def _subject_for_start(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> SearchSubjectSnapshot | None:
        self._worker(permit, transaction, claiming=False)
        with self._lock:
            slot = self._slot
            if slot is None or slot.start is not permit:
                _reject()
            if self._subject_source is not None and permit._subject is None:
                _reject()
            return permit._subject
```

Replace `_SearchStatusBridge._begin` entirely:

```python
    def _begin(
        self,
        household: UUID,
        turn: UUID,
        session: UUID | None,
        owner: asyncio.Task[object] | None,
        *,
        provider_context: ProviderTurnContext | None = None,
    ) -> _StatusSlot:
        for value in (household, turn, session):
            _uuid(value)
        if owner is None:
            _reject()
        now = self.clock.now()
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("search_status_admitted_at")
        with self._lock:
            if self._slot is not None and (
                not self._slot.retired
                or self._slot.route_removal is not None
                or (self._slot.attempt is not None and self._slot.attempt.original is not None)
            ):
                _reject()
            subject = None
            if self._subject_source is not None:
                prepared = self._subject_preparation
                if (
                    prepared is None
                    or prepared.context is None
                    or prepared.context is not provider_context
                    or prepared.subject is None
                    or (prepared.household_id, prepared.turn_id, prepared.context_session_id)
                    != (household, turn, session)
                    or prepared.subject.expires_at <= now
                ):
                    _reject()
                subject = prepared.subject
            start = _mint(
                SearchStatusStartPermit,
                _issuer_id=self._issuer,
                _process_epoch=self.process_epoch,
                _owner_nonce=uuid4(),
                _household_id=household,
                _operation_id=uuid4(),
                _turn_id=turn,
                _context_session_id=session,
                _admitted_at=now.astimezone(UTC),
                _subject=subject,
            )
            slot = _StatusSlot(start, owner)
            slot.attempt = _attempt(start)
            self._slot = slot
            self._subject_preparation = None
            return slot
```

The atomic transfer above drops the context reference but retains immutable
facts in the real permit. It never touches an earlier retained original. Add
this method to `_WorkerFacet`:

```python
    def subject_for_start(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> SearchSubjectSnapshot | None:
        return self.__bridge._subject_for_start(permit, transaction)
```

- [ ] **Step 5: Bind personalization to the actual shared producer.**

In `personalized_turn_context.py` import the neutral capture type, and insert this
protocol after `ClockPort`:

```python
from tuntun_core.services.search.subject_binding import SearchSubjectCapture


class SearchSubjectContextPort(Protocol):
    def bind_producer(self, producer: PersonalizedTurnContextProvider) -> None: ...

    async def prepare_subject(
        self,
        producer: PersonalizedTurnContextProvider,
        session: ActiveSessionContext,
        turn_id: UUID,
    ) -> tuple[PersonaProjection, SearchSubjectCapture]: ...

    def bind_context(
        self,
        producer: PersonalizedTurnContextProvider,
        capture: SearchSubjectCapture,
        context: ProviderTurnContext,
    ) -> None: ...

    def release_turn(self, producer: PersonalizedTurnContextProvider, turn_id: UUID) -> None: ...

    def release_capture(
        self, producer: PersonalizedTurnContextProvider, capture: SearchSubjectCapture
    ) -> None: ...

    def release_session(
        self, producer: PersonalizedTurnContextProvider, session_id: UUID
    ) -> None: ...
```

Add keyword-only constructor
parameter `search_subjects: SearchSubjectContextPort | None = None` after `clock`,
and these assignments after the existing `_clock` assignment:

```python
        self._search_subjects = search_subjects
        if search_subjects is not None:
            search_subjects.bind_producer(self)
```

Replace `prepare` and `on_session_ended`, and add `on_turn_ended`:

```python
    async def prepare(self, turn_id: UUID, transcript: TranscribedTurn) -> ProviderTurnContext:
        if type(turn_id) is not UUID:
            raise TypeError("turn_id must be an exact UUID")
        if type(transcript) is not TranscribedTurn:
            raise TypeError("transcript must be an exact TranscribedTurn")
        source = self._search_subjects
        capture = None
        try:
            async with self._sessions.active_context_lease(turn_id) as session:
                if source is not None:
                    projection, capture = await source.prepare_subject(self, session, turn_id)
                else:
                    decision = await self._identity.require_current_for_turn(turn_id)
                    observed_at = self._clock.now()
                    subject_id = _safe_current_subject_id(decision, observed_at)
                    projection = (
                        _GUEST_PROJECTION
                        if subject_id is None
                        else await self._profiles.get_persona_projection(
                            session.household_id, subject_id, observed_at
                        )
                    )
                if type(projection) is not PersonaProjection:
                    raise TypeError("profile projection must be an exact PersonaProjection")
                mode = self._languages.detect(session.id, transcript)
                messages = self._contexts.messages(projection, mode, transcript.text)
                context = ProviderTurnContext(
                    messages=messages,
                    reply_mode=mode,
                    prompt_bundle_sha256=self._contexts.prompt_bundle_sha256,
                    provider_messages_sha256=provider_messages_sha256(messages),
                )
                if source is not None and capture is not None:
                    source.bind_context(self, capture, context)
                return context
        except BaseException:
            if source is not None and capture is not None:
                source.release_capture(self, capture)
            raise

    def on_turn_ended(self, turn_id: UUID) -> None:
        if self._search_subjects is not None:
            self._search_subjects.release_turn(self, turn_id)

    async def on_session_ended(self, session_id: UUID) -> None:
        if self._search_subjects is not None:
            self._search_subjects.release_session(self, session_id)
        self._languages.clear(session_id)
```

- [ ] **Step 6: Implement the shared production source and enforce composition identity.**

Add imports to `bootstrap/container.py`:

```python
from tuntun_core.services.personalized_turn_context import _GUEST_PROJECTION
from tuntun_core.services.search.subject_binding import SearchSubjectCapture, SearchSubjectSnapshot
```

Add optional keyword parameter `status: _SearchStatusBridge | None = None` to
the private `_ProductionSearchTurnAuthorityProvider` constructor. The default
supports its existing isolated strict-read regression only: `prepare` and
capture reject missing/unconfigured status; this is not an unbound production
fallback. Add constructor assignments:

```python
        self._status = status
        self._context_producer: PersonalizedTurnContextProvider | None = None
```

Add these complete methods to that adapter:

```python
    def _binding_status(self) -> _SearchStatusBridge:
        status = self._status
        if type(status) is not _SearchStatusBridge:
            raise PermissionError("search_subject_binding_required")
        status._require_subject_source(self)
        return status

    def bind_producer(self, producer: PersonalizedTurnContextProvider) -> None:
        self._binding_status()
        if (
            type(producer) is not PersonalizedTurnContextProvider
            or self._context_producer is not None
            or producer._sessions is not self._sessions
            or producer._identity is not self._identity
            or producer._profiles is not self._profiles
            or producer._clock is not self._clock
            or producer._search_subjects is not self
        ):
            raise PermissionError("search_context_producer_mismatch")
        self._context_producer = producer

    def require_producer(self, producer: PersonalizedTurnContextProvider) -> None:
        self._binding_status()
        if type(producer) is not PersonalizedTurnContextProvider or producer is not self._context_producer:
            raise PermissionError("search_context_producer_mismatch")

    def _release_unstarted_producer(self, producer: PersonalizedTurnContextProvider) -> None:
        self.require_producer(producer)
        status = self._binding_status()
        # Installation is synchronous. Never reset an issued capture or original
        # in order to make a failed installation retryable.
        with status._lock:
            if status._subject_preparation is not None or status._slot is not None:
                raise RuntimeError("search_context_producer_already_used")
            self._context_producer = None

    async def prepare_subject(
        self,
        producer: PersonalizedTurnContextProvider,
        session: ActiveSessionContext,
        turn_id: UUID,
    ) -> tuple[PersonaProjection, SearchSubjectCapture]:
        self.require_producer(producer)
        status = self._binding_status()
        capture = status._prepare_subject(self, session.household_id, turn_id, session.id)
        try:
            decision = await self._identity.require_current_for_turn(turn_id)
            now = self._clock.now()
            if (
                type(decision) is not IdentityDecision
                or type(decision.status) is not IdentityStatus
                or type(decision.expires_at) is not datetime
                or decision.expires_at.tzinfo is None
                or decision.expires_at.utcoffset() is None
                or decision.expires_at <= now
            ):
                raise PermissionError("search_identity_unavailable")
            subject_id = decision.subject_id
            if decision.status is IdentityStatus.VERIFIED:
                if type(subject_id) is not UUID or subject_id.int == 0:
                    raise PermissionError("search_identity_unavailable")

                def read(tx: UnitOfWorkProtocol) -> tuple[str, int]:
                    assert subject_id is not None
                    return require_current_search_subject(
                        tx, household_id=session.household_id, subject_id=subject_id
                    )

                async with self._uow_factory() as uow:
                    class_value, generation = await uow.run_sync(read)
                    await uow.rollback()
                subject = SearchSubjectSnapshot(
                    session.household_id, turn_id, session.id, "verified", subject_id,
                    generation, ProfileClass(class_value), decision.expires_at,
                )
            else:
                if subject_id is not None:
                    raise PermissionError("search_identity_unavailable")
                subject = SearchSubjectSnapshot(
                    session.household_id, turn_id, session.id, "guest", None,
                    None, ProfileClass.GUEST, decision.expires_at,
                )
            if subject.expires_at <= self._clock.now():
                raise PermissionError("search_identity_unavailable")
            status._set_subject(self, capture, subject)
            projection = (
                _GUEST_PROJECTION
                if subject.subject_id is None
                else await self._profiles.get_persona_projection(
                    subject.household_id, subject.subject_id, now
                )
            )
            if type(projection) is not PersonaProjection or projection.role != subject.profile_class.value:
                raise PermissionError("search_profile_projection_stale")
            return projection, capture
        except BaseException:
            status._release_subject_capture(self, capture)
            raise

    def bind_context(
        self,
        producer: PersonalizedTurnContextProvider,
        capture: SearchSubjectCapture,
        context: ProviderTurnContext,
    ) -> None:
        self.require_producer(producer)
        self._binding_status()._bind_subject_context(self, capture, context)

    def release_turn(self, producer: PersonalizedTurnContextProvider, turn_id: UUID) -> None:
        self.require_producer(producer)
        self._binding_status()._release_subject_preparation(self, turn=turn_id)

    def release_capture(
        self, producer: PersonalizedTurnContextProvider, capture: SearchSubjectCapture
    ) -> None:
        self.require_producer(producer)
        self._binding_status()._release_subject_capture(self, capture)

    def release_session(self, producer: PersonalizedTurnContextProvider, session_id: UUID) -> None:
        self.require_producer(producer)
        self._binding_status()._release_subject_preparation(self, session=session_id)
```

In the existing `prepare` method replace the block starting `now = self._clock.now()`
through `identity_state = "identified"`, leaving privacy/consent/reasoning creation
after it unchanged, with:

```python
            now = self._clock.now()
            subject = self._binding_status()._subject_for_context(turn_id, provider_context)
            if (
                subject is None
                or subject.household_id != session.household_id
                or subject.context_session_id != session.id
                or subject.expires_at <= now
            ):
                raise PermissionError("search_subject_binding_required")
            subject_id = subject.subject_id
            profile_class = subject.profile_class
            identity_state = "guest" if subject.kind == "guest" else "identified"
            subject_generation = (
                1 if subject.subject_authority_generation is None else subject.subject_authority_generation
            )
```

Guest uses the existing downstream generation-1 sentinel only; its captured
generation remains None. There is no second identity read or persona selection.

In `compose_controlled_search`, inside its existing try block immediately before
`workflow = ControlledSearchWorkflow(...)`, construct the adapter once:

```python
            subject_contexts = _ProductionSearchTurnAuthorityProvider(
                sessions=sessions,
                identity=identity,
                profiles=profiles,
                uow_factory=uow_factory,
                privacy_authority=privacy_authority,
                consent_evidence=cast(
                    _SearchConsentEvidencePort,
                    self.task1_identity.identity_services.consent_evidence,
                ),
                clock=clock,
                status=status,
            )
```

Replace its inline `authority_provider=_ProductionSearchTurnAuthorityProvider(...)`
argument with `authority_provider=subject_contexts`. After constructing
`ControlledSearchProductionRuntime` and immediately before assigning
`self.controlled_search`, insert:

```python
            status._configure_subject_source(subject_contexts)
```

Thus earlier construction failure leaves the bridge unconfigured and retryable;
successful production composition enables mandatory binding exactly once.

In `install_simulated_guest_app`, after the actual provider-egress type check and
before `if context_provider is None`, insert:

```python
        subject_contexts: _ProductionSearchTurnAuthorityProvider | None = None
        if self.controlled_search is not None:
            workflow = self.controlled_search.workflow
            if type(workflow) is not ControlledSearchWorkflow:
                raise TypeError("production search subject binding required")
            authority = workflow._authority_provider
            if type(authority) is not _ProductionSearchTurnAuthorityProvider:
                raise TypeError("production search subject binding required")
            authority._binding_status()
            subject_contexts = authority
            if identity is not None and identity is not authority._identity:
                raise TypeError("production search identity context mismatch")
            if profiles is not None and profiles is not authority._profiles:
                raise TypeError("production search profile projection mismatch")
            identity = authority._identity
            profiles = authority._profiles
        elif controlled_search is not None:
            raise TypeError("production search subject binding required")
```

Add `search_subjects=subject_contexts` to the default
`PersonalizedTurnContextProvider` construction. Immediately after that construction
block and before `effective_controlled_search = controlled_search`, insert:

```python
        if subject_contexts is not None:
            subject_contexts.require_producer(context_provider)
```

Prebuilt providers must have been created with the same configured authority;
an equal provider, independent source, copied producer or fallback object fails.
The install path with no controlled runtime keeps ordinary behavior.

Installation publication is transactional only for this newly created context
producer: move the existing `register_session_ended_handler(...)` statement to
immediately after `self.offline_asr_lifecycle.bind(offline_recognizer)` and before
`self.simulated_guest_app = installed`. Add this local before the provider-building
`if context_provider is None`:

```python
        created_context_provider: PersonalizedTurnContextProvider | None = None
```

Wrap the whole remaining installation body (from that `if` through `return
installed`) in `try`. Immediately after the default provider constructor succeeds,
set `created_context_provider = context_provider`. The matching exact exception
handler is:

```python
        except BaseException as primary:
            if subject_contexts is not None and created_context_provider is not None:
                try:
                    subject_contexts._release_unstarted_producer(created_context_provider)
                except BaseException:
                    primary.add_note("unstarted search context producer rollback was denied")
            raise
```

This mechanical indentation change preserves every existing engine/dependency/
route/lifecycle operation. It does not release caller-owned prebuilt producers.
No live capture or original can be cleared by rollback. The handler registration
method is synchronous list append after callable validation; no await or user
callback occurs between successful registration and installed publication.

- [ ] **Step 7: Prepare authority before status ownership and transfer the original context.**

In `operation_handoff.py` import `ProviderTurnContext` from its service module.
Change only `begin` signature and its existing `_begin` call:

```python
    def begin(
        self, turn_id: UUID, *, provider_context: ProviderTurnContext | None = None
    ) -> _Record:
```

```python
            slot = self.status._begin(
                admission.household_id,
                turn_id,
                admission.context_session_id,
                asyncio.current_task(),
                provider_context=provider_context,
            )
```

Preserve `_admitted`, one-shot real TurnBinding check, lease entry, failure release
and record ownership unchanged. Replace `ControlledSearchWorkflow.decide` entirely:

```python
    async def decide(
        self, turn_id: UUID, context: ProviderTurnContext
    ) -> SearchBranchDecision:
        checked_turn_id = _require_turn_id(turn_id)
        if type(context) is not ProviderTurnContext:
            raise TypeError("exact provider turn context required")
        try:
            # Preserve actual admission before any authority/provider read, but
            # always retire this exact preparation if admission was withdrawn.
            admission, _binding = self._handoff._admitted(checked_turn_id)
            try:
                subject = self._handoff.status._subject_for_context(checked_turn_id, context)
                authority = await self._authority_provider.prepare(
                    turn_id=checked_turn_id, provider_context=context
                )
            except PermissionError:
                return _fail_closed_offline("search_authority_unavailable")
            except (TypeError, ValueError, RuntimeError):
                return _fail_closed_no_web("search_authority_unavailable")
            if type(authority) is not SearchTurnAuthorityContext:
                raise TypeError("exact search turn authority context required")
            if (
                authority.turn_id != checked_turn_id
                or authority.household_id != admission.household_id
                or authority.session_id != admission.context_session_id
            ):
                raise PermissionError("search_authority_admission_mismatch")
            if subject is not None and (
                authority.subject_id != subject.subject_id
                or authority.profile_class is not subject.profile_class
                or authority.subject_authority_generation
                != (1 if subject.subject_authority_generation is None else subject.subject_authority_generation)
                or authority.identity_state != ("guest" if subject.kind == "guest" else "identified")
            ):
                raise PermissionError("search_authority_subject_mismatch")
            record = self._handoff.begin(checked_turn_id, provider_context=context)
            try:
                ownership = self._handoff.status_start(record)
                await self._start_status(record, ownership=ownership)
                await self._enter_decision(record)
                branch = await self._decide(checked_turn_id, context, record, authority)
                self._handoff.check(record)
                if type(branch) is ControlledSearchPlannedBranch:
                    self._handoff.publish_plan(record, branch)
                else:
                    self._handoff.finish(record, "NO_WEB")
                return branch
            except BaseException as error:
                await self._handoff.failed(record, error)
                raise
        finally:
            self._handoff.status._release_subject_context(checked_turn_id, context)
```

Replace `_decide`'s signature and initial authority-preparation/validation block
through its admission mismatch check with:

```python
    async def _decide(
        self,
        checked_turn_id: UUID,
        context: ProviderTurnContext,
        record: _Record,
        authority: SearchTurnAuthorityContext,
    ) -> SearchBranchDecision:
        self._handoff.check(record)
```

The next existing statement is `try: intent = self._intent_builder.build(...)`;
retain that statement and all remaining policy/route logic unchanged.

- [ ] **Step 8: Add the serialized start-writer check.**

In `search_status_repository.py` import
`require_current_search_subject` from the SQLCipher adapter module. In
`start_in_uow`, immediately after the existing admission-mismatch check and
before `self._coverage(uow)`, add:

```python
        subject = self._status.subject_for_start(ownership, uow)
        if subject is not None:
            if (
                (subject.household_id, subject.turn_id, subject.context_session_id)
                != (household_id, turn_id, context_session_id)
                or subject.expires_at <= now
            ):
                raise PermissionError("search_subject_binding_expired_or_mismatched")
            if subject.subject_id is not None:
                current_class, current_generation = require_current_search_subject(
                    uow, household_id=household_id, subject_id=subject.subject_id
                )
                if (
                    current_class != subject.profile_class.value
                    or current_generation != subject.subject_authority_generation
                ):
                    raise PermissionError("search_subject_binding_stale")
```

The existing claim occurs before this code. Existing writer serialization and
original-UoW acknowledgment remain unchanged. Any denial happens before household
creation, watermark allocation or current insertion. Preparation release after
transfer cannot bypass this retained permit snapshot. Retrying an original start
uses the same snapshot and rechecks it; it cannot refresh generation or identity.

- [ ] **Step 9: Close preparation lifetime on both real runners.**

In `workflows/conversation.py` add `PersonalizedTurnContextProvider` to the existing
service import and add this module function:

```python
def _release_context_preparation(provider: object, turn_id: UUID) -> None:
    if type(provider) is PersonalizedTurnContextProvider:
        provider.on_turn_ended(turn_id)
```

In `LinearConversationEngine.run`'s finally block, immediately after
`cleanup_error: BaseException | None = None` add:

```python
            try:
                _release_context_preparation(self._context_provider, turn.turn_id)
            except BaseException as error:
                cleanup_error = error
```

In `langgraph_adapter.py` import that helper from `workflows.conversation`. In
its `run` finally block, after creating `cleanup_errors` and before checking
`ephemeral_written`, add:

```python
            try:
                _release_context_preparation(self._context_provider, turn_id)
            except BaseException as error:
                cleanup_errors.append(error)
                self.cleanup_reason_codes.append("context_preparation_release_failed")
```

These synchronous calls cannot lose cleanup to a second cancellation. They do
not depend on ephemeral lookup, result acceptance, decision-start flags, or a
search branch being returned. They do not close a status operation. The real
provider also retires preparation on construction failure and session end.

Also replace the Linear finally block's existing `if close_error is not None`
branch so a later close failure does not overwrite preparation cleanup failure:

```python
                if close_error is not None:
                    if cleanup_error is None:
                        cleanup_error = close_error
                    else:
                        cleanup_error.add_note("additional controlled search close failure")
                elif cancellation_observed and primary_error is None and cleanup_error is None:
                    cleanup_error = asyncio.CancelledError()
```

## Focused executable test module

### Existing-interface behavioral RED, before any new interfaces

ROOT has created `tests/integration/search/test_search_subject_binding_baseline.py`
and observed its behavioral RED (b59f55, terminal session 79905). Preserve that
exact file as the beforeimage; do not recreate it. Its complete current code is
reproduced below. It uses both real current prepare methods and
the existing constructors. The deliberate identity change happens after real
persona construction. The missing B row is not authority; the second identity
read itself is the regression. Catching the subsequent denial preserves that
specific assertion instead of confusing it with a missing-profile error. Earlier
0e572f (empty fixture admission capacity) and 237963 (closed persona matrix)
were setup failures, not this identity-race RED. The separate PersonaBuilder
dependency remains ROOT-owned, with acceptance pending its review/static checks.

```python
"""Existing-interface regression: one persona must not observe a second identity."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider,
    SessionLanguageRegistry,
    TranscribedTurn,
)
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator

from tests.fixtures.search_answer_path import answer_fixture
from tests.integration.api.test_guest_bootstrap import _Budget, _Reachy
from tests.integration.search.test_search_status_budget_writes import database, route_clock

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _NoDispatch:
    def __init__(self, fixture):
        pass

    def build_for(self, **kwargs):
        raise AssertionError("baseline cannot dispatch provider execution")


class _Identity:
    def __init__(self, subject, now):
        self.subject, self.now, self.calls = subject, now, 0

    async def require_current_for_turn(self, turn):
        self.calls += 1
        return IdentityDecision(
            status=IdentityStatus.VERIFIED,
            subject_id=self.subject,
            reason_code="synthetic-context-race",
            expires_at=self.now + timedelta(seconds=30),
        )


async def test_personalization_and_search_do_not_observe_two_identities(
    database, route_clock, catalog, budget_evidence
):
    async def forbidden(payload):
        raise AssertionError("baseline cannot call a provider")

    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=forbidden,
        orchestrators=_NoDispatch,
    ) as f:
        # The shared SQL fixture admits an unused turn. Retire only that genuine
        # empty binding before the real manager admits this regression's turn.
        assert f.workflow._handoff.current is None and f.bridge._slot is None
        fixture_binding = f.tracker.require_active_turn(
            household_id=f.admission.household_id, turn_id=f.admission.turn_id
        )
        f.tracker.seal_turn(fixture_binding).require_drained()
        f.tracker.retire_turn(fixture_binding)
        sessions = SessionManager(
            TurnCoordinator(
                _Budget(),
                _Reachy(),
                f.clock,
                privacy_authority=f.privacy,
                operations=f.tracker,
            )
        )
        admission = await sessions.open(f.adult.household_id, uuid4(), context_session_id=uuid4())
        identity = _Identity(f.adult.id, f.clock.now())
        profiles = f.identity_services.profiles
        provider = PersonalizedTurnContextProvider(
            sessions,
            identity,
            profiles,
            SessionLanguageRegistry(),
            ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
            f.clock,
        )
        authority = _ProductionSearchTurnAuthorityProvider(
            sessions=sessions,
            identity=identity,
            profiles=profiles,
            uow_factory=database.factory,
            privacy_authority=f.privacy,
            consent_evidence=f.identity_services.consent_evidence,
            clock=f.clock,
        )
        try:
            context = await provider.prepare(
                admission.turn_id, TranscribedTurn("current synthetic weather", "en")
            )
            assert identity.calls == 1
            identity.subject = uuid4()
            result = failure = None
            try:
                result = await authority.prepare(turn_id=admission.turn_id, provider_context=context)
            except Exception as error:
                failure = error
            assert identity.calls == 1, "search reread identity after persona A was constructed"
            assert failure is None
            assert result.subject_id == f.adult.id
        finally:
            await sessions.finish(admission.turn_id)
```

Expected RED is the explicit `identity.calls == 1` assertion (observed 2), not an
import/setup/fixture failure. Stop and investigate any other outcome. Save the
verbatim file and command/result as the RED beforeimage. After production edits,
update this test's setup to the new mandatory shared producer using exactly:

```python
        authority = _ProductionSearchTurnAuthorityProvider(
            sessions=sessions, identity=identity, profiles=profiles,
            uow_factory=database.factory, privacy_authority=f.privacy,
            consent_evidence=f.identity_services.consent_evidence, clock=f.clock,
            status=f.bridge,
        )
        f.bridge._configure_subject_source(authority)
        provider = PersonalizedTurnContextProvider(
            sessions, identity, profiles, SessionLanguageRegistry(),
            ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))), f.clock,
            search_subjects=authority,
        )
```

Register `provider.on_session_ended` with `sessions.register_session_ended_handler`
immediately after the producer constructor, so the same existing `finally` retires
the final preparation. The unchanged behavioral assertions must now pass. This
is a necessary fixture adaptation, not permission to relax the failing assertion.

### Final-interface SQL and lifetime tests

Create `tests/integration/search/test_search_subject_binding.py` with the complete
code below. This reuses accepted actual SQLCipher/profile fixtures but creates an
actual SessionManager admission and source for this new turn. Provider leaves
remain forbidden. The positive workflow test deliberately stops after genuine
start/deciding persistence, before route/policy dispatch: it proves admission
binding, not a completed search or cleanup receipt. The fixture's final body
release makes no durable cleanup claim and closes only its private scratch DB.

```python
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from copy import copy
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider,
    SessionLanguageRegistry,
    TranscribedTurn,
)
from tuntun_core.services.search.workflow import ControlledSearchWorkflow
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_core.workflows.conversation import OfflineOnlyBranch

from tests.fixtures.search_answer_path import answer_fixture
from tests.integration.api.test_guest_bootstrap import _Budget, _Reachy
from tests.integration.search.test_production_search_subject_read import _seed_job
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _NoDispatch:
    def __init__(self, fixture):
        self.fixture = fixture

    def build_for(self, **kwargs):
        raise AssertionError("binding test cannot construct provider execution")


class _Identity:
    def __init__(self, decision):
        self.decision = decision
        self.calls = 0

    async def require_current_for_turn(self, turn_id):
        self.calls += 1
        return self.decision


class _Profiles:
    def __init__(self, inner):
        self.inner = inner
        self.calls = []
        self.after_projection = lambda: None
        self.hold = False
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def get_persona_projection(self, household, subject, now):
        self.calls.append(subject)
        result = await self.inner.get_persona_projection(household, subject, now)
        self.after_projection()
        if self.hold:
            self.entered.set()
            await self.release.wait()
        return result


def _verified(subject, now):
    return IdentityDecision(
        status=IdentityStatus.VERIFIED,
        subject_id=subject,
        reason_code="synthetic-trusted-composition",
        expires_at=now + timedelta(seconds=30),
    )


@asynccontextmanager
async def binding_case(database, route_clock, catalog, budget_evidence):
    async def forbidden(payload):
        raise AssertionError("binding test cannot dispatch a provider request")

    async with answer_fixture(
        database, route_clock, catalog, budget_evidence,
        invoke=forbidden, orchestrators=_NoDispatch,
    ) as f:
        # Retire only the fixture's genuine empty admission before the real
        # manager opens a new turn under the same max_turns=1 tracker.
        assert f.workflow._handoff.current is None and f.bridge._slot is None
        fixture_binding = f.tracker.require_active_turn(
            household_id=f.admission.household_id, turn_id=f.admission.turn_id
        )
        f.tracker.seal_turn(fixture_binding).require_drained()
        f.tracker.retire_turn(fixture_binding)
        sessions = SessionManager(
            TurnCoordinator(
                _Budget(), _Reachy(), f.clock,
                privacy_authority=f.privacy, operations=f.tracker,
            )
        )
        admission = await sessions.open(f.adult.household_id, uuid4(), context_session_id=uuid4())
        identity = _Identity(_verified(f.adult.id, f.clock.now()))
        profiles = _Profiles(f.identity_services.profiles)
        source = _ProductionSearchTurnAuthorityProvider(
            sessions=sessions,
            identity=identity,
            profiles=profiles,
            uow_factory=database.factory,
            privacy_authority=f.privacy,
            consent_evidence=f.identity_services.consent_evidence,
            clock=f.clock,
            status=f.bridge,
        )
        f.bridge._configure_subject_source(source)
        provider = PersonalizedTurnContextProvider(
            sessions, identity, profiles, SessionLanguageRegistry(),
            ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))), f.clock,
            search_subjects=source,
        )
        sessions.register_session_ended_handler(provider.on_session_ended)
        old = f.workflow
        workflow = ControlledSearchWorkflow(
            operations=f.tracker,
            resolve_admission=lambda turn: sessions.active,
            authority_provider=source,
            intent_builder=old._intent_builder,
            mode_policy=old._mode_policy,
            adapter_authorizer=old._adapter_authorizer,
            orchestrator_factory=old._orchestrator_factory,
            citation_registries=old._citation_registries,
            route_lifecycle=old._route_lifecycle,
            first_pass_wire_body_builder=old._first_pass_wire_body_builder,
            commitment_root=old._commitment_root,
            request_commitment_key_id=old._request_commitment_key_id,
            uow_factory=database.factory,
            status=f.bridge,
            status_repository=f.repository,
        )
        f.admission = admission
        f.workflow = workflow
        case = SimpleNamespace(
            f=f, sessions=sessions, identity=identity, profiles=profiles,
            source=source, provider=provider, workflow=workflow, admission=admission,
        )
        try:
            yield case
        finally:
            provider.on_turn_ended(admission.turn_id)
            record = workflow._handoff.current
            if record is not None and record.lease is not None:
                # No positive durable cleanup assertion. This test-owned body
                # performs no provider execution and every original is terminal.
                assert record.status.attempt is None or record.status.attempt.original is None
                record.lease.finish_body()
                record.lease = None
            async with asyncio.timeout(10):
                await sessions.finish(admission.turn_id)


async def _prepare(case):
    return await case.provider.prepare(
        case.admission.turn_id, TranscribedTurn("current synthetic weather", "en")
    )


class _AdmissionObserved(RuntimeError):
    pass


async def test_persona_a_and_actual_start_keep_a_when_identity_changes_to_b(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        context = await _prepare(c)
        captured = c.f.bridge._subject_for_context(c.admission.turn_id, context)
        assert captured.subject_id == c.f.adult.id
        assert c.profiles.calls == [c.f.adult.id]
        c.identity.decision = _verified(uuid4(), c.f.clock.now())
        observed = []

        async def stop_after_start(turn, actual_context, record, authority):
            assert actual_context is context
            assert record.status.cursor.phase == "deciding"
            assert record.status.start._subject is captured
            assert authority.subject_id == captured.subject_id
            assert authority.subject_authority_generation == captured.subject_authority_generation
            observed.append(authority)
            raise _AdmissionObserved("real original start observed")

        monkeypatch.setattr(c.workflow, "_decide", stop_after_start)
        with pytest.raises(_AdmissionObserved):
            await c.workflow.decide(c.admission.turn_id, context)
        assert len(observed) == 1 and c.identity.calls == 1
        assert c.f.bridge._subject_preparation is None


@pytest.mark.parametrize("case", ("copy", "replace", "expired"))
async def test_copied_replaced_or_expired_context_never_creates_status(
    database, route_clock, catalog, budget_evidence, case
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        context = await _prepare(c)
        if case == "copy":
            supplied = copy(context)
        elif case == "replace":
            supplied = replace(context)
        else:
            supplied = context
            c.f.clock.advance(31)
        before = await _snapshot(database)
        assert type(await c.workflow.decide(c.admission.turn_id, supplied)) is OfflineOnlyBranch
        assert c.workflow._handoff.current is None
        assert await _snapshot(database) == before
        assert c.identity.calls == 1


async def test_deliberate_guest_remains_guest_without_second_identity_observation(
    database, route_clock, catalog, budget_evidence
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        c.identity.decision = IdentityDecision(
            status=IdentityStatus.UNKNOWN, subject_id=None,
            reason_code="deliberate-guest", expires_at=c.f.clock.now() + timedelta(seconds=30),
        )
        context = await _prepare(c)
        subject = c.f.bridge._subject_for_context(c.admission.turn_id, context)
        c.identity.decision = _verified(c.f.adult.id, c.f.clock.now())
        assert subject.kind == "guest" and subject.subject_id is None
        assert subject.subject_authority_generation is None and c.profiles.calls == []
        record = c.workflow._handoff.begin(c.admission.turn_id, provider_context=context)
        await c.workflow._start_status(record, ownership=c.workflow._handoff.status_start(record))
        assert record.status.start._subject is subject and c.identity.calls == 1
        with pytest.raises(PermissionError):
            c.workflow._handoff.begin(c.admission.turn_id, provider_context=context)
        assert c.f.bridge._subject_preparation is None


@pytest.mark.parametrize("case", ("generation", "delete", "expiry_after_begin"))
async def test_original_start_writer_denies_stale_capture_without_projection_or_watermark(
    database, route_clock, catalog, budget_evidence, case
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        context = await _prepare(c)
        record = c.workflow._handoff.begin(c.admission.turn_id, provider_context=context)
        permit = c.workflow._handoff.status_start(record)
        if case == "generation":
            async with database.factory() as original:
                await original.run_sync(
                    lambda tx: _advance_subject_generation(tx, c.f.adult.id)
                )
                await original.commit()
            message = "search_subject_binding_stale"
        elif case == "delete":
            await _seed_job(c.f, subject_id=c.f.adult.id, state="open", expired=True)
            message = "search_subject_deletion_pending"
        else:
            c.f.clock.advance(31)
            message = "search_subject_binding_expired_or_mismatched"
        before = await _snapshot(database)
        with pytest.raises(PermissionError, match=f"^{message}$"):
            await c.workflow._start_status(record, ownership=permit)
        assert record.status.acknowledgment == "rolled_back"
        assert record.status.cursor is None
        assert await _snapshot(database) == before
        assert permit._subject.subject_id == c.f.adult.id
        assert permit._subject.subject_authority_generation == 1
        c.provider.on_turn_ended(c.admission.turn_id)
        assert record.status.start is permit and permit._subject is not None


def _advance_subject_generation(tx, subject):
    tx.exec_driver_sql(
        "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
        (str(subject),),
    )


@pytest.mark.parametrize("decision", (None, "malformed"))
async def test_unknown_object_is_not_guest_and_preparation_is_released(
    database, route_clock, catalog, budget_evidence, decision
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        c.identity.decision = decision
        with pytest.raises(PermissionError, match="search_identity_unavailable"):
            await _prepare(c)
        assert c.f.bridge._subject_preparation is None
        assert c.workflow._handoff.current is None


async def test_lease_exit_cancellation_releases_the_exact_bound_preparation(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        original_lease = SessionManager.active_context_lease

        @asynccontextmanager
        async def cancel_at_exit(manager, turn):
            async with original_lease(manager, turn) as session:
                yield session
            # Real lease has exited. Inject cancellation at the surrounding
            # exit boundary without leaking a real manager lease counter.
            raise asyncio.CancelledError()

        with monkeypatch.context() as fault:
            fault.setattr(SessionManager, "active_context_lease", cancel_at_exit)
            with pytest.raises(asyncio.CancelledError):
                await _prepare(c)
        assert c.f.bridge._subject_preparation is None
        assert c.sessions._context_leases == {}


```

Add the complete separate module from
`.superpowers/sdd/search-subject-binding-cleanup-tests.md` at its declared
`tests/integration/search/test_search_subject_preparation_cleanup.py` path.
Its eight new-interface cases cover awaited lease exit, stale builders, both
runners and language/session cleanup. The real-production-source cancellation
case retained above additionally exercises this adapter and genuine SessionManager.

## Actual production composition tests and existing caller corrections

In `tests/integration/search/test_search_status_graph.py`, add these imports:

```python
from pathlib import Path
from tuntun_core.bootstrap import container as container_module
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider, SessionLanguageRegistry,
)
from tuntun_core.workflows.langgraph_adapter import LangGraphConversationEngine
```

Replace `_compose` with this complete helper. The optional values are synthetic
test ports, not an unbound production flag:

```python
def _compose(production, *, identity=None, profiles=None):
    return production.compose_controlled_search(
        identity=_Identity(uuid4()) if identity is None else identity,
        profiles=_Profiles() if profiles is None else profiles,
        citation_head_transport=_HeadTransport(),
        source_resolver=_UnusedResolver(),
        commitment_root=b"s" * 32,
        commitment_key_id="search-graph-v1",
    )
```

Replace the entire existing
`test_install_and_fresh_linear_engine_reuse_actual_composed_workflow` (including
its decorator) with this genuine positive wiring test for both actual runners:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("runner", ("linear", "langgraph"))
async def test_install_and_fresh_engine_reuse_actual_bound_composed_workflow(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch, runner
):
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        production, factory,
    ):
        retained = _graph(production)
        identity, profiles, ports = _Identity(uuid4()), _Profiles(), _Ports()
        egress = _provider_egress()
        context_factory = OfflineTurnRequestContextFactory(
            sessions=production.session_manager, identity=identity, clock=clock,
            consent_challenges=production._default_consent_challenge_source(),
        )
        with _forbid_composition_dispatch(monkeypatch, production):
            runtime = _compose(production, identity=identity, profiles=profiles)
            installed = production.install_simulated_guest_app(
                ports=ports, completed_audio=_CompletedAudio(), household_id=uuid4(),
                device_id=uuid4(), loopback_host="127.0.0.1",
                identity=identity, profiles=profiles, provider_egress=egress,
                turn_context_factory=context_factory, workflow_name=runner,
            )
            engine_type = LinearConversationEngine if runner == "linear" else LangGraphConversationEngine
            first = (installed.composition.linear_engine if runner == "linear"
                     else installed.composition.langgraph_engine)
            assert type(first) is engine_type
            assert first._controlled_search is runtime.workflow
            assert installed.composition.workflow._engine is first
            assert installed.composition.workflow._turn_context_factory is context_factory
            provider = installed.composition.context_provider
            source = runtime.workflow._authority_provider
            assert provider._search_subjects is source
            assert source._context_producer is provider
            assert source._identity is provider._identity is identity
            assert source._profiles is provider._profiles is profiles
            assert source._status is production._search_status_bridge
            assert source._status._subject_source is source
            assert installed.composition.dependencies.citation_inspection is runtime.citation_inspection
            assert installed.route_ids == {
                "health.ready", "session.simulated_end", "session.simulated_turn",
                "citations.inspect_copy_only",
            }
            rebuilt = engine_type(
                ports, context_provider=provider, provider_egress=egress,
                controlled_search=runtime.workflow,
                accepts_results=production.session_manager.accepts_results,
            )
            assert rebuilt is not first and rebuilt._controlled_search is runtime.workflow
        assert ports.events == []
        _assert_composed_graph(production, factory, clock, runtime, retained)


@pytest.mark.asyncio
@pytest.mark.parametrize("mismatch", ("identity", "profiles", "provider"))
async def test_install_rejects_independent_subject_ports_or_prebuilt_context(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch, mismatch
):
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        production, _factory,
    ):
        identity, profiles = _Identity(uuid4()), _Profiles()
        with _forbid_composition_dispatch(monkeypatch, production):
            runtime = _compose(production, identity=identity, profiles=profiles)
            kwargs = dict(identity=identity, profiles=profiles)
            if mismatch == "identity":
                kwargs["identity"] = _Identity(uuid4())
                expected = "production search identity context mismatch"
            elif mismatch == "profiles":
                kwargs["profiles"] = _Profiles()
                expected = "production search profile projection mismatch"
            else:
                kwargs["context_provider"] = PersonalizedTurnContextProvider(
                    production.session_manager, identity, profiles, SessionLanguageRegistry(),
                    ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))), clock,
                )
                expected = "search_context_producer_mismatch"
            before = production.session_manager._session_end_handlers
            with pytest.raises((TypeError, PermissionError), match=f"^{expected}$"):
                production.install_simulated_guest_app(
                    ports=_Ports(), completed_audio=_CompletedAudio(), household_id=uuid4(),
                    device_id=uuid4(), loopback_host="127.0.0.1", provider_egress=_provider_egress(),
                    turn_context_factory=object(), **kwargs,
                )
            assert production.simulated_guest_app is None
            assert production.session_manager._session_end_handlers == before
            assert runtime.workflow._authority_provider._context_producer is None
            assert production._search_status_bridge._subject_preparation is None
            assert production._search_status_bridge._slot is None


@pytest.mark.asyncio
async def test_failed_unstarted_install_releases_only_its_producer_and_retry_succeeds(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch
):
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        production, _factory,
    ):
        identity, profiles = _Identity(uuid4()), _Profiles()
        with _forbid_composition_dispatch(monkeypatch, production):
            runtime = _compose(production, identity=identity, profiles=profiles)
            source = runtime.workflow._authority_provider
            before = production.session_manager._session_end_handlers
            failed_producers = []

            def fail_app(_dependencies):
                failed_producers.append(source._context_producer)
                raise RuntimeError("synthetic installation failure")

            kwargs = dict(
                ports=_Ports(), completed_audio=_CompletedAudio(), household_id=uuid4(),
                device_id=uuid4(), loopback_host="127.0.0.1", provider_egress=_provider_egress(),
                identity=identity, profiles=profiles, turn_context_factory=object(),
            )
            with monkeypatch.context() as fault:
                fault.setattr(container_module, "create_app", fail_app)
                with pytest.raises(RuntimeError, match="^synthetic installation failure$"):
                    production.install_simulated_guest_app(**kwargs)
            assert len(failed_producers) == 1 and failed_producers[0] is not None
            assert source._context_producer is None
            assert production.simulated_guest_app is None
            assert production.session_manager._session_end_handlers == before
            assert source._status._subject_preparation is None and source._status._slot is None
            installed = production.install_simulated_guest_app(**kwargs)
            assert source._context_producer is installed.composition.context_provider
            assert source._context_producer is not failed_producers[0]
            assert len(production.session_manager._session_end_handlers) == len(before) + 1
```

In `tests/integration/api/test_guest_bootstrap.py`, only the test named
`test_production_container_composes_controlled_search_runtime_and_installs_routes`
needs shared local ports. Immediately before its compose call add:

```python
    identity, profiles = _Identity(uuid4()), _Profiles()
```

In both that compose call and its later install call replace the two arguments by:

```python
        identity=identity,
        profiles=profiles,
```

The test named
`test_production_container_installs_owned_controlled_search_and_citation_routes`
previously treated a structurally forged runtime as positive production wiring.
Rename it to `test_production_container_rejects_forged_controlled_search_runtime`.
Preserve its existing parametrization and setup through construction of `container`,
then replace everything after that construction through the test's end with:

```python
    with pytest.raises(TypeError, match="^production search subject binding required$"):
        container.install_simulated_guest_app(
            ports=_Ports(), completed_audio=_CompletedAudio(), household_id=uuid4(),
            device_id=uuid4(), loopback_host="127.0.0.1", identity=_Identity(uuid4()),
            profiles=_Profiles(), provider_egress=_provider_egress(),
            workflow_name=workflow_name,
        )
    assert container.simulated_guest_app is None
    assert citation_inspection.calls == []
```

Do not retain the old ASGI positive claim backed by that forged runtime. Genuine
route inventory and both-engine wiring are asserted above. Existing citation
behavior tests outside this composition test remain unchanged. The other three
compose calls in this API module and the tracker-shared parametrized identity
composition test create no context and need no binding bypass or edits.

## Exact finite verification and handback

All commands below are proposed only; ROOT owns dispatch and must audit test
source, accepted prerequisite evidence and current beforeimages first. The
existing-interface baseline is the primary behavioral RED. Missing new methods,
imports, constructors, real default-persona matrix compatibility or fixture turn
capacity are setup failures, never substitutes for that RED. Preserve raw setup
failures too. After that RED, the constructor/fixture adaptation above is allowed;
do not weaken its assertions. New-interface tests need only run after the complete
production slice is present.

Use this finite wrapper in the required cwd, no dependency sync or downloads:

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' "$@"
}
```

- [ ] **Primary RED, then the same unchanged assertions GREEN after adapted setup:**

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q tests/integration/search/test_search_subject_binding_baseline.py::test_personalization_and_search_do_not_observe_two_identities
```

- [ ] **Actual new capture/current-writer and cleanup supporting gates:**

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q tests/integration/search/test_search_subject_binding.py tests/integration/search/test_search_subject_preparation_cleanup.py
```

- [ ] **Genuine production composition, fail/retry, existing graph compatibility:**

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_graph.py::test_install_and_fresh_engine_reuse_actual_bound_composed_workflow \
  tests/integration/search/test_search_status_graph.py::test_install_rejects_independent_subject_ports_or_prebuilt_context \
  tests/integration/search/test_search_status_graph.py::test_failed_unstarted_install_releases_only_its_producer_and_retry_succeeds \
  tests/integration/search/test_search_status_graph.py::test_failed_real_constructor_unregisters_its_canceller_and_retry_reuses_graph \
  tests/integration/search/test_search_status_graph.py::test_second_successful_composition_rejects_without_replacing_objects \
  tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes \
  tests/integration/api/test_guest_bootstrap.py::test_production_container_rejects_forged_controlled_search_runtime \
  tests/integration/identity/test_production_container_wiring.py::test_production_provider_operation_tracker_is_shared_before_reservation
```

- [ ] **Accepted exact SQL read, ordinary persona/guest and unchanged low-level search gates:**

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_production_search_subject_read.py \
  tests/integration/test_personalized_conversation_workflow.py::test_guest_and_revoked_personalization_use_current_safe_projection \
  tests/integration/test_personalized_conversation_workflow.py::test_unsafe_identity_decisions_use_guest_without_profile_lookup \
  tests/integration/test_personalized_conversation_workflow.py::test_session_end_racing_context_build_clears_after_the_last_lease \
  tests/integration/search/test_controlled_search_workflow_composition.py::test_first_pass_commitment_is_exact_before_web_mode_policy_decides \
  tests/integration/search/test_controlled_search_workflow_composition.py::test_privacy_closed_authority_fails_decision_closed_offline_before_any_egress \
  tests/integration/search/test_search_status_budget_writes.py::test_generic_non_search_reserve_preserves_authentic_finance_without_status_mutation
```

The ordinary guest tests deliberately use the unconfigured ordinary provider;
they do not claim controlled-search None authority. The genuine synthetic SQL
fixtures create private scratch DBs and dispose their real engines/factories;
the graph fixture releases its genuine, never-started process lease. No installed
database, environment, provider, native authentication or listener is allowed.

- [ ] **Exact changed-path static checks.** Set these two shell arrays verbatim:

```sh
subject_prod_paths=(
  apps/core/src/tuntun_core/services/search/subject_binding.py
  apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_authority.py
  apps/core/src/tuntun_core/services/personalized_turn_context.py
  apps/core/src/tuntun_core/services/search/status_writes.py
  apps/core/src/tuntun_core/services/search/operation_handoff.py
  apps/core/src/tuntun_core/services/search/workflow.py
  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
  apps/core/src/tuntun_core/bootstrap/container.py
  apps/core/src/tuntun_core/workflows/conversation.py
  apps/core/src/tuntun_core/workflows/langgraph_adapter.py
)
subject_test_paths=(
  tests/integration/search/test_search_subject_binding_baseline.py
  tests/integration/search/test_search_subject_binding.py
  tests/integration/search/test_search_subject_preparation_cleanup.py
  tests/integration/search/test_search_status_graph.py
  tests/integration/api/test_guest_bootstrap.py
)
bounded .venv/bin/ruff check "${subject_prod_paths[@]}" "${subject_test_paths[@]}"
bounded .venv/bin/ruff format --check "${subject_prod_paths[@]}" "${subject_test_paths[@]}"
bounded .venv/bin/mypy --strict "${subject_prod_paths[@]}"
```

Format only newly owned files/delta. Do not bulk format the huge dirty container
or unrelated existing test/source regions. New-test import wrapping is mechanical;
material test-source/behavior changes require ROOT checkpoint before execution.

- [ ] **Self-review and handback.** Retain exact beforeimages, task-only review diff,
final hashes and verbatim raw command/result objects, including every setup/RED
failure. Re-read capture→exact context→actual begin→claimed same-writer path and
prove all runtime terminal before returning ownership. No Git commit/cleanup.

Coverage: verified A cannot become B or guest after persona; copied/replaced/
expired contexts cannot start; intentional guest cannot become verified; foreign
production ports/provider/runtime fail; authentic one-shot start retains snapshot;
current generation/deletion/expiry deny before durable sequence/projection writes;
failed install can retry without keeping an unstarted producer/handler; source,
lease exit, both runners and session end retire preparation without clearing
originals. Ordinary guest/non-search behavior remains separate and compatible.

Limits: proposed tests have not been executed by this source-only author. A
positive current-process binding run is not a completed provider search, cleanup
receipt, target quiescence, persisted identity linkage, restart proof or deletion
completion. Those follow-on tasks remain mandatory for the broader approved goal.
