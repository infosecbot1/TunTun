# Root disposition of next search handoff input

2026-09-21. Main fully read search-operation-handoff-contract-input.md and current
workflow, active-task adapter, mode policy/reservation, actual container injection,
linear engine, LangGraph entry/cleanup and registry lease APIs. This is preparation
only: no next source/spec/plan/baseline or completed search qualification.

Confirmed: no tracker reaches ControlledSearchWorkflow's pre-prepare/pre-reserve
path; active first-pass registration begins later. Actual production reasoning
runner already has the shared tracker but does not cover its earlier first pass.
ProviderTurnContext lacks household; reuse synchronous admitted session state,
not a new public UUID-only admission or refreshed native permit.

## Direction for the eventual specification

Prefer input approach A: workflow-private bounded record with exact plan identity
and existing lease suspend/resume. B widens both engines/ephemeral plumbing and C
invents a synthetic bridge Future where the open lease already models the gap.
Do not publish the lease in a plan or checkpoint. Preserve successful citations;
success must end its provider-producing body before the caller's session finish.

Explicit state transitions and terminal method handoff must be designed before
implementation. A close joins actual method completion, never the enclosing
engine/caller Task, and may resume only a suspended lease for cleanup after seal.
Method failure must not wait for a closer that is itself waiting for that method.
Close must fence later answer admission synchronously; final route/citation scan
must follow possible late persistence/publication. An early scan alone is not a
terminal proof. Reuse current route revocation and actual cancellation owners;
do not add a second canceller to make a test complete.

The input correctly flags duplicate decision after no-web/completion separately
from plan replay. Resolve this with bounded current-binding lifecycle state, not
an unbounded historical UUID set or silent new decision admission. Exact choice
must be checked against both real engine call patterns before spec approval.

LangGraph's in-progress decision cleanup predicate needs its actual node state,
not only an already-published plan. Read nodes/build_graph fully and prove genuine
Task identities in integration before committing to a handoff implementation.
Current fake close-unblocks-answer tests do not prove a real close/drain cycle.

Required decisive tests remain actual SQLCipher reservation commit during cancel,
real SessionManager/TurnCoordinator budget ordering, and both real conversation
engines with the actual façade. Public privacy/global scope, verified reopening,
consent/enrollment authority and first-home readiness remain separate uncompleted
requirements. Small internal ownership design is preapproved; major authority or
product policy change is not inferred.

## Actual-engine follow-up now verified

Main read appended diagnostic output in contract-input report and actual
contract_workflow.py:87-168 plus container.py:3430-3475. The actual composed owner
is ContractConversationWorkflow: it tracks an execute Task containing the engine,
then its outer finalizer performs session/coordinator finish/cancel. Do NOT make
engine ports.finish perform that barrier in a purported production-connected
fixture; that earlier input suggestion is superseded. Use the real wrapper.

Observed Task identities confirm linear decide/answer share the engine Task and
LangGraph uses distinct node Tasks. Actual linear cancellation runs close in a
separate cleanup Task while its outer engine Task still awaits close, so joining
that whole caller is a real deadlock. A method completion signal is required.
Explicit LangGraph cancel during prepare/decision currently returns before any
search close and does not cancel the node; after decision exits, engine finally
closes the unpresented plan. During answer, explicit close can run before answer
exits. New ownership must not mistake either acknowledgement for quiescence.

Neither engine retries decide within one invocation. Bare fixture engines allow
repeated UUID runs, but production's consumed completed-audio/admission boundary
does not establish that as legitimate same-admission retry. Bounded rejection
of a duplicate decide for the current exact admitted binding is therefore a
supported internal choice, not authorization for permanent UUID tombstones or
new native reuse/reopen policy. Final close ordering still needs a full spec.

## Full node and production builder inspection completed

Main now read all nodes.py, complete LangGraph engine/build_graph, actual contract
wrapper, current ControlledSearchWorkflow methods and container search builder.
Confirmed narrow explicit-cancel predicate candidate: a published controlled plan,
OR decision-started True with branch still None. Do not use started True alone:
that remains set after a completed baseline/offline decision and would change its
close behavior. No graph checkpoint should carry a private lease/owner record.

Factory can inject the existing shared tracker and a synchronous SessionManager
active-binding resolver at the one actual ControlledSearchWorkflow constructor.
No extra native authority/admission is needed; current first-pass adapter task
registration still starts too late to cover the actual pre-reservation window.

Next design must distinguish producer-body handoff from whole method/caller exit:
a failing method can suspend its lease and publish a no-more-provider-work signal,
then await shared cleanup in its own finally. Calling that signal whole-method
completion would be false, but joining the outer caller would deadlock linear.
Answer/decide must be fenced synchronously before an external closer awaits that
handoff. Final route scan follows possible late reserve/persist; early scan cannot
be completion proof. A successful answer ends its operation before return without
closing citations. Explicit cleanup after already successful completion needs its
own precise metadata-only contract, not an attempted revival of the finished lease.

These are verified design inputs, not source implementation or accepted search
coverage. Current bridge/connected PTT acceptance still takes precedence.

## State-contract input and terminal cleanup ownership resolved

Main fully read state-contract-input.md and its complete caller-tracing addendum.
Revalidated current ControlledSearchWorkflow decide/answer/close, production
constructor, actual ContractConversationWorkflow, SessionAdmission and lease APIs.
The current façade has exactly one production constructor and two direct test
constructors. No optional untracked production mode is justified by these callers.

Selected bounded choice: one private current exact-binding record and an open
lease covering DECIDING, the suspended pending-plan gap, ANSWERING and required
failure cleanup. A separate producer-quiescent signal permits suspended lease
handoff without waiting for the whole caller Task or method return. Private
shared cleanup belongs only to an unfinished lease. Its final route scan and
citation dismissal follow actual producer/UoW termination; early scan alone is
not proof. Keep existing cancellation owners; outbox completion is not inferred.

After successful provider completion, explicit terminal/retired close remains
the existing directly awaited route/citation lifecycle sequence. Existing linear
and LangGraph helpers already shield/join their cleanup owners, and actual outer
wrapper/coordinator owns engine execution. Do not add terminal metadata Tasks,
coalescing history, exactly-once scan claims, or block replacement admission on
such a call. An old direct close must not mutate a newly replaced record after
awaiting its own local lifecycle operation. Keep one terminal duplicate latch
until a different exact admitted binding replaces it; never evict unfinished work.

This supersedes the initial report's terminal metadata coalescing and unresolved
overlap proposal. The remaining proof is behavioral: hold old terminal direct
close while a genuinely newly admitted binding starts, verify no new rejection,
record mutation or unbounded bookkeeping. The overall required real SQL commit
and both-engine/actual-wrapper witnesses remain unchanged. Formal next spec/plan
and new immutable baseline follow current PTT acceptance; no search source edits
have started. Full Phase1, global worker/transport privacy and home remain open.
