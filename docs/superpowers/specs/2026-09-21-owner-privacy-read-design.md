# Current-process Owner Privacy GET design

2026-09-21. Selected small internal design under the user's delegated authority.
The producer is accepted; reader implementation and verification are next. This direction
uses the existing PrivacyView and existing GET /api/v1/privacy. Installed
create_owner_app assembly remains separate unfinished project work.

## Contract and scope

Project only healthy retained observations of the exact currently installed native
authority. This describes current process-wide service state made visible to its
sole current owner; it does not establish household lineage for historical jobs.
Do not query retained jobs, decrypt profiles, capture media, run reconciliation,
register observations, quarantine records, or write durable data during the read.
Do not add routes, DTO fields, dependencies, schema, capabilities or authentication
authorities. Existing public generation bounds remain 0..9_007_199_254_740_991;
native/request invariants do not justify tightening the public DTO/client schema.

Unknown source, missing authority time, unhealthy clock, malformed observation,
native/source drift, disabled runtime and binding/auth cleanup faults return the
existing owner_read_unavailable outcome. They never manufacture inactive or
failed_local_authority. GET never synthesizes an updated_at timestamp.

## Exact source and production binding

Create bootstrap/owner_privacy_sources.py with opaque internal
OwnerPrivacyReadSources, issued through
ProductionContainer.owner_privacy_read_sources(boundary). Its factory is
OwnerPrivacyReadSources.from_production(production, boundary), with exact
ProductionContainer/CoreContainer/OwnerApiBoundaryConfig checks, a private issuer
sentinel, retained self identity and references. This is an internal composition
seal, not a security credential or a new public authority.

Retain the exact production object, production.core, core.clock,
core.sqlcipher_uow_factory, loopback boundary, production.privacy_post_response,
runtime.authority, authority._word and authority.observations. When present,
retain the runtime worker, supervisor and component reconciler, and the worker's
_reconciliation_boundary. Revalidate identity of the entire retained graph:
runtime.authority is core.operations.authority; route_authorizer's authority
matches; reconciliation boundary belongs to the same Core and passes its existing
_require_graph(); worker/supervisor authority and observation-store references and
component_reconciler._observations match. Centralize these private graph accesses
in the source module, not routes. Keep imports local/TYPE_CHECKING where needed
to avoid the existing bootstrap/service cycles.

Expose read-only boundary: OwnerApiBoundaryConfig and privacy_authority:
PrivacyAuthorityStore | None properties for consumer composition. They return the
retained exact references after the internal seal check; require_binding performs
full graph validation. Expose require_binding(*, factory, clock, boundary) -> None, snapshot() ->
PrivacyRuntimeObservation and revalidate(snapshot) -> None. require_binding checks
sealed graph and exact identities. snapshot requires an enabled observed runtime;
revalidate also calls store.revalidate and compares native process_epoch,
raw_word, generation and closed flag. Native word identity matters in addition to
equal values. No replacement object with equal UUIDs or the same SQL engine passes.
Disabled production may issue an explicitly Core-bound source with absent runtime;
its snapshot fails unavailable. Binding mismatches fail composition or read.
An enabled runtime whose optional observation construction failed may likewise
retain observations=None across authority/worker/supervisor/reconciler. Bind that
exact graph successfully and fail only its Privacy snapshot as unavailable;
do not break unrelated owner reads or construct an observer later. Inconsistent
partial None/source references are binding failures.

Make privacy_read_sources a mandatory keyword in build_owner_read_ports and
build_owner_profile_mutation_runtime. Cross-check boundary and privacy authority
against both existing offline and Reachy source bundles, including the legitimate
disabled None case. Factory and clock must be the exact Core's. Add a narrow
ProductionOwnerPasskeyAuthService.require_uow_factory(factory) -> None method that
checks identity; reader composition and every read binding check call it. Do not
weaken these guards to preserve object.__new__ test spies: repair fixture graphs.

## Pure projection

Create api/owner_privacy_projection.py:
project_owner_privacy(snapshot: PrivacyRuntimeObservation) -> PrivacyView.
It does no I/O or clock reads. Validate exact snapshot/native/component/request
types and all fields before projection, decode raw_word, require UTC ordered
retained times, healthy clock, positive revision, exactly nine canonical slots,
origin/closed agreement and the unchanged public generation range. Present request
records revalidate their own request invariants and canonical slot/generation;
present receipt IDs are exact UUIDs. Request/ACK chronology must satisfy
A <= request <= ACK <= observed_at when present. A missing optional stamp/receipt
is incomplete observation; a contradictory present stamp/token is unavailable.
Use winning per-component records from this one immutable snapshot; different
recovery/activation jobs may contribute within its same current native token.
Do not impose a new same-job requirement.

For healthy verified_owner_reopen/OPEN: inactive, local_authority_closed=False,
edge_acknowledged=False, missing_acknowledgements=(), privacy_effects=(). For CLOSED:
local_authority_closed=True; missing ACKs follow ACK_NAMES exactly (reachy, stt,
llm, tts, outputs, graph, ephemeral, identity_buffers, admin_cache). A valid ACK
requires a canonical current-generation request with known ordered request and ACK
times and receipt ID. edge_acknowledged is precisely validity of Reachy's ACK.
State is active iff all nine are valid, else degraded_local_blocked. Six absent
later capabilities do not change this existing top-level definition of active.

All CLOSED responses contain the seven PRIVACY_EFFECT_IDS in existing order.
Every row has controller='core', privacy_generation=current generation and
authority_revoked_at=A=the real snapshot.authority_observed_at. This common A is
the global local-denial event, not a downstream stop event or proof an absent
controller ran. updated_at is exactly snapshot.observed_at. Physical/deadline
times are always None.

P1 state is acknowledged only with all nine valid ACKs. S=max(all nine winning
requested_at), K=max(all nine winning acknowledged_at). These mean complete batch
request issuance and complete accepted acknowledgement observation; never physical
completion or a response deadline. Missing any ACK makes P1 unverified, not
authority_revoked or stop_requested: the normative missing-observation outcome.
Retain S only if all nine requests/times are known; K is absent whenever any ACK
is missing. Origin remains initial_closed after later recovery ACKs; only a new
authority event changes origin. Initial closure is not an owner activation.

The six remaining rows are always unverified with no S/K/physical/deadline.
They explicitly disclose absent capability and independent continuation.

## Finite server codes and localized copy

Codes below are the complete producer projection registry. Existing public string
fields remain strings, so this is not schema narrowing. safe_message_id equals
reason_code in these ten cases; controller is always core. Client lookup requires
the expected effect_id, reason_code and safe_message_id triple, preventing a P2
code from being displayed as a successful P1 message. No raw backend string is
passed to the translation function or presented as localized explanatory copy.

| Effect/condition | reason_code = safe_message_id | English | Hindi |
| --- | --- | --- | --- |
| P1 initial_closed, all ACK | privacy_initial_closed_acknowledged | Core started with local privacy authority closed. All nine component acknowledgements were observed; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified. | Core बंद स्थानीय गोपनीयता अधिकार के साथ शुरू हुआ। सभी नौ घटकों की स्वीकृति देखी गई; भौतिक रोक सत्यापित नहीं है। प्रदाता को भेजे गए अनुरोध वापस नहीं लिए जा सकते; कनेक्शन टूटने पर आदेश पहुंचने की पुष्टि नहीं हो सकती। |
| P1 initial_closed, missing ACK | privacy_initial_closed_ack_incomplete | Core started with local privacy authority closed. Component acknowledgement observations are incomplete; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified. | Core बंद स्थानीय गोपनीयता अधिकार के साथ शुरू हुआ। घटकों की स्वीकृति के अवलोकन अधूरे हैं; भौतिक रोक सत्यापित नहीं है। प्रदाता को भेजे गए अनुरोध वापस नहीं लिए जा सकते; कनेक्शन टूटने पर आदेश पहुंचने की पुष्टि नहीं हो सकती। |
| P1 activation_close, all ACK | privacy_activation_close_acknowledged | Privacy activation closed local privacy authority. All nine component acknowledgements were observed; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified. | गोपनीयता सक्रियण ने स्थानीय गोपनीयता अधिकार बंद किया। सभी नौ घटकों की स्वीकृति देखी गई; भौतिक रोक सत्यापित नहीं है। प्रदाता को भेजे गए अनुरोध वापस नहीं लिए जा सकते; कनेक्शन टूटने पर आदेश पहुंचने की पुष्टि नहीं हो सकती। |
| P1 activation_close, missing ACK | privacy_activation_close_ack_incomplete | Privacy activation closed local privacy authority. Component acknowledgement observations are incomplete; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified. | गोपनीयता सक्रियण ने स्थानीय गोपनीयता अधिकार बंद किया। घटकों की स्वीकृति के अवलोकन अधूरे हैं; भौतिक रोक सत्यापित नहीं है। प्रदाता को भेजे गए अनुरोध वापस नहीं लिए जा सकते; कनेक्शन टूटने पर आदेश पहुंचने की पुष्टि नहीं हो सकती। |
| P2 | privacy_home_dispatch_not_installed | Tuntun Home dispatch control is not installed. Physical switches, vendor controls and independent home automations continue; already-dispatched effects are not undone. | Tuntun Home प्रेषण नियंत्रण स्थापित नहीं है। भौतिक स्विच, विक्रेता नियंत्रण और स्वतंत्र घरेलू स्वचालन जारी रहते हैं; पहले भेजी गई कार्रवाइयों के प्रभाव पलटे नहीं जाते। |
| P3 | privacy_camera_outcomes_not_installed | Camera-outcome control is not installed. Independent recorders, camera storage and existing exports remain under their separate controls. | कैमरा परिणाम नियंत्रण स्थापित नहीं है। स्वतंत्र रिकॉर्डर, कैमरा संग्रहण और मौजूदा निर्यात अपने अलग नियंत्रणों के अधीन रहते हैं। |
| P4 | privacy_room_media_not_installed | Room-media display control is not installed. Independently controlled or already-playing music may continue. | कमरे के मीडिया प्रदर्शन का नियंत्रण स्थापित नहीं है। स्वतंत्र रूप से नियंत्रित या पहले से चल रहा संगीत जारी रह सकता है। |
| P5 | privacy_private_ai_desktop_robot_not_installed | Later-phase private AI, desktop and advanced robot control is not installed. Prior data transfers and writes are not undone; software acknowledgement does not replace a robot's local watchdog or physical emergency stop. Phase 1 Reachy observations are in conversation capture. | बाद के चरण का निजी एआई, डेस्कटॉप और उन्नत रोबोट नियंत्रण स्थापित नहीं है। पहले भेजा या लिखा गया डेटा वापस नहीं होता; सॉफ्टवेयर स्वीकृति रोबोट के स्थानीय वॉचडॉग या भौतिक आपात रोक का विकल्प नहीं है। चरण 1 के Reachy अवलोकन बातचीत ग्रहण में हैं। |
| P6 | privacy_remote_plugin_not_installed | Remote-plugin control is not installed. Recorded VPN-provider metadata and already-rendered plugin results cannot be recalled; independent remote sessions may continue. | दूरस्थ प्लगइन नियंत्रण स्थापित नहीं है। दर्ज VPN प्रदाता मेटाडेटा और पहले दिखाए गए प्लगइन परिणाम वापस नहीं लिए जा सकते; स्वतंत्र दूरस्थ सत्र जारी रह सकते हैं। |
| Shared display | privacy_shared_display_not_installed | Shared-display projection control is not installed. A disconnected screen may retain pixels until local expiry or reboot; the owner may need to act at the screen. | साझा स्क्रीन प्रक्षेपण नियंत्रण स्थापित नहीं है। कनेक्शन टूटी स्क्रीन पर स्थानीय समय-सीमा या रीबूट तक चित्र रह सकता है; स्वामी को स्क्रीन पर जाकर कार्रवाई करनी पड़ सकती है। |

Unknown/mismatched code fallback: 'Privacy details are unavailable; no additional
effect is verified.' / 'गोपनीयता विवरण अनुपलब्ध हैं; कोई अतिरिक्त प्रभाव सत्यापित नहीं है।'
All rows are contextualized by 'Core reports current process-wide observations.
The authority time records local denial, not a downstream stop.' / 'Core वर्तमान
प्रक्रिया के अवलोकन दिखाता है। अधिकार समय स्थानीय रोक दर्ज करता है, किसी अगले
घटक की रोक नहीं।' Unknown codes never turn unverified into success.
activation_close proves an actual close, not the actor: the production supervisor
also accepts edge_keyword activation. Actor-neutral copy is mandatory in both
locales and tests; never infer that the current authenticated viewer initiated it.

## Owner authorization and terminal publication

Implement the full sequence in owner-privacy-final-auth-design.md without changing
generic route authentication. Add the production service method
require_sole_current_owner_in_uow(uow, context, now) -> OwnerRequestContext: call
require_current_in_uow, require exact returned context, invoke existing private
_single_current_owner with uow.run_sync, compare household_id, subject_id,
owner_generation and profile_version. Do not copy SQL or call its independent
transaction wrapper. Reader also checks installed household/context equality.

OwnerPrivacyReader.privacy(context) returns internal frozen OwnerPrivacyReadResult
with revalidate: Callable[[], Awaitable[None]] and finalize: Callable[[], PrivacyView].
Preparation performs exact context/binding/clock validation and combined sole-owner
authorization in the exact factory rollback-only UoW. Capture snapshot after UoW
exit and verify source/session time. State starts prepared. revalidate claims
validating synchronously before its first await, so duplicate/concurrent use fails.
After ordinary route revalidation, it checks binding, enters a fresh rollback-only
UoW, samples UTC after lock acquisition, performs combined authorization, awaits
rollback and fully exits async-with. Post-exit clock/expiry/binding checks precede
authorized state. Reacquire the state claim and require it is still validating
before authorizing: a duplicate validation or early finalization during an await
must poison the original in-flight attempt too. Failure or cancellation poisons
the result permanently.

The route helper validates exact envelope/callbacks, awaits ordinary
revalidate_owner_request_context outside reader error mapping, then awaits
pending.revalidate() and immediately calls pending.finalize(). Finalize claims
consumption before validations (early use and replay permanently fail), checks
context/session clock, sealed graph and captured source/native identity/version,
and requires captured observed_at <= the checked current UTC time (including a
clock already rolled back before this GET), then invokes the pure projector. Strictly reconstruct exact PrivacyView and every
exact nested PrivacyEffectStatusView from exact __dict__ field sets with strict
model validation; reject subclass, extra/missing field, model_construct poison,
list-instead-of-tuple and async finalizer output. Close accidental coroutine
results before rejection. No await or SQL follows successful final authorization
exit before finalization/model return. Never evaluate finalize inside async-with.

Ordinary route auth errors retain 401; reader/source/last-authorization/cleanup
errors become owner_read_unavailable. Cancellation propagates. Reader transactions
never commit; existing proof nonce writes and ordinary route auth commit remain.
BEGIN IMMEDIATE and the factory lock establish one observed authority transaction.
The same-event-loop continuation after exit is synchronous, but native threads or
external DB connections can race after rollback. This is not DB/native/HTTP atomic
delivery or a guarantee through later middleware/socket awaits.

## UI and acceptance

Extend the existing PrivacyAccessView system-list: retain each effect label/state,
add localized explanatory detail from a dedicated privacy-effect-messages.ts
mapping and the common current-process/time disclosure. Add English/Hindi keys to
i18n.ts, shared unknown fallback and localized top-level state labels. Keep
existing page controls/layout; do not redesign or change activation authority.
Include Privacy GET in baseline authenticated management reads on every owner
route, deduplicated with route-specific resource keys. Respect existing initial
view handling, read-generation invalidation and stale/aborted response guards.
This lets Home and the global rail reflect known CLOSED without first visiting
Privacy. A loading/error/unavailable read remains visibly unconfirmed; it does
not imply OPEN. Do not require successful known-OPEN telemetry to allow the
existing preemptive activation: preserve authenticated/capability/pending checks,
disable on known CLOSED as today, and permit existing capability-authorized
activation when telemetry is unknown. No new mutation path or authority is added.
Seven rows remain visible for CLOSED responses including six absent capabilities.
Special-case legitimate inactive/empty effects before the current empty-registry
fallback in privacyPlaneRows: it is a valid OPEN result, not missing telemetry.
Deactivate remains eligible only for known CLOSED authority plus its existing
freshness/capability gates; failed_local_authority never enables privacy reduction.
The Privacy landing page may keep its current summary; this work must expose the
new diagnostic copy wherever its existing effect list is rendered.

Acceptance requires pure matrix tests, exact graph mismatch tests, real production
auth and synthetic SQLCipher connected HTTP tests, event-barrier race/exit tests,
both locales and unknown-code rendering tests, plus existing builder/route/DTO
regressions. No live providers, network, browser or process automation is needed.
No concrete unresolved authority decision was found. Requiring durable history,
physical verification or cross-process atomic delivery would be new scope requiring
root/user adjudication, not an implementation assumption.

## Main-agent self-review

The main agent read the complete source/design inputs and current implementation.
Actor-neutral activation is grounded in offline/actions.py edge_keyword invocation.
Source properties, enabled missing telemetry, one-shot poisoning during awaits,
producer-time versus current authorization time and valid inactive UI handling are
explicit. UI baseline reads do not add authority or make safety activation depend
on telemetry. No unresolved major design choice or public schema change is selected.
Full Phase1 and installed assembly remain required; no completion claim is made.
