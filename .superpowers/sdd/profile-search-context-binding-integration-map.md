# Shared context binding: next implementation source map

2026-09-24. ROOT source only while strict-read worker owns runtime. This is not
an executable plan and creates no new interfaces, runtime or acceptance claim.

## Actual composition boundary

`ProductionContainer.compose_controlled_search` accepts identity/profiles, then
constructs its private authority provider at container.py3245. Separately,
`install_simulated_guest_app` constructs or accepts PersonalizedTurnContextProvider
at3701 and chooses the controlled runtime afterward at3715. A shared capture
must bridge these real composition points; moving only identity into an earlier
search method still permits distinct producer objects. Injected prebuilt context
providers also need exact shared-issuer validation. Do not silently accept one
with independent identity/profile ports.

Refined repository-wide source searchf998cd found the compose method and six test
calls across api/test_guest_bootstrap.py, search/test_search_status_graph.py and
identity/test_production_container_wiring.py, not a call in
installed_live_cloud_production.py. The earlier two-caller inventory was incomplete.
That installed module's concrete
_GuestOnlyIdentity constructs a separate PersonalizedTurnContextProvider for
OpenAILiveVoiceTurnFactory at874. Preserve this ordinary guest-only live-voice
path; do not claim it is already a composed controlled-search identity source or
activate controlled search there as an incidental repair. Generic injected
identity ports remain a trusted composition dependency, not installed recognition.

## Both execution paths and cleanup

LinearConversationEngine calls context_provider.prepare then search.decide at
conversation.py441. The LangGraph resolve_identity node does the same earlier
than decide_web_mode at nodes.py145/186. New exact-context evidence must cross
both paths, never GraphState/checkpointer/prompt/provider bodies. Existing
ephemeral context is the right content lifetime, but is not itself an issuer.

Both paths may cancel or reject results after context preparation but BEFORE
`search_decision_started` becomes true. Current search-close cleanup therefore
does not cover a newly registered preparation capture. The integration task must
explicitly retire preparation-only ownership on context-build failure, cancelled
results, normal non-search completion, and session cleanup, without fabricating
search terminal status. A single bounded registration can use the actual bridge
owner; an unbounded context/capture dictionary is not required or acceptable.

After a baseline/no-web decision the normal egress authorizer may return another
ProviderTurnContext. Do not mistake that later ordinary-provider transformation
for the exact pre-search context. Bind the producer's original context object;
retire search preparation ownership on the no-web edge, before ordinary egress.

`ControlledSearchWorkflow.decide` currently validates exact ProviderTurnContext,
calls handoff.begin, then start/deciding persistence, then `_decide` prepares
authority. The shared-capture integration must authenticate/prepare before begin
and pass the frozen result into `_decide`; otherwise pre-route state remains
unattributed even though the later reader is strict.

`_OperationHandoff.begin` already rejects reuse of the same actual privacy
TurnBinding and owns one slot/lease. Reuse that original ownership and its
one-shot behavior. Do not invent a second status bridge or substitute a new
operation after an unresolved original.

## Next finite deliverable requirements

The strict-read patch being tested supplies only stored-row parsing and a
read-time deletion deny check. Next complete-code plan must implement shared
capture, exact emitted context verification, both real composition/runner paths,
pre-start ordering, original start-permit binding and serialized-writer checks.
Its tests must reproduce persona(A)/search(B), context copy/replacement, decision
expiry without guest downgrade, caller/issuer mismatch, and cleanup before the
decision-start flag. Existing guest/non-search behavior is a compatibility gate.

No migration or restart/deletion completion is supplied by this map. Their
separate follow-on remains required for full approved profile-search cleanup.

## Preparation lifetime preflight

ROOT read the first nine concrete draft steps in490f69/043e72/d2b093 and the
actual session lease/runner cleanup ine4c41f. The provider's failure handler must
surround the whole async context-manager, including its awaited exit, not only
the body: context can be bound before lease-exit cancellation. Construction
failure must release the exact capture token, not erase any preparation sharing
its turn ID. Turn/session matching remains intentional only for terminal cleanup.
The planner acknowledged both corrections and is adding regression coverage.
The first Linear cleanup error must survive a subsequent search-close failure.
These are draft corrections, not implemented or executed behavior.

The existing native-privacy tracker composition case at
identity/test_production_container_wiring.py509 only composes the runtime; it
does not prepare a context. Preserve both native_privacy variants as a finite
compatibility gate. The production bootstrap tests live under integration/api,
not directly under integration. Exact fake-runtime rejection must retain a
separate genuine production graph positive test for both runner selections.

ROOT new source-only cleanup appendix supplies eight complete supporting test
cases in search-subject-binding-cleanup-tests.md. Actual provider/bridge/runners,
synthetic neutral source only; no production issuance or SQL/identity proof.
New-interface setup failures cannot count as the required behavioral RED. Planner
confirmed it will separately reproduce the existing constructor path's second
identity read before changing final binding setup. _StatusSlot.acknowledgment is
an actual field (status_writes.py139), not a guessed test interface.

ROOT actual installer audit7979d8 found a new draft retry hazard: provider
construction binds the source before several fallible install steps, retaining
that producer even when simulated_guest_app stays None. Session-end registration
also occurs before those failures in current source. Planner is adding exact
unstarted provisional rollback/deferred registration and a failure-then-retry
regression. No release may clear a live preparation, status slot or original.
No public unbound/source-reset mode is authorized.
