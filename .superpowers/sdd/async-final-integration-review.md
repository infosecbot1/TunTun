# Async release lifecycle repair — final integrated review

Date: 2026-09-20

## Verdict and scope

**Integration/spec: approved. Code quality: approved for this bounded repair.** No outstanding Critical, Important, or Minor findings were identified. This is not approval to release, publish, deploy, or declare full production readiness.

Applied the requesting-code-review skill as the independent integration reviewer. Read the repair plan, all three task reports, Task 1 v2 approval, Task 2/3 v1 findings and repair reports, supplemental mixed-runtime report, and the completed Task 2/3 v2 approvals. Reviewed the production changes in the exact `async-task-1-review-v2.diff`, `async-task-2-review-v2.diff`, and `async-task-3-review-v2.diff`, with current source and selected integration/regression tests to trace cross-task contracts. These snapshots compare against the exact pre-task working tree at unchanged HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`; this review did not use `git diff HEAD` to attribute pre-existing dirty work.

## Integration assessment

- **Raw evidence remains the authority boundary.** `scripts/approve_p1r0.py:186` awaits the raw gate before creating the request or invoking owner approval. Assembly and publication defaults resolve the async helper at `scripts/assemble_release.py:404` and `scripts/release_gate.py:581`. The helper at `scripts/release_evidence_async.py:110` requires the exact owned group; its worker calls the existing synchronous raw gate with the original evidence arguments. No public supplied `VerifiedEvidenceSet` shortcut was introduced. Existing injected sync/async verifier seams remain available.
- **Ownership connects correctly across tasks.** `scripts/release_ceremony_composition.py:868` registers a lazy group whose builder constructs a fresh child composition on its worker. The child owns the evidence graph. The persisted action receipt verifier has its own worker (`scripts/release_action_approval.py:161`), so both sync and async facades retain its Runner on one thread and loop. Consent and latency verification remain serialized by the enclosing evidence worker. The signed-family and mixed-receipt tests check repeat reads, later authority mutation, and actual owner-loop shutdown without a successful-authority cache.
- **Cancellation drains before the next authority step.** `scripts/release_async.py:12` retains, shields, and retrieves the admitted operation's terminal result before propagating cancellation, including repeated cancellation and late operation failure. Worker close seals admission and schedules one finalizer behind admitted work. Caller snapshot/descriptor lifetimes enclose awaited verification in `scripts/assemble_release.py:570` and `scripts/release_gate.py:210`. Thus the default helper cannot return cancellation while still reading those inputs.
- **Cleanup remains ordered and truthful.** Composition async close (`scripts/release_ceremony_composition.py:463`) retains one close task, drains groups and verifiers, then attempts remaining runtimes on the caller loop. Runtime cleanup at line 186 checks factory closure before engine disposal; wrong-loop errors propagate. The partial owner at line 148 is registered before subsequent construction can fail (line 1158), and receives the factory immediately after acquisition (line 1164). The original construction error remains retained. Production action-flow cleanup at line 1438 executes on the action loop, preserving synchronous family-review and async P1R0 consumers. Cleanup failures remain observable and do not skip unrelated owned resources.
- **Final outputs and candidate identity remain correctly gated.** Approval writes after its async scope returns (`scripts/approve_p1r0.py:363`). Assembly keeps the completed candidate private through `drain(context.close())` at `scripts/assemble_release.py:890`, then promotes at line 893. Publication parses the candidate identity at `scripts/release_gate.py:761`, binds both owned verifier factories to it, and rejects a changed verified identity at line 802 before signing. Its authorization and verified-draft output writes follow successful drained scope completion. Operation errors remain primary when cleanup also fails.

## Findings

### Critical

None.

### Important

None outstanding. The retired-thread identity, partial-runtime ownership, and premature assembly-output findings are resolved in the reviewed source and covered by targeted regressions.

### Minor

None identified that warrants expanding the repair.

## Evidence and limits

The root supplied the final frozen-source results: 20-file combined matrix **277 passed, 1 existing LangChain pending-deprecation warning in 57.67 seconds**; all 28 tracked production/test hashes unchanged across execution; Ruff check and formatting over 19 changed files passed; compilation passed. Strict mypy passed for the worker, action receipt verifier, and async group. Correct-source-path composition/latency typing retains exactly three baseline object-attribute diagnostics at composition lines 1580, 1582, and 1583. Focused caller typing retains the same four pre-existing diagnostics. Root also reports unchanged HEAD, empty index, and successful diff whitespace validation. These are attributed execution results, not suites rerun by this reviewer.

Independently checked the current SHA-256 values of composition, assembly, partial-runtime tests, real-assembly tests, and async caller tests; all five match the frozen repair reports. No remaining integration uncertainty required a new synthetic diagnostic. The independent task v2 reviews also approve their bounded packages.

The tests include private real SQLCipher receipt/consent reads, signed family evidence, and actual assembly orchestration, with unrelated services and evidence roles explicitly doubled. They establish the reviewed ownership, cancellation, binding, and output boundaries; they do not establish a complete production ceremony, whole-project correctness, or deployment readiness. Existing typing limitations remain disclosed, not suppressed.

This report is the only review write. No source/test edits, suite reruns, installations, network access, real-system/secret/Keychain/provider/hardware access, git mutations, or release operations occurred during this review.
