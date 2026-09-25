# Owner-lockout typed graph delta review

2026-09-24. Bounded source-only delta review following actual-assembly report `51853dc8a15b6b3eb1fd0a33ab12e32661a04e52a486c05ae3188f1a3f19ce0d`. Compared actual typed graph with frozen final Task 3 blocks (`a7e728f0`), accepted overflow amendment (`149507aa`) and approved lease typing amendment (`28f8a6cc`). No Python execution/imports, runtime/tests, lint/typecheck, Git, network, or source edits. ROOT's reported runtime/type/lint results are not independently reproduced here.

## Disposition

No concrete P1/P2 accidental behavior change found in the inspected typed/lease/SQL delta. This disposition is limited to the pinned afterimages below; it does not claim the outstanding guard qualification or complete Tasks 1–3 runtime success.

## Checked deltas

- **SQL literal joins:** read and source-text compared the complete `_SELECT_PRIOR` dictionary and `_preserved_rows_in_tx` query dictionary against the frozen main. Shell text extraction concatenated their double-quoted literal contents without evaluating/importing Python; both comparisons returned no differences. This includes all eleven selection families and the awkward but exact mid-token joins in action-proposal SQL (`r` + `.authority_retired_at`, `SEL` + `ECT`, and the nested recovery binding JSON path). The table order/conditions, household/subject predicates, retained-state SQL, bound parameters and limits remain unchanged. Also inspected the dynamic full-row CAS, evidence insert, audit lookup, epoch read/update, candidate collision and claim queries: separators, parameter order and rowcount checks remain intact.
- **Typed scalar extraction:** `_text_value` and `_bytes_value` require exact existing scalar types and return the original object; they do not coerce, synthesize missing values, or supply defaults. Their use in lifecycle strings, timestamps, presence construction, receipt scope and ownership intent preserves genuine producer data. Corrupt types now fail deliberately at the narrowing boundary instead of reaching an incidental type/parse error. The previous-audit-hash guard permits the existing initial-chain `None`, otherwise exact text. It does not replace chain authentication.
- **Phase narrowing:** explicit candidate/factor/replacement and non-null binding-subject guards reject impossible inputs before dereferencing. Valid parsed pending/committed runs already require those values. No guard catches authentication errors, enters a fallback success path, skips an effect check, or relaxes deadline handling. The `RetirementKind` cast follows closed `_MEMBER_SPEC` membership; public record parsing remains strict.
- **Row overloads and UoW seam:** `_row(required=True/False)` overloads describe the same actual implementation: missing required evidence denies; optional evidence returns `None`. `OwnerLockoutUnitOfWork` annotation and the existing facade's explicit cast preserve the same real bound UoW identity. They do not allocate an adapter original, replace a factory, or manufacture a missing repository. The partial-collaborator rejection and ordinary five-facade map remain.
- **Loop binding:** all four `partial(...)` sites match the real helper signatures: audit `event_id`; member-link `kind,row,scope` in selection and completed-effect loops; replacement `kind,original,updates`. Each leaves only the actual worker transaction positional and is immediately awaited. Each captures that iteration's values, preserving exact original-row CAS and member scope; no deferred shared-loop closure remains at those sites.
- **Bounded binding parser:** widening `require_binding` input annotations to `object` preserves runtime byte type/length checks, bounded JSON parsing, canonical equality, configured key ID, exact digest type/length and constant-time expected-HMAC check. It does not accept a previously rejected binding.
- **Committer:** accepted overflow check remains after exact authenticated selection and before claim validation/final grant/challenge consumption. Original outcome/full-exit/release gates, readback proof-scope equality, expiry-safe committed reconciliation and no retry mutation remain. `_note`'s `suppress(BaseException)` is confined to adding diagnostic notes, replacing the earlier equivalent try/except; it does not suppress operational failures.
- **Lease amendment fidelity:** actual wrapper delegates entry/exit to the real `_ClosedEnrollmentPositiveLease`, whose only added field is strong `_owner`; it inherits the original positive-lease registry/lock behavior unchanged. `_denied` getter/setter, `quarantined` and `retain_unreleased` forward to that contained lease. Three actual same-task close attempts, original/factory rooting, primary preservation and denied lock retention remain. The terminal probe changes exactly the two registry representation assertions to identify `lease._positive` and prove `_owner is lease`, while preserving original/native/guard/lock/no-readback/finalizer assertions. This checks implementation fidelity to the independently reviewed amendment; it is not a new independent design approval of my own recommendation.

No matrix, policy expansion, Task 4 exposure or further production change is proposed by this review. Adjacent marker/lower-guard implementation is outside this typed graph delta except where its existing facade seam is inspected.

## Afterimage pins

Production paths are relative to `apps/core/src/tuntun_core/`.

| Source | SHA-256 |
| --- | --- |
| `services/auth/owner_lockout.py` | `9c21f280d2305042ef090830c1ed5691ec7fa6fdcd07b44b9cbc9ab9f6367118` |
| `services/auth/owner_lockout_ports.py` | `3c2c00c585ae9d9272a3b4ab4e4321c6a9637fe1bdd274e45040d09ec4abb617` |
| `services/auth/owner_lockout_challenge.py` | `731d443f7c3d3ff4527147b32b24c641685692c7f825d4f57dbe3da740ebb45f` |
| `deploy/owner_lockout_scope.py` | `d9bc2159aa7e9c2b8e9e397fa23264db2a00e4d0f3612047d066442ce2abd3b5` |
| `adapters/sqlcipher/owner_lockout_repositories.py` | `95dd41d9898f753acbc69dcd4a3d9be6540fb3aa1133b24a7ab60f513584bfce` |
| `adapters/sqlcipher/owner_auth_repositories.py` | `b7492a8f19e3e1ea837c310d3ea031b5a30ff2465055af74e851655cbf5b4173` |
| `tests/fixtures/owner_lockout_terminal_probe.py` (repository root) | `f5703146b2b0702a1ca85b1715089464baa12b18c32a71414fc832a6f2a99e26` |
