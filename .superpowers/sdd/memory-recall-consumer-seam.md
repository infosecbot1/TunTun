# Memory recall consumer seam

**Scope:** Read-only trace of the current conversation-to-provider path. This note does not redesign child approval or the query/export implementation.

## Verdict

Conversation recall is absent.

- The canonical public port already exists as `MemoryQueryServicePort.query(query: MemoryQuery, context: MemoryReadContext) -> tuple[MemoryRecord, ...]` in `packages/contracts/src/tuntun_contracts/ports.py:196-201`, and `LocalMemoryQueryService` implements it in `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:334-426`.
- `build_action_memory_runtime` constructs that service and exposes it as `ActionMemoryRuntime.memory_queries` in `apps/core/src/tuntun_core/bootstrap/action_memory.py:673-707`.
- Production references to that runtime field only pass it into the lifecycle/export provider (`apps/core/src/tuntun_core/bootstrap/container.py:2368-2374`, plus export code in `adapters/sqlcipher/data_lifecycle.py`). There is no production call to `memory_queries.query(...)` and no production construction of `MemoryQuery` outside its contract definition.
- There is no alternate conversation reader. `SqlMemoryRepository` is composed for proposal mutation/single-record lifecycle work, not injected into either conversation engine or a provider adapter.
- LangGraph names `authorize_recall` and `retrieve_context`, but both are inert `phase_only(...)` nodes (`apps/core/src/tuntun_core/workflows/nodes.py:259-277`). Their presence in `NODE_ORDER` (`workflows/langgraph_adapter.py:41-55`) is topology only, not retrieval.

Thus Task 2 can safely improve the canonical query boundary without discovering a hidden provider consumer, but doing so alone will not make memory enter a conversation.

## Exact current call paths

### Generic linear and LangGraph workflows

The common context is exactly two messages:

1. `PersonalizedTurnContextProvider.prepare` obtains the active session, calls `identity.require_current_for_turn`, projects a persona, and calls `ContextBuilder.messages` (`services/personalized_turn_context.py:147-190`).
2. `ContextBuilder.messages` returns only `system` and `user` (`services/context_builder.py:23-44`).
3. `ProviderTurnContext` enforces the exact role sequence `("system", "user")` and hashes that exact pair (`services/personalized_turn_context.py:29,55-75,216-218`).
4. `LinearConversationEngine.run` authorizes that context for egress and calls the injected `WorkflowPorts.generate(context)` (`workflows/conversation.py:401-468`).
5. LangGraph stores the same context, runs the two no-op recall phases, authorizes egress, and calls `ports.generate(...)` (`workflows/nodes.py:145-179,210-228,259-277`).

`WorkflowPorts.generate` is only a protocol in source (`workflows/conversation.py:84-95`). Repository production composition accepts the implementation from its caller; the in-repository concrete implementations found by search are test/scenario fakes. Therefore there is no generic in-repository context-to-provider serializer at which another memory reader could be hiding.

### Installed live-cloud OpenAI path

This path does have a concrete serializer:

`_InstalledLiveCloudAssembly._build_live_factory`
→ `OpenAILiveVoiceTurnFactory.open`
→ `ProductionLiveVoiceAttemptFactory.reasoning`
→ `PersonalizedTurnContextProvider.prepare`
→ `_system_and_user`
→ `Redactor.sanitize`
→ `build_openai_reasoning_wire_request`
→ `ReasoningRequestDraft`
→ provider request.

Relevant evidence:

- `ProductionLiveVoiceAttemptFactory.reasoning` passes `memory_texts=()` unconditionally (`services/poc/production_live_attempts.py:254-325`).
- Its privacy receipt metadata hard-codes `memory_item_count=0` and `memory_item_types=()` (`production_live_attempts.py:392-412`).
- The installed assembly does not pass `action_memory.memory_queries` into the live factory (`bootstrap/installed_live_cloud_production.py:829-935`).
- The currently installed route is deliberately guest-only: `_GuestOnlyIdentity()`, `OpenAILiveVoiceTurnFactory(subject_id=None)`, `identity_mode="guest"`, and `maximum_sensitivity=PUBLIC` (`installed_live_cloud_production.py:850-925`). A guest query cannot form `MemoryReadContext.actor_subject_id`; zero recall is the correct current behavior.

## Dormant serialization support and one blocking contradiction

The intended provider boundary is already visible:

- `Redactor.sanitize(..., memory_texts: tuple[str, ...])` converts each memory string into a separately labelled `SanitizedProviderMessage(role="memory_data", ...)` before the user message (`services/providers/redactor.py:72-161`).
- `SanitizedProviderMessage` permits `memory_data` (`packages/contracts/src/tuntun_contracts/provider.py:154-157`).
- OpenAI wire serialization maps the internal role to provider role `developer` (`services/providers/reasoning_wire.py:18-25`).
- Qwen explicitly rejects any `memory_data` message (`reasoning_wire.py:133-150`); an implementation must fail closed on fallback, not silently relabel or drop memory.

However, the live attempt cannot currently carry a non-empty memory tuple through its own draft:

- `_reasoning_messages` accepts only `system | user | assistant` (`production_live_attempts.py:454-464`).
- `ReasoningRequestDraft.messages` and its validation use the same narrower role set (`services/providers/fallback.py:130-175`).

So replacing `memory_texts=()` today would build the OpenAI wire body and then fail at `_reasoning_messages`. This must be repaired in the same change that activates recall, or no-memory behavior must remain.

## Smallest ordinary integration

The smallest concrete integration is the installed OpenAI reasoning path, immediately before `Redactor.sanitize`; do not insert recalled bodies into `ContextBuilder` or `ProviderTurnContext`. That would erase the existing `memory_data` boundary and break the exact two-message/hash invariant.

Thread the already-created `ActionMemoryRuntime.memory_queries` through:

1. `bootstrap/installed_live_cloud_production.py::_InstalledLiveCloudAssembly._build_live_factory`
2. `adapters/openai/poc_voice.py::OpenAILiveVoiceTurnFactory`
3. `services/poc/production_live_attempts.py::ProductionLiveVoiceAttemptFactory`

Use the existing interface directly:

```python
await memory_queries.query(
    MemoryQuery(
        household_id=context.household_id,
        subject_id=context.subject_id,
        kinds=policy.recall_kinds,
        maximum_sensitivity=policy.maximum_sensitivity,
        limit=6,
    ),
    MemoryReadContext(
        household_id=context.household_id,
        actor_subject_id=context.subject_id,
    ),
)
```

The call is valid only for a current verified non-guest subject. For the current installed guest route, do not call the service and keep `memory_texts=()`. Before enabling a future identified installed route, the subject bound in `OutputContext` must be proven identical to the identity resolved by `PersonalizedTurnContextProvider`; the latter currently discards the resolved subject from `ProviderTurnContext`, so that cross-check is not expressible today.

In the same cohesive change:

- Widen `_reasoning_messages` and `ReasoningRequestDraft.messages` to the existing contract role union including `memory_data`.
- Serialize records through one deterministic, bounded memory-content projector, then pass only those strings to `Redactor.sanitize(memory_texts=...)`.
- Populate privacy metadata from the exact emitted records (`memory_item_count` and stable unique memory kinds), not from query candidates.
- Preserve the existing OpenAI body/redaction/template commitments so the exact memory-bearing body remains bound.
- Keep Qwen fallback denied when any memory is present until a separately approved Qwen representation exists.

The generic `LinearConversationEngine` and LangGraph paths are a separate integration surface. If they are to become product paths, both need the same retrieval/projection dependency; the LangGraph `authorize_recall`/`retrieve_context` placeholders must become real nodes and linear must gain an equivalent pre-egress step. Wiring only the node names would leave linear behavior divergent.

## Policy that is missing and must not be guessed

No production source defines:

- the allowed `MemoryKind` tuple for ordinary recall (especially whether `policy` or `working` participates);
- the deterministic `MemoryContent`-to-text format and delimiter/escaping rules;
- a memory-specific byte/token allocation inside the 8,000-unit reasoning bound;
- identified-route subject binding for the installed live assembly;
- whether a query denial aborts the turn or deliberately degrades to no-memory;
- fallback behavior beyond the current explicit Qwen denial.

`MemoryQuery` requires a non-empty exact `kinds` tuple, so a caller cannot be added honestly until that selection is approved. These decisions belong in a policy snapshot/projector, not as literals hidden in provider orchestration.

## Focused implementation/test inventory

Minimum source files for the live OpenAI slice:

- `apps/core/src/tuntun_core/services/poc/production_live_attempts.py` — query before redaction; emitted-item receipt metadata; allow `memory_data` in `_reasoning_messages`.
- `apps/core/src/tuntun_core/services/providers/fallback.py` — allow the existing internal `memory_data` role in `ReasoningRequestDraft` and retain it in `to_provider_request`.
- `apps/core/src/tuntun_core/adapters/openai/poc_voice.py` — carry the canonical query service into the per-turn attempt factory.
- `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py` — supply `action_memory.memory_queries`; current guest route still emits zero memories.
- One explicitly approved policy/projector location — owns `recall_kinds` and deterministic bounded serialization; no such production symbol exists now.

Focused tests to add when implementing:

- `tests/unit/poc/test_production_live_attempts.py`: verified subject queries exact household/subject/sensitivity/kinds/limit; guest makes zero query calls; returned records appear as `memory_data`; count/types describe only emitted items; query denial is fail-closed per the approved policy.
- `tests/unit/providers/test_reasoning_wire.py` and provider draft tests: `memory_data` survives draft/commitment construction and becomes OpenAI `developer`; Qwen remains denied.
- `tests/integration/providers/`: exact memory-bearing sanitized body, redaction receipt, route request commitment, privacy receipt, and provider request agree.
- Installed composition test: `ActionMemoryRuntime.memory_queries` is the exact injected instance and guest composition never invokes it.
- Workflow tests only if generic engines are activated: replace the two LangGraph phase-only assertions with behavioral retrieval checks and prove linear/LangGraph parity.

No source, test, dependency, runtime, or Git changes were made by this investigation.
