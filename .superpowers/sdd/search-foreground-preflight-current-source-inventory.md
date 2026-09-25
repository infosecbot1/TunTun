# Task 7 foreground full-cloud preflight: current-source inventory

2026-09-23. Bounded source-only inspection; no runtime, network, installed store, test,
provider, credential, browser, device, VPN or Git action occurred. The target Task 7
files/tests do not yet exist. Existing reports mention the design, but no prior report
contained this current insertion-point/prerequisite inventory.

## Conclusion

**Complete Task 7 cannot honestly proceed on current bytes.** The adopted design closes
the major network-policy choices: one foreground, fixed official origin, DNS/TCP/TLS
only, one attempt, three-second total deadline, system certificate/hostname/SNI
verification, no proxy/HTTP/auth/application content/retry/background/GET probe, and a
five-second display observation (`search-status-design-draft.md:102-119`, plan
`:303-313`). What remains is implementation, not another network-policy decision.

Completion is nevertheless gated by two absent production authorities and one explicit
approval dependency: real adult/session identity plus its boundary lifecycle (Task 5),
profile/session no-web source (Task 6), and authenticated household/operation lineage for
the required pre-search cloud audit (Gate B/Task 4). Task 7 itself requires replacing the
hard-coded search inputs and emitting that cloud audit (`search-status-plan-draft.md:313`),
so these are dependent gates, not optional later status work.

## Exact pre-STT insertion and plumbing seams

| Route | Present source | Exact insertion/dependency change |
| --- | --- | --- |
| Linear conversation | Local post-wake routing ends at `workflows/conversation.py:417-428`; first STT payload dispatch is `:429`. | Inject the one composed `FullCloudPreflight`; call `require_for_turn(turn.turn_id)` after the offline early return and immediately before `ports.transcribe`. Add the required constructor dependency at `:367-390`. |
| LangGraph | Local post-wake routing/early return is `workflows/nodes.py:111-134`; first STT dispatch is `:135-138`. | Call the same dependency through `_content_free_await` between `:134` and `:135`. Thread it through `build_nodes` (`:81-96`), `workflows/langgraph_adapter.py:82-108`, and `LangGraphConversationEngine.__init__`/`build_graph` (`:150-195`). `langgraph_adapter.py` is a required edit omitted from Task 7's current file list. |
| Shared workflow composition | `bootstrap/container.py:3652-3671` constructs both engines before passing one to `build_workflow`; fallback construction repeats at `:3756-3803`. | Add one exact-instance preflight argument at both construction families; checking only `build_workflow` would miss the preconstructed production engines. Synthetic callers must inject a deterministic transport double, never an online/no-op production source. |
| Installed independent voice | `adapters/openai/poc_voice.py:375-400` opens the exact admitted session and enters `PttExecutionPhase`; the provider client is constructed at `:401`, while the first actual STT call occurs later at `services/poc/live_voice_turn.py:275-320`. | Pass the same `FullCloudPreflight` into `OpenAILiveVoiceTurnFactory` and call it after the active-turn operation lease is established (`poc_voice.py:390-400`) and before client/pipeline construction (`:401-506`). Factory composition is `bootstrap/installed_live_cloud_production.py:796-858`. This is an independently composed route; transport supervision is not STT authority. |

## Reusable real prerequisites

- Exact session admission and stop fencing already exist: `SessionManager.open` captures
  a privacy permit and installs the active admission (`sessions/manager.py:174-225`);
  `active_context_lease` returns exact household/context-session binding (`:145-172`),
  and `accepts_results` is already consumed before/after workflow work
  (`workflows/contract_workflow.py:95-125`).
- Exact privacy/operation ownership is real: native privacy snapshots/open checks are
  `privacy/authority_store.py:169-198`; `RoutePrivacyPermit.require_current` compares the
  exact epoch/generation/raw word (`providers/privacy_admission.py:39-76`); the operation
  tracker admits and rechecks the exact turn (`privacy/operation_lifetime.py:405-451`).
  `AttemptRunner` demonstrates the reusable lease pattern and rechecks before provider
  preparation (`providers/attempts.py:197-248`). A preflight lease can therefore recheck
  before DNS, TCP and TLS without inventing a second privacy authority.
- Current consent, provider review, runtime identity, route and per-call accounting are
  real. Route authorization revalidates subject, consent, privacy receipt, review,
  activation and reservation (`providers/route_authorization.py:933-1049`) and gateway
  invocation retains final privacy fences (`services/providers/gateway.py:280-314`).
- Installed OpenAI speech admission already reopens current policy/review/runtime identity
  and activation evidence (`installed_live_cloud_production.py:287-316,662-715`). The
  governed policy fixes `https://api.openai.com/v1` and validates review/hard-limit/runtime
  facts (`providers/openai_speech_activation_commissioning.py:230-273,399-456`).
- Read-only budget ingredients exist: immutable pricing quotes are used by
  `BudgetGuard._prepare_reservation` (`budget/guard.py:493-515`) and authoritative monthly
  commitments/freeze can be read without reservation
  (`budget/accounting.py:74-128`). Actual `BudgetGuard.reserve` mutates storage
  (`budget/guard.py:744-907`) and must not be used merely to assess preflight.
- DNS and TLS primitives already exist but the HTTP transport must not be reused as the
  preflight: `SystemPublicResolver` supplies bounded cancellable DNS
  (`adapters/network/public_resolver.py:16-114`); `SystemPinnedTlsConnector` connects to a
  numeric resolved address with default certificate validation and original-host SNI
  (`adapters/network/bodyless_link_preflight.py:42-90`).

## Missing prerequisite interfaces / required ownership

1. `services/providers/connectivity.py`, `services/providers/cloud_preflight.py`, and
   `adapters/network/provider_connectivity.py` are absent. The new adapter must compose
   only resolver + pinned TLS connection/close; `PinnedBodylessHeadTransport` writes an
   HTTP request (`bodyless_link_preflight.py:292-368`) and is therefore disallowed.
2. There is no read-only full-turn prerequisite authority. It must resolve the exact
   active session/turn, identity generation, privacy/stop lease, STT+reasoning+TTS
   consents, current review/runtime identity/activation, immutable price inputs, current
   freeze and worst-case aggregate feasibility before permitting the connectivity check.
   Each real provider operation still reserves its own exact cost later.
3. Adult identity is only a protocol (`personalized_turn_context.py:84-101`). Installed
   production supplies `_GuestOnlyIdentity`, which always returns no subject
   (`installed_live_cloud_production.py:419-423,777-785`); the planned
   `conversation_authority.py` and `boundary_lifecycle.py` are absent. Guest remains
   forced no-web, but this cannot satisfy adult Phase1 or the shared exact subject source.
4. Search preference sources are absent and search authority still fabricates
   `no_web_requested=False` plus online preflight
   (`bootstrap/container.py:2096-2206`, especially `:2180-2185`). Task 6 must supply the
   exact profile/session result consumed by Task 7; owner/admin identity is not a substitute.
5. The provider origin is currently duplicated rather than shared: the client private
   constant/config is `adapters/openai/client.py:16,117-134`, while the governed policy
   separately fixes the same literal (`openai_speech_activation_commissioning.py:39,230-273`).
   Task 7 needs one immutable endpoint-origin source (host `api.openai.com`, port 443,
   SNI/certificate name from the governed URL) consumed by both real client and preflight;
   this makes `adapters/openai/client.py` an additional required narrow edit.
6. Connectivity failure publication is absent. `ProviderGateway` has no observation sink
   (`gateway.py:105-120`) and marks an application invocation before calling `invoke`
   (`:130-164,280-314`). Add a closed transport-failure reporter/classifier without
   treating TLS preflight as a gateway call or converting an already-sent call to
   never-sent. OpenAI transport failures are currently translated only after gateway
   failure (`adapters/openai/transcribe.py:318-347`; `adapters/openai/errors.py:11-31`).
7. The required cloud-audit source cannot yet be completed. `AuditDraft` has no household
   or operation field (`packages/contracts/src/tuntun_contracts/audit.py:12-20`) and the
   chain table has no such column (`adapters/sqlcipher/foundation_0001.py:188-207`). Gate B
   must approve and provide the authenticated source envelope/reopen/retention contract;
   the absent `services/search/decision_audit.py` cannot be replaced by a sidecar.

## Dependent gates and next action

- Gate A must explicitly release the source lane; this inventory is not that release.
- Land/accept Task 5's real identified-conversation + boundary lifecycle and Task 6's
  exact profile/session preference source, then resolve Gate B's authenticated audit-source
  contract. Add the shared endpoint-origin, read-only full-turn budget/prerequisite reader,
  and transport-failure reporter to the Task 7 owned interface/file set.
- Only then release **complete Task 7** across all three dispatch paths and the hard-coded
  search authority replacement. Offline verification must use synthetic DNS/TCP/TLS and
  payload counters. It proves ordering, fencing and zero application payload on denial;
  it does not commission real DNS/TLS/provider reachability. Live/browser/provider/device
  commissioning remains separate Gate E authority and evidence.
