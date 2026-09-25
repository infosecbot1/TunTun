# Stage B constructor singleton independent source review

Spec: PASS. Quality: PASS. No actionable source findings within the released two-path scope. This is a source gate only; constructor runtime and the full control matrix remain ROOT work. No runtime/native cleanup success is claimed.

## Frozen inputs

Read the complete binding brief, implementation report, and 368-line source package. Independently read-only hashed:

- Brief: `60b2e7cb0d8ba3efcd165e72f93ed6d15ed9a79d13c612f3905324abe6a3f69c`.
- Full source package: `2691bfc7d87d628c309e15e2010f842d991e36cb6d2443c1befc700cdae7f0e5`.
- Caller: `04e55f967d671e0b753fb8c7b8f786984ca391331b0f3f9b6f5e2e49d87a2289`.
- New constructor probe: `abbf6ba6f84a864c27dfaf2d6de6a823428d69fc0e8ad8aaba38d288198a0b74`.
- Shared lifetime helper: `ab8d24532376da0b05bebf18c98dee5a628cd071515c680ca8f2f02e1a0615e4`.
- Factory probe: `1d7bbe61af01383c0f4a29f6f8cdb13559d2b8029819266f93a635366333f537`.

ROOT supplied full caller reconstruction to beforeimage `6e941046`, Ruff/format results, and baseline raw `74552c4e`. Those are ROOT evidence, not reviewer execution. I reviewed the diff's complete caller change and the live original harness/native sources; I did not repeat runtime, reconstruction, lint, or format commands.

## Specification assessment

1. Caller extraction is minimal. The sole new alias, public async `tmp_path` wrapper, private helper with keyword-only default `capture_evidence=None`, evidence forwarding, and the two guarded blocks match the brief. The original callback, list, patch scope, waits, producer handoff, assertions, and final snapshot equality remain intact in the diff. The cleanup map retains the original empty list before its callback populates it. The body map captures the actual wrapper, actual `None` outcome, and restored constructor after the original snapshot; `body_complete` is last. Entry/harness producers and their default-None behavior are unchanged.

2. Constructor validation is distinct from factory abandonment. Probe lines 118–143 require one exact `AsyncUnitOfWork`, same body wrapper, literal `None` outcome, native terminal release, cleared sync/task/lock/owner, and a settled failed-entry attempt with no UUID, bind, claim, capture, or seal. The real attempt settlement is independent from cleanup settlement; the no-transaction acknowledgment retains the actual token and real reserved cursor. Factory failure's unsettled-entry contract is not reused.

3. The genuine constructor is saved before invoking the body, outside its fault scope. The existing callback proves its single call occurs in the real cleanup owner while that wrapper owns the factory lock/active-owner claim and has no sync object. Probe lines 109–110 retain and inspect the same original constructor-call list; line 129 checks both the body's restored binding and current native binding against the saved class. No second observer or synthetic constructor is introduced.

4. Error/task identity checks retain exact C, P, native `_Result`, route/factory task lists, cleanup owner/settlement, and producer. C is the exact `_EntryFault` with the fixed constructor message and no added notes; P is the distinct exact cancellation with its fixed message and one expected cleanup note. Cleanup scopes, cause/ack generations, absence of setup/fallback, failed phase, released record fields, slot state, ordinary acknowledgment, no-network/no-signal state, and one-shot producer completion are explicitly checked. Body/harness completion is necessary and cannot bypass the shared runner.

5. Inventory checks preserve actual list identities and sequence multiplicities. The owner list equals the saved entry prefix plus precisely the one new wrapper, which is absent from that prefix and appears once. The local singleton is an overlapping observation of the final owner element, not an extra custody list. Adapter items equal their entry snapshot; setup items remain in the genuine setup list. Every prior outcome is separately required to retain identity and a terminal committed/rolled-back state; only the new wrapper may have `None`. Shared validation additionally enforces disjoint owner/adapter/setup inventories, exact native types, physical release, and unlocked/unquarantined factory, before close and after refusal.

6. The new file reuses both frozen lifetime APIs; its parent path uses only standard-library imports and the standard-library-only helper, with the fixed scenario and exact `entry constructor` label. The shared 40s/5s bounds, PID/PGID/JSON checks, normal reap, and surviving database check remain unchanged. The domain checker returns `None` after its assertions; no acceptance predicate weakens common checks.

## Native semantics and custody assessment

Read the complete shared lifetime helper and relevant unchanged harness/route fixture, owner factory, native task observer/background checker, native UoW release/entry/close implementation, and status entry-failure/acknowledgment paths.

- Native `AsyncUnitOfWork.__aenter__` assigns `_sync = UnitOfWork(...)` only after claiming the owner and lock. The existing thrown constructor prevents that assignment; `_finish_exit` and `_release_terminal_ownership` release the actual wrapper while `_last_outcome` remains `None`. `transaction_outcome` returns that retained field after release. Terminal `aclose` preserves it, so both subsequent fixture unwind and repeated probe checks are supported by native semantics, without a manufactured outcome or new physical UUID.
- The existing owner factory appends the actual database factory result once, and the entry observer retains the same object locally. The unchanged `_real_route` finally awaits native `aclose` over its real adapter/owner lists before selected capture close. No extra recovery or synthetic unwind marker is added.
- The selected close validates body/harness markers, exact record/capture/owner graph, constructor contract, and held roots before adding C and its actual cleanup owner once to initially empty database custody lists. Earlier, incomplete, or unrelated paths delegate saved close unchanged and cannot satisfy the completion gate. C-first registration is passive added custody, not proof that the baseline finalizer would naturally retain C.
- Native observation is installed with empty evidence and selects the exact capture before saved close. The shared runner retains actual finish/manager/barrier tasks and requires the same distinct M with its exact cause, native background graph, sticky coordinator/tracker failure, and error/task order `[C, M]` / `[cleanup.owner, capture.finish_task]`.
- Real database exit occurs after M's catch and must refuse with identical C. The repeated domain/root/failed-close checks preserve constructor restoration, the new wrapper's `None` outcome, inventories, process lease versus turn binding, sealed drain, and errors/tasks through refusal. No second close, reset, reopen, cleanup-success substitution, or native proof fabrication is present.

## Limits and disposition

The assertions are strict and grounded in the inspected native implementation; they still require the planned ROOT execution to qualify actual behavior. No source blocker was found for that execution. The existing genuine manager close failure remains deliberately contained, so this review does not establish production cleanup or home readiness.

Reviewer actions were source reads, read-only hashes, and this report via `apply_patch`. No agent runtime/imports/collection/tests/lint/format, Git writes, network/install, native operation, or deletion was performed.
