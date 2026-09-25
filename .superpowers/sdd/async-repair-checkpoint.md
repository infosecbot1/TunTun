# Async release lifecycle repair — accepted checkpoint

Date: 2026-09-20

Status: **complete and independently accepted, uncommitted**.
Authoritative worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
Branch: feat/live-cloud-production-composition
HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09 (unchanged); index empty.

This closes only the user-approved async repair. The full Phase 1/project goal is
not complete. No deployment, real ceremony, actual release or activation occurred.

## Implemented boundary

- SerialWorker owns one lazy thread, serial admission and shared terminal cleanup.
  drain waits for admitted work despite repeated cancellation, retrieves its
  outcome, then propagates cancellation. Receipt verification retains its Runner
  and factory on that owner thread/loop across sync and async calls.
- AsyncEvidenceVerification lazily owns a fresh child composition and dispatches
  the existing synchronous raw-evidence gate on its worker. Plain borrowed
  VerificationDependencies are rejected. Fresh consent/receipt authority reads,
  candidate bindings and the original gate order remain enforced.
- Composition seals registration and drains groups/verifiers before remaining
  runtimes; factories close before engines. Wrong-loop close cannot claim success.
  Partial engine/factory allocation is registered before later construction can
  fail. Cleanup failures remain observable and owned; unrelated cleanup continues.
- Async approval, assembly and publication use exact owned dependencies and
  read-only receipt verification where appropriate. All CLI scopes drain cleanup.
  Approval/authorization/verified-draft disk writes follow successful cleanup.
  Assembly keeps its candidate private until cleanup succeeds, then promotes it.
  Publication pins the parsed candidate version/commit and compares verified identity.
- Existing direct synchronous evidence/assembly APIs and injected sync/async
  verifier seams remain. No public supplied VerifiedEvidenceSet bypass, expiry
  policy change, successful authority cache or factory-loop reset was introduced.

Small internal lifecycle decisions (partial owner, private CLI staging and the
adjacent verified-draft cleanup scope) were made under the user's authorization.
Major product/physical decisions were not implicitly resolved.

## Test-first and independent review evidence

The diagnostic, RED regressions, fixes and focused GREEN runs are recorded in
async-task-1-report.md, async-task-2-report.md, async-task-3-report.md,
async-mixed-runtime-test-report.md, async-partial-runtime-fix-report.md and
async-assembly-promotion-fix-report.md.

Independent review caught and closed three additional defects: recycled numeric
worker thread identity, unowned partial runtime construction, and assembly
promotion before terminal cleanup. All three v2 task reviews approve their exact
pre-task-baseline packages with no outstanding findings. The fresh final
async-final-integration-review.md likewise approves integration/spec and quality.

Root final evidence: **277 tests passed, one existing dependency warning, 57.67s**.
The20-file matrix includes real private SQLCipher receipt/consent reads, signed
two-child evidence with later revocation, actual wrong-loop shutdown rejection,
partial setup failures and real CLI assembly under held/failed/cancelled cleanup.
Other evidence roles/services remain explicitly disclosed doubles. All28
production/test hashes were stable throughout the final run.

Ruff check, formatting and compilation pass for19 changed Python files.
Strict mypy passes for worker, persisted action verifier and async boundary.
Composition/latency retain3 existing request-object diagnostics; caller-focused
typing retains4 existing diagnostics. No new suppression/install was used.
This is not a whole-project mypy/suite or installed-wheel acceptance claim.
Exact commands, warning, diagnostics and verification hashes are recorded in
async-root-final-verification.md.

## Preservation and frozen repair hashes

101 of103 pre-existing dirty files remain byte-identical. Only the planned
composition and its already-dirty family-action test changed. The current121
dirty/untracked paths all match the prior baseline plus authorized repair files
and plan; no unexpected path was added. git diff --check passes, HEAD unchanged,
index empty. Existing accepted child-trial storage and other prior slices remain
preserved. The accepted family-verifier lifecycle was extended, not replaced.

```
8f7d412630fed5c7a30246f48985c3d603f4fdff61b5a5d9ed2f48413512a067  scripts/release_async.py
59c4a52b8105c3f05e74048b9a3bcfba7945f8fee3ee9c43e8783e68047396e1  scripts/release_action_approval.py
466a553813ceb6d1534b15b49586b6a3a0ce0c5a44849cfbbe00affa6cad6661  tests/unit/test_release_async.py
9237ed18638b4403c69113774b164576379e48154ba2816a30ed3c8251f23fb1  tests/integration/storage/test_release_receipt_async_lifetime.py
4475416917091fe0f57fb751572946eed86f5e0d43dedf1d0b72b4a382e3a9ad  scripts/release_evidence_async.py
d123d249bb0c9b28e1a867b9add099488dd576301e482a07152d0e2ed5cbbc49  scripts/release_ceremony_composition.py
c5d99db8b8611605157431c32b933505db486e2fe07fe4d54886948707affd16  scripts/approve_latency_deviation.py
6070c5af4ecc8c6d05fc6f2f40f0e7145184b36ae00d1ecde3498a4246508c18  tests/integration/storage/test_release_evidence_async_lifetime.py
941a5a662c52cc05d05780df7ef5afdbb36e4840f546729ed60ff06ba38c17a8  tests/acceptance/test_release_ceremony_family_actions.py
1af19cd237b2b859cbaa1cc19f6e425fb040e5eef367cbb46842fd243a930cbd  tests/integration/storage/test_release_mixed_evidence_runtime.py
ca09f4027c4cd27f543f3cd6573d414b68d1f9782642a0952e279280892af4a3  tests/integration/storage/test_async_p1r0_signed_family.py
f273a80d5145d323acab0e6134e524b589ee46cbdde512a5b3dc6b8f1b7397ae  tests/integration/storage/test_release_partial_runtime_lifetime.py
5e1dc1352771d2e656a22a9bc2fbf212ad7b6176a7575d09ffa952a874e79daf  scripts/approve_p1r0.py
d693de54b1f74a2327a2d5c8765cae9dfad605e45cf45d573ecf8276955996e9  scripts/assemble_release.py
27245eb6770c82e3f381b8adcbf692a3916d97c93624a23171fd68e54b122d8a  scripts/release_gate.py
c9e30ba46dafa384bb662518b8a2ce5485f0854b015bd8b8cff40460860258c4  tests/acceptance/test_p1r0_approval.py
472e4b983cf2708d35825062faedaab508c08ce73bab59e1f91a1379b14f8295  tests/acceptance/test_release_async_callers.py
0caf47267ecdbbfa17792b3e56a2695c4bc92c30b07cb536e7f07308f896df99  tests/release/test_candidate_assembly.py
d8e6d92e6e2c4a101ed5815705883ad5c38aecac6bd2f54255e320ed1df528a5  tests/release/test_release_gate.py
```

Exact before copies: /private/tmp/tuntun-async-repair-before.YUrXuj.
Full prior dirty baseline: async-repair-before-hashes.txt.
Do not use git diff HEAD as this slice's baseline; much earlier accepted work is
also intentionally uncommitted.

## Remaining delivery scope

See delivery-remaining-estimate.md. Remaining integrations include concrete
owner reads/installed owner transport, browser/CLI workflows, active-face
matching/personalization, public recovery and release receipt-export entrypoints.
Several public contracts/retention choices are major decisions, not small
implementation choices. Existing owner-read Group1 is a possible next bounded
offline slice; it was not implemented as part of this repair.

Governed model assets, real target/provider/device validation, lifecycle drills,
and owner-attended acceptance remain external gates. The Phase1 acceptance plan
requires two8-hour soaks and a staged owner48h then second-adult48h trial. These
elapsed runs are not underway. No defensible full-delivery date or completion
percentage follows from this code checkpoint.

No staging/commit/push/merge, installs/new environments, network, production
DB/secrets/Keychain/providers, hardware, deployment, publication or activation was
performed. Do not mark the full project goal complete or redo this accepted repair.
