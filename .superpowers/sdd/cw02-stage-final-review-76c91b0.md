# CW02 staging final review: merge `76c91b0af6e77f36f50c6897a098d5140539ee18`

Date: 2026-09-07
Reviewer: Codex final-review subagent
Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-cw02-stage`

## Verdict

APPROVED.

I found no blocking or actionable findings in the CW02 staging merge. The merge preserves the controlled-web-execution security boundaries, composes cleanly with the existing Qwen/provider-routing work, keeps canonical generated artifacts in sync, and passes focused adversarial validation for the high-risk seams.

## Scope reviewed

- Merge commit: `76c91b0af6e77f36f50c6897a098d5140539ee18`
- First parent / staging base: `cc44b54812b78168bb45e152a12bb41761dac01c`
- Second parent / approved CW02 source: `983d267879489894ba4ceca93bdb7e1266d084d9`
- Required context read and treated as untrusted routing material:
  - `docs/superpowers/plans/2026-08-27-tuntun-phase1-controlled-web-execution.md`
  - `.superpowers/sdd/cw02-stage-integration-report.md`
  - `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/cw02-secure-two-pass-search/.superpowers/sdd/cw02-final-rereview-983d267.md`
  - `docs/superpowers/plans/cw02-next-workflow-checkpoint-design.md`

## Findings

No blocking findings.

No non-blocking actionable findings.

## Merge and conflict-resolution evidence

- `git show --no-patch --pretty=raw 76c91b0af6e77f36f50c6897a098d5140539ee18` confirmed this is the intended two-parent merge: parent 1 `cc44b54812b78168bb45e152a12bb41761dac01c`, parent 2 `983d267879489894ba4ceca93bdb7e1266d084d9`.
- `git diff-tree --cc --stat 76c91b0af6e77f36f50c6897a098d5140539ee18` showed the expected 75-file CW02 merge delta, including controlled-search runtime, API routes, generated contracts/OpenAPI/admin client, and tests.
- `git show --remerge-diff --stat --format=short 76c91b0af6e77f36f50c6897a098d5140539ee18` reduced the manual conflict review to 18 conflict-resolution files. I inspected the material seams rather than trusting the integration report.
- `rg -n "^(<<<<<<<|>>>>>>>|={7}$)" .` returned no conflict-marker matches.
- `git show --check --format=short 76c91b0af6e77f36f50c6897a098d5140539ee18` exited 0.
- `git diff --name-status 76c91b0af6e77f36f50c6897a098d5140539ee18^1 76c91b0af6e77f36f50c6897a098d5140539ee18 -- README.md README.rst README` returned empty output; README was not touched by the merge.

The highest-risk conflict seam was `apps/core/src/tuntun_core/bootstrap/container.py`. The resolved file preserves Qwen/provider-routing setup in `_build_qwen_fallback_runtime` while adding CW02's `compose_controlled_search`. In particular:

- `ProviderRouter` still wraps `AttemptRunner` with the Qwen pre-reservation authorizer and primary/fallback clients (`container.py` around lines 889-920).
- `compose_controlled_search` constructs the controlled-search runtime with current provider reviews, citation compliance, exact search execution authority, OpenAI search adapter, active-task tracking, route authorizer, two-pass orchestrator, second-pass attempt runner, exact-body redaction receipts, route lifecycle cleanup, and citation registry (`container.py` around lines 2033-2254).
- The active canceller registration is exception-safe: `controlled-openai-search` is unregistered if composition fails (`container.py` around lines 2145-2263).
- Simulated guest app installation only installs citation inspection when the production controlled-search runtime is the owned runtime and then checks the route inventory (`container.py` around lines 2530-2678).
- Task 1 identity wiring shares the same `SearchActiveTaskRegistry` between the search-route revocation worker and the provider-route revocation handler (`container.py` around lines 3120-3187).

## Requirement evidence

Adult-only / no child or Guest search:

- `SearchConsentAuthorizer.require_adult_web_search` rejects non-owner/non-adult profiles, unidentified subjects, and missing subjects before current consent is read (`apps/core/src/tuntun_core/services/search/route_authorization.py` around lines 591-636).
- `WebModePolicy.decide` returns no-web for offline/no-web preflight, requires adult self-consent, current provider review, current citation compliance, and a non-null subject before issuing any route (`apps/core/src/tuntun_core/services/search/mode_policy.py` around lines 96-213).

First pass is exactly one controlled web-search call:

- The first-pass OpenAI payload is built by one shared canonical helper and includes only `web_search`, `max_tool_calls: 1`, `tool_choice: "required"`, `store: False`, bounded output tokens, and source inclusion (`apps/core/src/tuntun_core/adapters/openai/search.py` around lines 127-160).
- The same helper is used for both pre-route commitment and dispatch body construction (`apps/core/src/tuntun_core/adapters/openai/search.py` around lines 163-190).
- `observe_search_accounting` rejects duplicate/multiple search calls and unknown output shapes before attestation (`apps/core/src/tuntun_core/adapters/openai/search.py` after line 238).

Second pass has no tools and only normalized citation material:

- `build_openai_search_reasoning_wire_request` passes only current question, locale, citation IDs, and normalized citation text, then calls the no-tool reasoning wire builder with `allowed_tools=()` and `store=False` (`apps/core/src/tuntun_core/adapters/openai/search.py` around lines 204-235).
- `AttemptBackedSearchReasoner` commits the exact second-pass body before provider dispatch and records body-bound redaction receipts at household sensitivity (`apps/core/src/tuntun_core/services/search/workflow.py` around its search-reasoning factory/orchestrator path).

Route consumption and network-send boundary:

- `SearchRouteAdapterAuthorizer.authorize` re-reads the issued route, requires unconsumed state, rechecks authoritative prerequisites, consumes the route, and returns a minimized `SanitizedSearchRequest` only after committing the same transaction (`apps/core/src/tuntun_core/services/search/route_authorization.py` around lines 1356-1406).
- `SearchProviderExecutionAuthority` rebinds route, request, consumption receipt, budget reservation, provider-call row, and exact request-body HMAC immediately before `send_preclaimed` (`apps/core/src/tuntun_core/services/search/provider_execution.py` around lines 71-109, 166-227, and 315-407).
- If dispatch is rejected before network start, the exact unsent route is released; once provider I/O begins, settlement is shielded from cancellation (`apps/core/src/tuntun_core/services/search/provider_execution.py` around lines 409-541).

Public source gate and bodyless citation inspection:

- `SourceGate` requires HTTPS, no credentials/fragments, port 443, strict IDNA host canonicalization, tracking-query stripping, public addresses only, and current DNS resolution matching the pinned addresses (`apps/core/src/tuntun_core/services/search/source_gate.py` around line 180 onward).
- `PinnedBodylessHeadTransport` connects to the numeric pinned address, verifies TLS for the original hostname, sends a credential-free `HEAD`, bounds headers, and reports `response_body_bytes_read=0` (`apps/core/src/tuntun_core/adapters/network/bodyless_link_preflight.py` around lines 203-361).
- `CitationLinkSafety.inspect` rejects HEAD-unsupported, redirect loops, unsafe redirects, DNS drift, body reads, and pin mismatches before inspection returns a usable copy-only result (`apps/core/src/tuntun_core/services/search/citation_inspection.py` around lines 105-303).
- The API inspection route validates canonical `turn_id`, uses session binding, returns JSON with `Cache-Control: no-store`, and does not expose redirect navigation (`apps/core/src/tuntun_core/api/routes/citations.py`).

Workflow ordering / no remote navigation after inspection:

- Linear workflow prepares provider context, decides web mode before ordinary provider egress, routes `OfflineOnlyBranch` without cloud generation, runs controlled search without baseline provider egress, and clears ephemeral content at turn end (`apps/core/src/tuntun_core/workflows/conversation.py` around lines 430-510).
- LangGraph node order places `decide_web_mode` before `authorize_provider_egress`, skips ordinary provider egress for `ControlledSearchPlannedBranch`, and keeps checkpoint state content-free (`apps/core/src/tuntun_core/workflows/langgraph_adapter.py` around lines 41-50; `apps/core/src/tuntun_core/workflows/nodes.py` around lines 162-226; `apps/core/src/tuntun_core/workflows/state.py`).
- `TurnOutput` exposes only local `citation_ids` and canonical local marker paths of `/citations/{id}/inspect?turn_id={uuid}`; incomplete outcomes cannot carry citations (`packages/contracts/src/tuntun_contracts/ports.py` around lines 75-103).

Revocation, cancellation, and cleanup:

- `ProviderRouteRevocationHandler` cancels active controlled-search tasks for `web_search` before provider-call reconciliation and budget reservation settlement (`apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py` around lines 320-352).
- `SearchRouteTurnLifecycle.close_turn` releases/deletes only routes proven unsent and schedules durable revocation effects for routes that have moved past the safe-unsent phase (`apps/core/src/tuntun_core/services/search/route_authorization.py`).
- `ControlledSearchWorkflow.close_turn` closes route lifecycle and citation registries while preserving the primary error and attaching cleanup failures as notes (`apps/core/src/tuntun_core/services/search/workflow.py`).

Provider capability gating:

- `SearchAdapterRegistry.register_openai` requires a coherent `SearchCapabilityProbeRecord`, current runtime provider identity, provider review, citation compliance review, exact attestation key/root, and a valid adapter before making OpenAI search dispatchable (`apps/core/src/tuntun_core/services/providers/search_capability_probe.py` around lines 557-620).

## Validation run

All commands below were run in `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-cw02-stage` with logs under `/private/tmp`.

| Area | Command | Result |
| --- | --- | --- |
| Contract fixtures canonical | `UV_CACHE_DIR=/private/tmp/cw02-stage-final-review-uv-cache TMPDIR=/private/tmp uv run --package tuntun-contracts python scripts/generate_contract_fixtures.py --check` | exit 0 |
| Schemas canonical | `UV_CACHE_DIR=/private/tmp/cw02-stage-final-review-uv-cache TMPDIR=/private/tmp uv run --package tuntun-contracts python scripts/generate_schemas.py --check` | exit 0 |
| OpenAPI canonical | `UV_CACHE_DIR=/private/tmp/cw02-stage-final-review-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core python scripts/generate_openapi.py --check` | exit 0 |
| Admin client canonical | `TMPDIR=/private/tmp pnpm --filter @tuntun/admin generate:openapi`; then `git diff --exit-code -- packages/contracts/openapi/admin-v1.yaml apps/admin/src/api/generated/admin-v1.ts` | both exit 0 |
| Focused search/security pytest | `UV_CACHE_DIR=/private/tmp/cw02-stage-final-review-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core --extra simulation pytest tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_active_tasks.py tests/integration/search/test_search_workflow_branching.py tests/security/search/test_citation_inspection_api.py tests/security/search/test_citation_link_preflight.py tests/security/search/test_public_address_gate.py tests/security/search/test_redirect_gate.py tests/security/search/test_answer_schema_absence.py tests/integration/providers/test_attempt_runner.py::test_qwen_pre_reservation_authorizer_runs_before_budget_reserve tests/integration/providers/test_attempt_runner.py::test_mutated_route_authorization_is_rejected_before_provider_io_and_releases_exact_scope -q` | 129 passed, 1 warning |
| Contract/OpenAI pytest | `UV_CACHE_DIR=/private/tmp/cw02-stage-final-review-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core --extra simulation pytest tests/contract/openai/test_search_request.py tests/contract/openai/test_search_source_mapping.py tests/contract/search/test_search_contracts.py tests/contract/test_v1_fixtures.py tests/contract/test_v1_types_and_ports.py tests/contract/test_contract_generators.py -q` | 273 passed, 3 skipped, 1 warning |
| Container/revocation pytest | `UV_CACHE_DIR=/private/tmp/cw02-stage-final-review-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core --extra simulation pytest tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes tests/integration/api/test_guest_bootstrap.py::test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure tests/integration/api/test_guest_bootstrap.py::test_production_container_installs_owned_controlled_search_and_citation_routes tests/integration/identity/test_subject_revocation_handlers.py::test_subject_revocation_cancels_matching_live_controlled_search_after_commit tests/integration/identity/test_subject_revocation_handlers.py::test_sql_provider_revocation_uses_consumed_search_route_metadata_to_settle_active_call -q` | 6 passed, 1 warning |
| Admin typecheck | `TMPDIR=/private/tmp pnpm --filter @tuntun/admin typecheck` | exit 0 |
| Admin lint | `TMPDIR=/private/tmp pnpm --filter @tuntun/admin lint` | exit 0 |
| Focused Python lint | `UV_CACHE_DIR=/private/tmp/cw02-stage-final-review-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core ruff check ...` over CW02-touched core/search/provider/contract/test paths | `All checks passed!` |
| Focused Python types | `UV_CACHE_DIR=/private/tmp/cw02-stage-final-review-uv-cache TMPDIR=/private/tmp uv run mypy ...` over CW02-touched core/search/provider/contract source paths | `Success: no issues found in 27 source files` |
| Private-data scan | Copied the 75-file merge delta to `/private/tmp/cw02-stage-final-private-scan.iCwxI5`, then `UV_CACHE_DIR=/private/tmp/cw02-stage-final-review-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core python scripts/verify_private_data.py /private/tmp/cw02-stage-final-private-scan.iCwxI5` | `private-data scan: PASS` |
| Worktree cleanliness | `git status --short` after validations | clean |

The only recurring warning was `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.base`; it is unrelated to this merge's controlled-search behavior.

## Deployment-readiness judgment

Approved for staging deployment from this merge. The security-sensitive requirements I reviewed are enforced by both static boundaries and focused tests:

- child/Guest and unidentified actors fail before search route issuance;
- first pass is bound to one OpenAI `web_search` call with `store=false`;
- second pass is bound to no tools and normalized citation snippets only;
- provider I/O requires current route/prerequisite/budget/claim/request-HMAC binding immediately before network start;
- source/citation inspection is public-address-gated and bodyless;
- Graph and linear flows keep content outside checkpoint state and skip ordinary provider egress for controlled-search branches;
- active controlled-search work is cancellable during subject/provider revocation; and
- generated schema/OpenAPI/admin artifacts are canonical.

I did not run a live paid-provider search or a production deployment in this final review. That is appropriate for this offline staging-merge approval; runtime provider availability remains gated by the capability probe and current provider/citation reviews.
