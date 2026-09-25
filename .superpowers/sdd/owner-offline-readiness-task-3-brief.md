### Task 3: GET-only DTO, finalizer seam, strict client and generated contracts

**Files:** 12-path contract set in `.superpowers/sdd/owner-offline-contract-file-map.md`,
plus new `apps/core/src/tuntun_core/api/owner_offline_read.py`. Owns owner_reads.py
and routes/owner_reads.py. UI files are Task 5, not this task.

**Produces:**
```python
class OwnerOfflineStatusView(OwnerApiModel):
    state: Literal["ready", "privacy_blocked", "unavailable"]
    initialization_state: Literal["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"]
    offline_asr_available: bool
    privacy_closed: bool | None
    asr_observed_at: UtcDatetime
    observed_at: UtcDatetime
    prompt_catalog_version: Literal["guest-1"]
    prompt_tests: tuple[OfflinePromptOptionView, ...]
@dataclass(frozen=True, slots=True, repr=False)
class OwnerOfflineReadResult:
    finalize: Callable[[], OwnerOfflineStatusView]
type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OwnerOfflineReadResult]]
```

- [ ] RED: capture legacy OfflineCapabilityView/prompt mutation schema hashes before change. Test seven states×privacy true/false/null, exact nine-entry registry/order/text, required null/strict bool/time/extra keys, unknown states/reverse times/old GET rejection. Route tests prove exact envelope/model checks, finalizer runs after owner revalidation, constructed/tampered DTO rejection, revoked owner never finalizes and cancellation propagates. Preserve authenticated fixtures.
- [ ] DTO validator computes `available = initialization_state == "ready" and privacy_closed is not None`; expected state unavailable if false, otherwise privacy_blocked iff closed, else ready. Enforce exact registry/ordered UTC times. Change only GET response binding. Specialized helper reads exact envelope, awaits existing owner revalidation, synchronously finalizes, exact/strict reconstructs the DTO, then returns without further await. Validate callable; redact repr; reject async finalizer results. Production callback single-use is Task 4, never a public token schema.
- [ ] Generate `.venv/bin/python scripts/generate_openapi.py --write && node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`. Match complete Python validation in runtime client, exercising real client.read with all malformed states. Preserve mutations/receipts/legacy schemas.
- [ ] Run mapped contract/app suites and focused client tests/type/lint. Explicitly report temporary Task 5 fixture type failures, never suppress them. Write Task 3 report; freeze independent review packet.

