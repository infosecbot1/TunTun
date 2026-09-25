# Owner Privacy effect contract map — factual design input

**Date:** 2026-09-21  
**Scope:** existing normative meaning of the seven public `PrivacyEffectId` values for
the next owner `GET /api/v1/privacy` design. This note makes no implementation,
schema, controller-selection, or product-policy decision.

## Contract common to all seven rows

- The current public order is exactly
  `p1.conversation_capture`, `p2.tuntun_home_dispatch`,
  `p3.camera_outcomes`, `p4.room_media_display`,
  `p5.private_ai_desktop_robot`, `p6.remote_plugin`, and
  `shared_display_projection`
  (`apps/core/src/tuntun_core/api/operational_dtos.py:39-67`). An active or degraded
  `PrivacyView` must contain that complete order; inactive and
  `failed_local_authority` must contain no effects (`:213-264`).
- Normatively, `authority_revoked` means the prior generation can authorize no new
  work; `acknowledged` means the responsible process/device accepted the stop or
  clear request; `physically_verified` requires the owning phase's accepted
  independent observation. Timeout, disconnect, stale generation, or missing
  observation is `unverified`, never success
  (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:409-423`).
  Authority commits before fan-out (`:409-409,423-423`), so the semantic timeline is
  **authority revocation commit -> stop/clear request -> acknowledgement -> accepted
  independent physical observation** where those stages apply.
- The current Python DTO enforces only a subset: `authority_revoked_at` is always
  required; stop time is required for `stop_requested`/`acknowledged`/
  `physically_verified`; acknowledgement time is required for `acknowledged`/
  `physically_verified`; verification time is required only for
  `physically_verified` (`operational_dtos.py:181-210`). It does **not** require later
  fields to be absent in an earlier state, order the timestamps, constrain
  `unverified`, or relate `deadline_at` to another time. The planned UI contract does
  require exact positive-state presence, chronological order, and
  `deadline_at >= authority_revoked_at`
  (`docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:256-290`),
  but it still does not provide the missing observations or define the timestamp
  owner for this GET.
- Per-effect deadlines are phase-owned. The only registry-level fixed targets are
  Reachy/core P95 <=250 ms and display-clear acknowledgement <=1 second; other
  controllers use their declared stop/lease/timeout bounds
  (`six-phase-ui-ux-design.md:423-423`). These targets do not themselves supply a
  truthful public UTC `deadline_at`.

## Seven-row mapping

`A/S/K/P/D` below means `authority_revoked_at` / `stop_requested_at` /
`acknowledged_at` / `physically_verified_at` / `deadline_at`.

| Effect ID | Normative effect and independent continuation | Controller contract | Timeline/deadline contract | Phase 1 capability / diagnostic status |
|---|---|---|---|---|
| `p1.conversation_capture` | Cancel graph, STT/search/LLM/TTS, Reachy capture windows, playback and requested gesture/motion, and clear approved ephemeral context. Already-sent provider work cannot be recalled and endpoint delivery may remain unverified (`six-phase-ui-ux-design.md:413-413`). | The effect spans at least Core and Reachy and overlaps the nine Phase 1 acknowledgement names, but no normative source maps those nine components to this row or chooses the row's one `controller` string. The nine names are only registered component codes (`apps/core/src/tuntun_core/services/privacy/component_reconciliation.py:11-33`). | `A` is the canonical generation commit; `S` is actual post-commit cancellation/Reachy-stop issuance; `K` is acceptance by each responsible process/device; `P` requires accepted independent observation, not accounting success. Canonical authority revocation and recognized Reachy-local audio/motion stop have P95 <=250 ms (`six-phase-ui-ux-design.md:409-409`). The Phase 1 fan-out also has one absolute **monotonic** 500 ms response-path bound (`phase1-anchor-design.md:489-489`), which is not a stored UTC `D`. No normative aggregate rule says which subeffects must reach `K` or `P` for this single row. | **Installed/mandatory.** Privacy Shield/`OFFLINE_ONLY`, local stop, and one conversation are mandatory Phase 1 capability (`phase1-anchor-design.md:539-545`). Exact wall timeline/controller mapping remains absent. |
| `p2.tuntun_home_dispatch` | Deny new Tuntun actions/routines and cancel work not externally committed. Physical switches, vendor controls, HA state, and already-authorized/independent HA routines continue; dispatched effects are reconciled, not undone (`six-phase-ui-ux-design.md:414-414`). | Semantics span Core policy/action authority and Home Assistant/device control. The architecture distinguishes Tuntun policy/action, the HA adapter/integration, HA, and physical controls (`program-architecture-a-h.md:131-141`); it does not choose one public controller or a seven-to-nine-ack mapping. | General `A/S/K/P` meanings apply. Fresh commissioned observations, not command acknowledgement, establish verified HA/device outcomes (`phase2-home-automation-design.md:141-141,244-244`), but no normative privacy-effect aggregation rule or single `D` is fixed for this row. | **Capability absent; diagnostic row still globally registered.** Home Assistant and smart-home control are explicitly excluded in Phase 1 (`phase1-anchor-design.md:94-103,634-644`; `program-architecture-a-h.md:124-126`), while the P1 UI task explicitly lists this row in the seven-effect diagnostic registry (`six-phase-ui-execution.md:1162-1183`). Its absent-capability state mapping is unspecified. |
| `p3.camera_outcomes` | Cancel Tuntun alerts, anonymous presence, selected-frame requests, playback/export grants, and uncommitted outcomes. Independent recorder/microSD/hub/NVR and existing exports continue (`six-phase-ui-ux-design.md:415-415`). | The row is Tuntun camera-outcome authority, **not** `reolink_recorder`; the recorder is a separately labelled state (`phase3-vision-presence-storage-design.md:684-702`). No exact scalar controller is normatively assigned. | General `A/S/K/P` meanings apply. Tuntun media/outcome processing must stop within the Phase 1 P95 <=250 ms authority deadline, while recorder state remains independent (`phase3-vision-presence-storage-design.md:691-700`). A downstream stop acknowledgement may yield acknowledged/unverified, but recorder continuation cannot produce `P`; no complete physical-verification aggregation or UTC `D` rule exists. | **Capability absent; diagnostic row still globally registered.** Reolink/camera integration is excluded in Phase 1 (`phase1-anchor-design.md:94-103`; `program-architecture-a-h.md:124-126`), while the global P1 diagnostic registry retains this row (`six-phase-ui-execution.md:1162-1191`). Its absent-capability state mapping is unspecified. |
| `p4.room_media_display` | Revoke room capture leases, stop Tuntun speech, request Tuntun-initiated player stop, and clear display sessions. Independently controlled/already-running music may continue (`six-phase-ui-ux-design.md:416-416`; `phase4-voice-media-displays-design.md:372-372`). | The effect spans Core, room endpoints, media controller/player adapters, and display agents; no source chooses one public controller or defines how their evidence collapses to one state. | General `A/S/K/P` meanings apply. Display clear acknowledgement target is <=1 second; other subcontrollers retain their own bounds (`six-phase-ui-ux-design.md:423-423`). The Phase 4 plan distinguishes a five-second signed clear-request expiry from the <=1-second acknowledgement target and rejects stale/unbound receipts (`phase4-voice-media-displays-execution.md:6887-6895`). No single aggregate `D` or `P` rule exists. | **Capability absent; diagnostic row still globally registered.** Multi-room/media/display capabilities are later-phase (`phase1-anchor-design.md:94-103,638-644`; `program-architecture-a-h.md:124-126`), while the P1 diagnostic registry retains this row (`six-phase-ui-execution.md:1162-1183`). Its absent-capability state mapping is unspecified. |
| `p5.private_ai_desktop_robot` | Cancel inference and knowledge response work, desktop grants/jobs, selected-frame CV, robot session authority and future motion leases; send robot stop. Prior egress/writes cannot be undone; robot delivery/stop may be unverified and the watchdog/e-stop remain authoritative (`six-phase-ui-ux-design.md:417-417`; `phase5-private-ai-desktop-robotics-design.md:1036-1040,1069-1072`). | This bundles Core/model proxy, desktop helper, and robot safety. No source selects one scalar controller or defines aggregate acknowledgement/verification across the nonphysical and robot portions. | General `A/S/K/P` meanings apply. Physical e-stop and network-stop processing each have distinct P95 <=250 ms requirements, and the software stop is explicitly not equivalent to the physical e-stop (`phase5-private-ai-desktop-robotics-design.md:899-905`). Those robot bounds do not determine one composite row `D`, nor whether nonphysical cancellations must reach `K`/`P`. | **Capability absent; diagnostic row still globally registered.** Local LLM, desktop, and robot are outside Phase 1 (`phase1-anchor-design.md:94-103,638-644`; `program-architecture-a-h.md:124-126`), while the P1 diagnostic registry retains this row (`six-phase-ui-execution.md:1162-1183`). Its absent-capability state mapping is unspecified. |
| `p6.remote_plugin` | Revoke remote application sessions/routes and plugin capabilities/jobs. VPN-provider metadata and an already-rendered plugin result cannot be recalled (`six-phase-ui-ux-design.md:418-418`). | The effect spans Core, VPN adapter, and plugin supervisor. No normative source selects one scalar controller or a physical-verification source. | General `A/S/K/P` meanings apply. The Phase 6 plan commits authority for remote sessions/routes and plugin grants/calls before queuing a stop (`phase6-remote-access-product-hardening-execution.md:3605-3612`), but defines no effect-level wall timestamps, physical observation, or `D`. A plugin's ordinary five-second invocation limit is not stated as this privacy-stop deadline (`phase6-remote-access-product-hardening-design.md:341-354`). | **Capability absent; diagnostic row still globally registered.** Remote administration is excluded (`phase1-anchor-design.md:94-103,638-644`) and Phase 6 defaults its capability feature IDs to absent (`phase6-remote-access-product-hardening-execution.md:3568-3570`), while the P1 diagnostic registry retains this effect row (`six-phase-ui-execution.md:1162-1183`). Its absent-capability state mapping is unspecified. |
| `shared_display_projection` | Revoke every display fetch handle/manifest and send clear. A disconnected screen may retain pixels until local expiry/reboot and must be shown unverified with possible physical owner action (`six-phase-ui-ux-design.md:419-419`). | Core plus the display agent are implicated, but no normative source selects the scalar controller. This overlaps the display portion of `p4.room_media_display`; no source defines double-counting or which receipt advances which row. | `A` precedes clear issuance `S`; a valid bound display receipt can establish `K`; `P` still requires accepted independent evidence that pixels disappeared. Missing/stale/replaced/expired/unbound receipts remain unverified (`phase4-voice-media-displays-execution.md:6887-6895`). Clear acknowledgement target is <=1 second, but exact UTC `D` ownership is absent. | **Capability absent; diagnostic row still globally registered.** Shared-display capability arrives with the later multi-room/display phase (`phase1-anchor-design.md:638-644`; `program-architecture-a-h.md:124-126`), while the P1 diagnostic registry retains this row (`six-phase-ui-execution.md:1162-1183`). Its absent-capability state mapping is unspecified. |

## What existing contracts do and do not determine

### Determined

1. The effect IDs, order, public fields, and broad state meanings are fixed
   (`operational_dtos.py:39-67,181-225`; `six-phase-ui-ux-design.md:409-423,624-637`).
2. Canonical authority revocation is one generation-changing commit before fan-out;
   it is not proof of downstream or physical stop (`six-phase-ui-ux-design.md:409-423`;
   `program-assurance-delivery-i-s.md:105-112`).
3. Later-phase independent systems and prior external effects must remain separately
   truthful. Missing capability/evidence can never be inferred as success
   (`program-assurance-delivery-i-s.md:420-432`).
4. Phase 1 installs only the Phase 1 conversation effect's capability family; the
   capability families represented by the other six rows are absent until their
   owning phase/gate. That feature-absence rule applies to capability APIs, controls,
   configuration, packages, and mutation routes (`program-assurance-delivery-i-s.md:23-29`;
   `program-architecture-a-h.md:27-27,179-182,493-493`). Separately,
   `privacy_effect_registry_v1` is a P1-P6 read model and the Phase 1 UI task lists
   all seven effects (`program-architecture-a-h.md:468-468`;
   `six-phase-ui-execution.md:1162-1183`). Therefore capability absence does not
   require omission of its read-only diagnostic row.

### Ambiguous or absent; must not be fabricated by the GET

1. **Exact controller mapping:** `controller`, `reason_code`, and
   `safe_message_id` are merely bounded display text in the current DTO
   (`operational_dtos.py:181-197`). The planned UI enum lists possible controllers
   (`six-phase-ui-execution.md:227-235`) but does not map a controller to each effect,
   and several effects deliberately span multiple controllers. Existing test fixture
   strings are examples, not normative authority.
2. **Seven-to-runtime mapping:** there is no authoritative mapping from seven public
   rows to nine acknowledgement components or the three durable reconciliation
   effects; the accepted source inventory already records this absence
   (`.superpowers/sdd/owner-privacy-read-source-map.md:61-71,113-122`).
3. **Actual wall timeline:** current authority and activation/worker sources do not
   retain the complete truthful `A/S/K/P/D` wall history. Monotonic response-path
   values cannot be emitted as UTC, `created_at` is not authority-transition time,
   and global accounting success is not physical verification
   (`owner-privacy-read-source-map.md:25-51,66-71`;
   `.superpowers/sdd/owner-privacy-post-global-next-input.md:35-48`).
4. **`updated_at`: no rule fixes its meaning.** The DTO requires only an aware
   datetime (`operational_dtos.py:213-225`). No normative privacy section defines it
   as authority time, latest durable transition, latest effect transition, or GET
   observation time. `clock.now()` would therefore invent semantics
   (`owner-privacy-read-source-map.md:120-122`).
5. **Disabled/unavailable runtime mapping: no exact rule exists.** Program rules say
   missing capability yields `unavailable`, `unknown`, or absent registration, never
   inferred success (`program-assurance-delivery-i-s.md:428-430`). But
   `PrivacyShieldState` has only `inactive`, `active`, `degraded_local_blocked`, and
   `failed_local_authority`, and `PrivacyEffectState` has no `absent`/`unavailable`
   (`operational_dtos.py:33-54`). Active/degraded requires all seven diagnostic rows,
   including the six whose capability families are absent in Phase 1. No normative
   text explicitly forbids projecting such a row as `unverified` with
   `controller="core"` and a not-installed reason, but no text selects that mapping,
   defines its `authority_revoked_at`, or registers that exact reason/message either.
   It is therefore **unspecified, not prohibited**. The installed-reader-missing and
   authority-read-failure mapping is separately unresolved
   (`owner-privacy-read-source-map.md:72-74,113-119`).
6. **Current single-household privacy-history scope is not fixed.** The program's
   primary deployment is one owner-managed household
   (`phase1-anchor-design.md:6-7`; `program-assurance-delivery-i-s.md:3-7`), but that
   product boundary does not give existing unscoped durable privacy rows household or
   process-epoch lineage. The current schema has neither, so the GET cannot infer
   authenticated-household ownership from authentication alone
   (`owner-privacy-read-source-map.md:43-48,90-94,123-125`). An explicit installed
   single-household boundary or schema-level lineage remains a design decision.
7. **Generation lower bound conflicts:** the current public DTO permits generation
   zero (`operational_dtos.py:181-184`), while the planned UI contract requires at
   least one (`six-phase-ui-execution.md:256-260`). The next design must not silently
   tighten or reinterpret this public field.

## Design handoff conclusion

Existing contracts are sufficient to preserve the seven semantic labels, truthful
progress meanings, independent continuations, known phase-owned targets, and Phase 1
capability-absence requirements while still retaining the global seven-row diagnostic
registry. They are **not** sufficient to construct an active/degraded production
`PrivacyView` from current facts: doing so still requires an explicit authoritative
choice for absent-capability row representation, controller/aggregation mapping,
wall-timeline ownership (including `updated_at`), and durable household/process
lineage. Until those are resolved, the current production `unavailable` reader is
more truthful than manufacturing a seven-row history.

## Clarification: feature absence is not diagnostic-row absence

The earlier wording treated the complete-seven-row DTO and Phase 1 capability
absence as a contradiction. That was too strong and is corrected above.

### Genuine normative requirements

- Conditional **capability** absence removes its API, UI control, configuration route,
  package registration, backend capability, and mutation/admission route; it is not a
  disabled front-end toggle (`program-architecture-a-h.md:27-27,179-182,493-493`;
  `program-assurance-delivery-i-s.md:23-29`).
- The privacy projection is separately defined as the cross-phase
  `privacy_effect_registry_v1` for P1-P6 (`six-phase-ui-ux-design.md:407-425`;
  `program-architecture-a-h.md:468-468`). Before activation the console states the
  registry and independent continuations (`six-phase-ui-ux-design.md:425-425`).
- The Phase 1 UI work explicitly registers exactly all seven diagnostic effects
  (`six-phase-ui-execution.md:1162-1183`), matching the current active/degraded DTO's
  exact seven-row requirement (`operational_dtos.py:213-264`). Thus listing the
  later-phase domains is not itself advertising or enabling their capabilities.
- Any absent capability must not be inferred as a successful effect; program-wide
  truth remains `unavailable`, `unknown`, or absent registration rather than invented
  success (`program-assurance-delivery-i-s.md:428-430`).

### What remains inference rather than MUST

- No cited source says an absent capability's diagnostic row **must** be
  `unverified`, or that it must use `controller="core"`, `reason_code="not_installed"`,
  a particular `safe_message_id`, or a synthetic deadline.
- No cited source says that combination is forbidden. `unverified` includes missing
  observation in the registry semantics (`six-phase-ui-ux-design.md:421-421`), and
  `core` is in the planned controller vocabulary
  (`six-phase-ui-execution.md:227-235`), so it is structurally plausible. But
  capability absence is not explicitly equated with missing observation, and the
  actual authority-revocation wall time remains mandatory on the current wire.
- Therefore the exact absent-capability projection is a remaining product/contract
  choice, not a discovered prohibition. Whatever is chosen must preserve the
  distinction between a listed diagnostic domain and an installed callable
  capability, must never imply physical success, and must use real—not GET-sampled—
  transition evidence.
