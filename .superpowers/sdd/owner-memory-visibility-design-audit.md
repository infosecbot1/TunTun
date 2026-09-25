# Owner memory visibility design audit

2026-09-20. Read-only source/design audit; no production, test, schema, dependency, git, or live-system changes. This file is the sole artifact. Paths below are relative to this worktree.

## Conclusion

The accepted privacy policy is sufficient for the active-profile owner browser slice, but the existing implementation is not a complete authority implementation to reuse unchanged. In particular, child body access requires persisted record/proposal authority that is absent today. Delivering those accepted child-body paths requires the writer/binding prerequisite below, followed by one metadata-first authorization policy used by browser, query, and export callers. Permanently making every child row opaque would leave the accepted feature incomplete.

The earlier `owner-memory-sources-next-audit.md` table has two substantive errors: child `household_all` is not guardian-only once exact child-safe authority is proved; child working context is not a durable browser-administered record. Its lifecycle defect description is also stale: current create assigns episodic expiry and replace preserves existing expiry (`local_memory.py:1040–1070`).

## Evidence and divergences

Abbreviations: `LM` = `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`; `CS` = `apps/core/src/tuntun_core/services/identity/consent.py`; `ANCHOR` = `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md`; `IMPLAN` = `docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md`; `UI` = `docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md`.

| Finding | Evidence and consequence |
|---|---|
| Generic existing audience helper is narrower for adult access to child `household_all` | `LM:1189–1213` allows it only to child self/current guardian. Accepted `IMPLAN:5949–5991` first proves child authority, then allows owner/adult household audience membership independently. Do not reproduce the helper as the complete browser policy. |
| Existing helper is broader in other cases | It adds `subject_private` for every same-subject class, adds non-child `household_all` without a Guest guard, and has no `kind == policy` branch (`LM:1202–1213`). Accepted Guest denial, invalid child audiences, policy owner-only rules are explicit (`ANCHOR:70–74,385–391`). Upstream callers may constrain some cases; the shared helper itself does not establish these invariants. |
| Exact historical child authorization cannot currently be proved | Only row ID/scope/version/kind/audience/sensitivity/expiry enter export metadata (`LM:63–77`). `0005_memory.py:29–83` has no row consent ID, guardian ID/generation, child-safe grant, or quarantine state; no later migration references these additions. `memory_proposals` similarly has generic decision grant but no captured child authority (`0005_memory.py:97–184`). |
| Latest consent is necessary, insufficient | `CS:372–453` checks active profile, latest grant, time, receipt HMAC, and receipt/current-profile guardian equality. It does not compare a historical memory binding or consult a separate current disclosure/policy registry. `LM:803–846` adds exact latest-receipt snapshot comparison, still with no record binding. A new guardian's current consent must not reactivate an old guardian's records (`ANCHOR:72–74`). |
| Existing export is useful for transaction shape, not a drop-in browser projector | Profile export selects metadata then exact-matches version/kind/audience/sensitivity/expiry before selecting `content_json` (`LM:395–414,461–532`). Public `authorize_record_body` requires a full `MemoryRecord` and opens multiple UoWs (`LM:555–605`). Single-record export passes that body-bearing object through `SqlMemoryExportProjectionPolicy` (`data_lifecycle.py:2722–2753`). Neither supplies an in-UoW metadata-only API today. |
| Consent failure classification must stay precise | `ConsentDenied` includes ordinary missing/revoked/expired receipt and invalid HMAC (`CS:398–424`). Existing `_require_child_memory_consent` catches **all** exceptions (`LM:1132–1149`), so it cannot truthfully derive `blocked` versus source failure. A projector must use the typed public consent API, retain exact receipt on success, and distinguish known denial reasons from integrity/service errors. |
| One old UI test example is under-specified | `six-phase-ui-execution.md:968` labels stale guardian opaque without lifecycle qualification. Normative `ANCHOR:390`, `IMPLAN:5994–6016`, and anchor implementation test `phase1-anchor.md:1414` require no object without independent lifecycle authority. An owner who was formerly guardian retains opaque owner administration; a former guardian with no such authority does not. |

## Exact visibility decisions

`BODY` means typed content and authorized metadata; `OPAQUE` means only the closed administrative field set; `NONE` means no row, handle, count contribution, or distinguishing existence response. First authenticate the browser zone, then same-household current active actor/target, record existence, and permitted lifecycle access. Cross-household/missing/deleted records return NONE. Integrity/service failures are unavailable, never a synthesized empty success. Non-owner entries describe shared policy; they do not add non-owner sessions to the owner routes.

| Actor and record | Accepted outcome |
|---|---|
| Current owner, policy kind | BODY regardless of stored audience, after normal scope/current-row/integrity checks. Evaluate the policy-kind exception before ordinary audience/guardian branches (`ANCHOR:386`; `IMPLAN:5973–5979`). This is system authority, not permission to reveal arbitrary child working context. |
| Non-owner, policy kind | No body regardless of self/guardian/audience; OPAQUE only if independently entitled to lifecycle administration, otherwise NONE. Children/Guest have no browser zone. |
| Owner/adult self, valid ordinary adult `subject_private`, `household_adults`, `household_all` | BODY, through that actor's authorized browser zone and any additional applicable restrictions. No self-access shortcut for invalid `guardian_child` on an adult. |
| Owner administering another adult's `subject_private` | OPAQUE. |
| Other adult, another adult's `subject_private` | NONE. |
| Owner/other adult, valid `household_adults` or adult-origin `household_all` whose audience includes actor | BODY subject to applicable sensitivity/consent restrictions; owner role is not the basis. Current Phase 1 storage has no independent extra restriction column: do not invent a sensitivity ceiling or claim a missing restriction is satisfied. |
| Exact current primary guardian, child `guardian_child` | BODY only after record-bound child/guardian generation, exact current consent and separate exact approval checks. Owner status alone gives only OPAQUE. |
| Current non-guardian owner/other household adult, child `household_all` | BODY only after the same exact child authority checks plus explicit child-safe audience approval. This is the missed case in the prior report. |
| Owner with child consent missing/revoked/expired, stale record binding, invalid child audience, or absent child-safe proof | OPAQUE. Do not fetch body. Non-owner without independent lifecycle authority gets NONE; current guardian's scoped lifecycle authority may yield OPAQUE. |
| Former guardian | Same independent audience rules as another adult. Child `guardian_child` gives NONE unless actor separately remains current owner (OPAQUE). Valid newly reapproved child `household_all` can include that adult through household audience; former guardianship grants nothing. |
| Child or Guest actor | No browser memory object/session. Conversation child rules are separate and may read only eligible own child namespace; no owner-browser authorization capability is reused as conversation authorization. |
| Child `working` row | No browser-administered body/list item. Working child context is ephemeral; reject it at durable staging and quarantine invalid restored durable rows (`ANCHOR:64,70`; `IMPLAN:6722–6729`). A future recovery/quarantine screen is separate from presenting an invalid row as normal durable memory. |
| Adult `working` row | Ordinary adult audience rules; working is not itself an authority exemption. Expiry must come from stored session/lifecycle evidence. |
| Expired but retained non-deleted valid durable row | Browser administration may show expired metadata and body according to the same actor/audience matrix. `UI:256–258` expressly includes expired state/detail, while `ANCHOR:380` prohibits expired records in **model context**. Do not reuse recall/export's `valid_until > now` guard as the browser's entire visibility decision, or broaden recall/export by removing it globally. |
| Deleted, unknown, cross-household; inactive/revoked target in this bounded active-profile slice | NONE; same outward failure as an unknown handle. Historical revoked-profile administration is not defined by current read service and should remain out of this slice. |

Additional sensitivity/consent restrictions always narrow BODY; they never enlarge it (`UI:278`). Do not equate `Sensitivity.RESTRICTED` query maximum with a proof that no additional restriction exists.

## Minimum child-authority prerequisite (existing accepted behavior)

Implement the accepted plan's authority capture, not a new privacy scheme (`IMPLAN:6239,6717–6742,6799–6832`):

1. Persist server-loaded `child_consent_receipt_id`, `guardian_id`, `guardian_generation` on each child proposal, then copy exactly to approved record/revision together with the exact approving grant and `child_safe_audience_approval_grant_id` for `household_all`. Bind subject, household, audience, target record/version, and final approved claim to the approval. Retain consent policy/disclosure versions via the referenced immutable receipt and the prepared action's existing policy binding; never reconstruct historical authority from today's latest receipt. Schema constraints must reject partial bindings and invalid child audiences. Persist or derive an unambiguous quarantined/ineligible state for legacy/restored rows lacking proof.
2. At staging, use `ConsentService.require_current_in_uow`; reject child working durable proposals and invalid audiences. The authority fields are server-owned, not provider/browser-supplied assertions. Current `MemoryProposalDraft` and `ApprovedMemory` carry no such evidence (`packages/contracts/src/tuntun_contracts/memory.py:107–125,195–207`).
3. At exact approval/edit approval, reload profile/current receipt and require current guardian passkey actor, matching captured generation/receipt, final claim/audience commitment, and current target version. Change the current adult-self authorization assumption deliberately at this child-scoped boundary; do not simply permit a guardian ID as an alias for the child. Preserve adult-self isolation. Store the approving grant as the explicit child-safe proof only for an exact `household_all` approval.
4. Reassignment/revocation invalidates pending authority and existing body eligibility. New consent alone never transfers old records. Reapproval creates a new approved version with new captured evidence; do not rewrite old binding columns to today's guardian. Legacy rows remain body-ineligible until exact reapproval or deletion.
5. Reuse the record-binding comparison in browser, recall, and export before body selection. Updating only browser would leave contradictory public authorization paths. Existing export snapshot comparison is reusable mechanics, but missing binding data cannot be fixed by another latest-consent check.

These changes are implementation of already accepted semantics, not a major new policy approval. An intentionally opaque first increment is safe as an explicitly incomplete dependency stage, not completion of child memory administration.

## Concrete integration interface

Add public immutable metadata/decision types and in-UoW operations on `LocalMemoryQueryService`, preserving its ownership of the existing consent dependency:

```python
async def authorize_metadata_in_uow(
    self, uow: IdentityUnitOfWork,
    metadata: MemoryReadMetadata,
    context: MemoryReadContext, *,
    purpose: Literal["owner_browser", "subject_privacy", "recall", "export"],
    now: datetime,
) -> MemoryProjectionAuthorization: ...

async def read_authorized_body_in_uow(
    self, uow: IdentityUnitOfWork,
    authorization: MemoryProjectionAuthorization, *, now: datetime,
) -> MemoryRecord | None: ...
```

`MemoryReadMetadata` contains only server-loaded canonical ID/scope/version/kind/audience/sensitivity, validity/creation/deletion facts, and captured authority bindings. `MemoryProjectionAuthorization` is internal, immutable, exact-type, and contains `body|opaque|none`, exact metadata, authenticated actor/purpose, validated consent evidence and profile generations; it never becomes a bearer capability or wire DTO. `read_authorized_body_in_uow` repeats the current metadata/profile/consent checks, with purpose-specific expiry behavior, before an exact `SELECT content_json`; an externally constructed decision cannot skip reauthorization. Missing/stale row yields NONE, corrupt data raises source-unavailable.

The purpose is chosen by trusted composition, never a request field; `owner_browser` requires current owner class as well as the owner's current passkey session already revalidated by `ProductionOwnerPasskeyAuthService.require_current_in_uow` (`owner_passkeys.py:353–375`). The generic `MemoryReadContext` merely transports server-authenticated actor IDs; it is not authentication by itself. Do not add non-owner routes in this slice. Implement only the caller purposes actually wired, with explicit failure for unsupported ones; do not create unused permissive branches.

`SqlOwnerMemoryReader` owns the read-only UoW, owner-session check, safe metadata selection, filtering/paging, token handling and DTO projection. It calls the new public service methods; no `_child_memory_consents`, `_clock`, or private helper imports. Pass `ActionMemoryRuntime.memory_queries` into `build_owner_read_ports`; its existing construction already uses `identity_services.consents` (`bootstrap/action_memory.py:251–264,670–674`; `bootstrap/owner_read_views.py:17–55,80–83`). This is ordinary wiring.

## Field/source and response rules

| Projection field | Source/rule |
|---|---|
| handle | Server token over exact memory ID/version and session/scope/purpose, not canonical UUID. Detail reauthorizes. |
| kind; created_at; expires_at | Stored `kind`, `created_at`, `valid_until` (`0005_memory.py:35,41–43`). |
| lifecycle state | Derived from stored deletion/expiry and exact current pending delete; never assert `suspended` absent evidence. Deleted records are omitted. |
| opaque sensitivity band | Closed display map `public/household -> low`, `personal -> personal`, `sensitive/restricted -> high`; precise value stays internal. |
| review_at | Only persisted writer-enforced review evidence; current schema has none, so null. |
| storage/count summaries | Explicit unavailable where no authoritative source exists; no ciphertext/JSON length, constant `single`, or inferred low storage. Pending actions must match exact household/subject/target/current version and unexpired proposal. |
| consent_health | Current verified child receipt is prerequisite evidence, but not proof that the record's full authority is current. Missing/stale binding must not be advertised as fully current memory consent. Known missing/revoked/expired consent is blocked; unavailable mapping/source is unavailable; HMAC/integrity fault makes read unavailable. Distinguish these with a typed internal consent assessment instead of the catch-all LM wrapper. |
| body audience/sensitivity/content | Exact stored values/typed payload only after BODY. Convert related profile/participant IDs to purpose-separated opaque handles. Owner DTO incompatibility is source-unavailable, not silent coercion or downgrade to OPAQUE. |

Opaque output is exactly the field set in `identity_memory_dtos.py:382–393`; body adds only the defined authorized fields (`409–422`). Never expose proposal reason, provenance, commitments, private title/source, exact content length, audience or precise sensitivity on opaque paths, including filters/counts (`ANCHOR:390–391`).

Current owner wrappers map every read failure to identical `503 owner_read_unavailable` (`api/owner_reads.py:325–340,371–376`); the accepted general projector describes unknown/denied as identical not-found (`IMPLAN:6016`). Preserve uniform current failure behavior within this slice unless the route contract is deliberately updated to uniform 404. Never make hidden-existing=503 and missing=404. List NONE contributes no item/count/cursor evidence; legitimate owner opaque metadata may contribute its allowed safe fields. This difference is an endpoint contract correction, not a privacy-policy change.

## Bounded verification matrix

- Parameterize self/other adult/current owner/current guardian/former guardian/Guest/child against private/shared/guardian/policy; prove exact BODY/OPAQUE/NONE and zero `content_json` selection on every non-body path.
- Child proofs: absent receipt, expired at equality, revoked, HMAC failure, replaced latest receipt, old guardian generation after reassignment, new consent without record reapproval, exact reapproval, child-safe grant absent/substituted. Other adult child `household_all` succeeds only after full proof.
- Policy is owner-only even for non-owner self/current guardian/broad audience; owner policy exception precedes ordinary audience restriction. Invalid child working/private/adults rows never become browser bodies.
- Adult working and expired retained rows use browser matrix; recall/export retain their own expiry bounds. Deleted/unknown/cross-household handles are indistinguishable and produce no body load.
- Metadata/body race: row replacement, audience/sensitivity change, deletion, consent revocation, guardian reassignment, session invalidation between metadata and body/serialization all fail closed; exact detail handle never retains an old authorization.
- Test safe filter/count projection and DTO failure without private-value oracles; missing summaries remain unavailable, corruption is not silently an empty list.

## Actual policy decisions still outside this slice

Retained memory administration for inactive/revoked profiles, any new per-record sensitivity restriction beyond existing accepted consent/audience rules, and exposing invalid/quarantined child working content in a recovery UI need a defined policy if requested. No major policy approval is needed for the documented exact child binding, household-all membership, policy-owner ordering, typed in-UoW interface, unavailable summary representation, or purpose-specific browser/recall expiry behavior: those follow the accepted sources above.
