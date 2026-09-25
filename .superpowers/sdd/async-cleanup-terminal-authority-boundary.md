# Nonreceipt cancellation: terminal-authority boundary

2026-09-24. Independent source-only audit. No source edits, imports, runtime, Git or network. All paths below are worktree-relative.

## Conclusion

The missing terminal source is a **specific unapproved search audit-source contract**, not a blanket inability to use V1 audit while global V2 lineage decisions remain pending. Existing V1 append can genuinely authenticate event bytes and a private payload commitment. It does **not already supply an approved search interruption event, exact operation binding, retained-source verification, or permission to populate the reserved audit reference**. Implementing cancellation terminalization now by inventing those semantics—or substituting a volatile receipt-style witness—would cross the accepted Gate B boundary.

This finding does not require every audit producer to wait for every proposed V2 feature. It also does not establish that all three outstanding owner-lineage proposals are logically necessary for any possible live-only event design. It establishes that the currently accepted search contracts explicitly withhold this source contract; a narrower exception would itself require explicit adjudication, not ordinary wiring authority.

## Exact normative boundary

- `search-status-task3-design-acceptance.md:17–18` accepts an enforced-NULL reserved audit reference until genuine Gate B approval; it explicitly forbids guessed audit lineage and treats actual writer integration separately from bridge mechanics.
- `search-status-task3-repository-blueprint.md:244–247` requires Gate B/Task 4 to replace that CHECK under a reviewed schema/source contract before populating the field. The foundation creates neither audit-only rows nor authenticated lineage claims.
- Blueprint `:675–689` requires an actual minimized failure/interruption event, exact replay and authenticated operation/household proof. Held Gate B includes per-event lineage, retained metadata, version/disclosure/deletion policy and actual pre-decision interruption producers. Current-owner binding is expressly not an alternative.
- Blueprint `:816–818` names authenticated audit-source policy and actual failure/decision events as the unresolved major choice. Its closed relation `:1009–1012` requires an approved actual interruption/failure source after owned cleanup, no receipt, correct admitted cause, and genuine absent-with-approved-proof/released/denied/settled accounting. Resource settlement alone does not permit completion from `closing`.
- `search-status-private-bridge-execution-contract.md:678–680` states no approved proof exists for no_web/failure/interruption; private strings, zero cost, no reservation and successful resource release do not fill the gap. The accepted contract retains that boundary.

The inspected blueprint and bridge hashes exactly match their acceptance records: `b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10` and `ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f` respectively.

## What V1 actually supplies—and what it does not

`packages/contracts/src/tuntun_contracts/audit.py:12–20` defines an event ID/time, actor, action, outcome, reason, correlation ID and payload commitment. `services/audit/ledger.py:106–123` computes the public hash over predecessor plus canonical draft and a keyed, domain-separated MAC over hash plus body. `:135–190` appends the real row and returns its receipt; `AsyncAuditLedger.append:276–289` delegates to the actual supplied transaction. This is genuine append machinery, not a table-row existence predicate. Commit/full exit and trusted semantic producer ownership remain separate obligations.

An existing example, `services/audit/privacy_receipts.py:119–190`, builds a purpose-separated commitment to specific privacy job/activation/generation/state facts, calls actual append and commits its bound marker. Its event says a privacy request was recorded. It does not certify search-operation interruption, its exact SearchOperationKey, cause generation, completed route cleanup or no-reservation proof. Reusing that receipt as search terminal authority would change its meaning.

V1 can cryptographically carry new committed facts *if an approved producer contract defines them*. Cryptographic extensibility is not that contract. Conversely, a legitimate current-process event proof would not by itself authenticate the household ownership of an entire historical chain or authorize legacy adoption, restore or disclosure. `owner-audit-lineage-approval-checkpoint.md` and the unapproved proposal distinguish those global cardinality/store identity, retained version metadata, and legacy recovery decisions. None is inferred approved here.

## Current implementation gaps

1. `apps/core/migrations/versions/0023_search_status_lifecycle.py:130–131` enforces `decision_audit_receipt_id IS NULL` and explicitly reserves its removal for Gate B. This is not merely missing optional dependency injection.
2. `services/search/status_writes.py:817–834` admits the shape of failure/interruption cleanup permits, and `:999–1003` checks the `approved_audit` candidate tag/reference. These mechanics do not authenticate an audit producer. `:903` explicitly marks audit-dependent events uncomposed.
3. `adapters/sqlcipher/search_status_repository.py:2007–2084` proves existing subject/route/accounting/receipt sources and returns audit ID/time as `None`; `:2140–2142` rejects `no_web/interrupted/failed` as pending recovery. No actual search audit append/verification terminal writer exists in the searched search service paths.
4. `services/search/operation_handoff.py:757–784` acknowledges causes only for a genuine receipt cursor. `_prepare_finish` in `status_writes.py:2106–2134` requires a source-backed terminal cursor and acknowledged causes. Wiring actual route release, task drainage and capture cannot manufacture that missing source.

Inspected current hashes: ledger `93bafaeae4052d9948db6d09d8d51c2e84f94bf3fb953ec34ac693af13687dbc`; bridge `8efffa756853261ad38fc628d8b9099f061864b41d6a1bfdc055428b44c7a332`; repository `45ab85f3adc1f058fef34aa609bc68c7855485875364315733d3abed140406a8`.

## Precise next boundary

Actual positive cancellation completion needs approval of the search-specific minimized terminal event/source and its exact household/operation/cause/accounting binding, producer/transaction and replay-verification rules, plus the schema/source lifecycle needed to retain and reference it. The approved relation already supplies much of the owner/native/CAS mechanics; those are implementable details **after**, not substitutes for, that source approval.

A narrowly proposed V1 current-process solution is technically discussable but is not currently approved and must explicitly address the enforced-NULL schema and retained-source obligations. No new proposal or approval question is issued here. Continue independently authorized real product work; do not spend the gap manufacturing additional expected-refusal tests or claim that setup-only tests complete cancellation.
