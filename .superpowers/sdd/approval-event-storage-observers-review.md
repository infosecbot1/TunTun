# Event-storage observer proposal review

- **SPEC: PASS**
- **QUALITY: PASS**

No blocking or advisory findings. This is a source-only acceptance of the two exact replacement fences, conditional only on ROOT applying the separately accepted reads helper dependency first. It is not an applied-source or runtime verdict.

## Pins and baseline

- Observer proposal: `9ef00ef0678d684b419a080afe7cf10267c7ff0401583a1d6c50d14085d0645c`
- Current event source at review start: `ea07b15c4bff15ea884be101a485a4ae2be5083cf6aaae2c68b4386cf0b5207a`
- Frozen original `/private/tmp/tuntun-event-storage-opening.4EtHjf/before.py`: `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`
- Reads dependency proposal: `38f622ea1beb5f91b72777c5e30017eddbac61a55b0fda1aac2a41d3c0b68797`
- Accepted production provider: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`
- Custody / canonical support: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` / `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`

Both current target bodies are byte-for-byte identical to the frozen originals. ROOT's concurrent reads-only application does not overlap either observer definition; the proposal baseline is therefore clean.

## Exact three-case preservation

The original matrix remains exactly one async-pair observer case plus two namespace cases, `1 + 2 = 3`. The added indirect `lockout_case` axis is a singleton and does not multiply the matrix; `("action", "memory")` remains in its original order.

Each original/proposed definition has the same six assertions. The async-pair observer also retains exactly one watched `uow.run_sync`, two monkeypatch sites, two thread-identity probes, one listener attach, one listener removal, and one explicit rollback. The clean-format observer retains exactly two `uow.run_sync` references, two monkeypatch sites, two thread-identity probes, and one explicit rollback. The proposal contains exactly two Python fences, the two named definitions, two singleton lockout decorators, two canonical awaits, and two final custody observations.

The first replacement preserves, in order, authenticated pair equality, the one-primitive-call oracle, the complete request/decision/closure opener set, caller-thread opening, nonempty SQL observation, and SELECT-only SQL. The watcher delegates to the exact saved method of the directly owned original. Accepted staging and both committed event writes finish before that original is allocated or watched, so they cannot inflate the one-call oracle.

The SQL listener is correctly moved from the legacy convenience `production.engine` to the actual accepted owner engine `case.custody["engine"]`. It is attached immediately before the repository read and remains through the original `finally`. Cleanup order is unchanged: `event.remove(...)` precedes `await uow.rollback()`. If removal raises, rollback is skipped just as before and `owner_original` receives that primary for its existing exit/close policy; the proposal does not claim stronger cleanup semantics.

The second replacement preserves authenticated request equality, `len(calls) == 1` before the explicit empty-event query, exactly one request opening on the canonical caller thread, the same-original empty-row read, and unconditional rollback. Its full request-envelope and source-scalar comparisons remain after rollback. The accepted sealed helper returns authenticated stored request data after owned release, while the reads dependency's `_accepted_stored_pair_source_scalars` retains the exact `_pair_source_scalars` native callback, unconditional rollback, detached tuple boundary, and transaction/terminal-release proof.

## Capability and scope

Each case creates one full accepted action-memory production inside one canonical worker. Every directly observed reader is allocated with `owner_original(production.factory)`, and `require_owner_observation(case.custody)` closes the case-level custody proof. All observer lists, captured methods, caller IDs, listener state, and watched originals remain local to that canonical exercise.

No new helper, import, factory, engine, facade, authority, owner/lifecycle primitive, observer abstraction, timeout, retry, cleanup rule, or cancellation behavior is introduced. The local `from sqlalchemy import event` is preserved. Application must be limited to the two complete definitions and must occur only after `_accepted_stored_pair_source_scalars` is present.

Review method: shell source reads/hashes and JavaScript-assisted textual comparison/counting only, followed by this Markdown patch. No Python, imports, static checks, native tests, Git operation, or source edit was performed.
