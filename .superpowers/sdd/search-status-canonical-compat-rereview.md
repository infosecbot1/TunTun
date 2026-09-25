# Search Status canonical compatibility — bounded rereview

2026-09-22. Source-only rereview of the prior I1/M1/M2 corrections. No runtime, imports, tests, SQL, Git, network, production-source edits or other artifact edits. Only this report was written. No serializer/capture/replay behavior has been tested by this review.

## Inputs and verdicts

Read the complete corrected compatibility design, SHA-256 `53a0fa477756de1cfca01bb88e7a711cd31a0ba172327ddc599a1396c1073afb`, and final capture brief, SHA-256 `6e907c2b4760e235f2d630c864f5781b52f80225e248f97b4c0e5c473e7dcc7b`. The earlier brief `f9d0322d...` was superseded during review and is not the accepted brief. Read the governing design section 4 and plan Task 1/root selection: design SHA `7547f32fab0db1b6ae796065c60df4f89cd07a3c1135da3f63a777a1124f4754`, initial plan SHA `ca5bb97886e7850371f8b98488575ce715bd70e7673a1fa9e9a1440e96656091`. Finally checked root's bounded Task 6/11 corrections at governing plan SHA `0017afc0969485646875bacbd8233213bf2f5340171bf7e4564a3c2255ab8e4f`.

- **Spec verdict: PASS for the selected bounded design and Task 1A source-only preparation. C0/I0/M0 new findings.** Governing design section 4 now states the canonical omission rule, strict noncanonical rejection and mandatory evidence/schema gates (`search-status-design-draft.md:96`); Task 1 agrees (`search-status-plan-draft.md:67–72,123–136`). No new product/retention/authority decision is introduced.
- **Design-quality verdict: PASS for the corrected capture design/brief. C0/I0/M0 new findings.** Prior I1/M1/M2 are resolved, including the final Task 6 filemap correction. This accepts the prescribed sequence as implementable, not an existing implementation or successful capture. Runtime remains gated on root's review of the concrete completed harness/manifest.

C/I/M mean critical/important/minor. All paths below beginning with a document name are under `.superpowers/sdd/`.

## Resolution of prior findings

**I1 — resolved.** Exact helper, immutable oracle and cohesive integration suite ownership now exists in the design (`search-status-canonical-compat-design.md:146,153–177`) and governing Task 1 (`search-status-plan-draft.md:67`). The final brief identifies root as the sole oracle writer (`search-status-task1-capture-brief.md:23–26`), requires source-only harness/manifest preparation and root review before capture (`:31–33,145–146`), and separately pins the accepted oracle digest after materialization (`:151–157`). There is no unnamed fixture lane or implicit permission to generate a new-model oracle.

The real-service boundary now explicitly includes the actual coordinator, proposal service, validator, crypto/provenance, parameter/binding verification, display crypto, executor/mutation coordinator, accepted approval history and required authenticators (`design:159–161`). Fakes are confined to ports and must enforce exact synthetic context. The brief forbids fake reload, commitment calculation and durable acceptance (`:80–88,96–98`). Frozen original bytes/preimages and actual approval/grant/applicable claim/receipt evidence are owned; null local claim/provider state is distinguished from a genuine external claim (`design:155–161`). Normal tests must tamper/remove durable evidence and observe denial through the real service (`brief:158–163`). These requirements preserve the intended old-evidence proof rather than substituting canned coordinator success.

**M1 — resolved.** The design now specifies a closed commitment-free `SearchPreferenceParameterValues`, one value-first mapping function and a thin draft adapter (`design:109–132`). The mapper computes its commitment before constructing/attesting the draft, so no placeholder commitment or circular construction is needed. The design explicitly requires `services/actions/parameter_binding.py` ownership (`:147`); root's final governing plan now assigns the exact path in Task 6 (`search-status-plan-draft.md:215`) and records the corresponding value-first mapping and independent commitment/replay obligations (`:240`). Task 11 also explicitly preserves old profile/experimental bytes while adding session coverage (`:301`). These are coherent corrections; this rereview does not claim that the future Task 6/11 lanes are released.

**M2 — resolved.** Rejection is now stated as no accepted evidence, lossy bytes, persistent effects or dispatch, with actual exception boundaries recorded rather than assuming `PermissionError` (`design:90,187`). Restage may compute and seal a transient candidate while persisted originals/write counts stay unchanged (`design:185`, `brief:101–103,158–160`). The assertions no longer require changing legitimate generic-runtime behavior.

## Capture/freeze sequence check

The corrected sequence has a concrete dependency order and no write/hash cycle:

1. Create only the owned helper/suite through `apply_patch`; build an exact source/dependency manifest and separately identify producer files. Root reviews the concrete manifest before runtime (`design:165`, `brief:31–33,145–146`).
2. Opt in to the exact pytest capture node using `-s`; require the old source manifest and an absent oracle, including a dangling-symlink check. Construct and independently verify real evidence before emitting one lossless JSON document. Record its exact UTF-8 bytes/final-newline digest outside the document, with untruncated stdout (`design:166,174`, `brief:124–157`). Encryption randomness is frozen in this output rather than assumed reproducible.
3. Root rechecks source hashes and absence, adds the exact emitted JSON through `apply_patch`, and compares the file SHA to the emitted-byte SHA (`design:167`, `brief:151–154`). Neither the helper nor implementer writes or replaces the oracle.
4. Pin the accepted digest as a separately recorded loader-only edit; reopen the actual frozen file under unchanged source. The captured manifest identifies historical source; later ordinary tests must not insist current contracts still have old hashes (`design:168`, `brief:105–110,155–163`). The historical producer hash remains distinct from the updated loader hash.
5. Root freezes the successful baseline and reviews it before any contract edit (`design:169`, `brief:179–181`). A setup failure, truncated output, hash mismatch or existing target is a stop/correction condition, never feature RED or permission to reseal.

This order is executable using the named future harness and available tool interfaces. The code snippet is a behavioral skeleton: its implementation still must supply the full required source/producer manifest, exact emitted-byte digest and ordinary frozen-loader node. Source-only review cannot certify a helper that has not yet been implemented, the completeness of its future transitive manifest, or runtime composition.

Read-only checks during this rereview confirmed `packages/contracts/src/tuntun_contracts/actions.py` still had SHA `192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f`. All three new helper/suite/oracle paths were absent, including symlinks, at that check. These are point-in-time observations, not a substitute for the prescribed boundary checks.

## Remaining proof obligations

No new concrete blocker was found. Before capture runtime, root must inspect the implemented harness, exact manifest and fake-boundary map. Before contract edits, the actual capture must finish, frozen-file reopen and real stage/redisplay/receipt replay must pass, and original authenticated values/write counts must remain invariant. After contract edits, direct/nested malformed-object rejection, canonical byte preservation, strict noncanonical/integrity denial, and closed validation/serialization schemas remain mandatory Task 1 gates. Fresh session commitment/intent and live authority checks remain Task 6 gates. Neither this rereview nor an eventual old-source baseline proves the new serializer correct or delivers complete Search Status.
