# Local console post-auth revalidation — ROOT acceptance

2026-09-23. Accepted as a narrow source/offline repair, uncommitted at unchanged
HEAD f779ee813929fdcf142d4adc681d2704c83f3a09. No installed/home/whole-branch or
first-owner completion is implied.

## Evidence and requirement review

Root read the adopted spec and complete-code plan, self-reviewed all requirements
before dispatch, and verified the source was Git-clean and test absent (0ae506).
Baseline source SHA256 was 52c4c93d6802d0588ee97a547d9018495b63a71598e8b986f847770337076b0d.
Author reported actual RED43fail/33pass, then GREEN76 and covering11. Root fully
read its report, exact two-path source/test diff and evidence addendum (8d7939,
713745). All author handles terminal; runtime ownership returned to ROOT.

The frozen private snapshot preserves every former input and the observation
projection. Invalid initial state never prompts; a denied verifier does not
resample. Successful verifier calls trigger one fresh full sample. Identity,
session and every observed security/GUI/remote flag must match before confirming.
Drift returns final flags unconfirmed; post-sample errors propagate outside the
auth handler. Constructor, native loaders and public exports are unchanged.
The connected backup presence consumer remains bootstrap/action_memory.py:363.
This does not solve its event-loop blocking or guarantee validity after return.

Independent task review is spec COMPLIANT and quality APPROVED, no Critical or
Important findings. Root full read d17310 resolves its execution/test-boundary
cannot-verify item with direct source audit and fresh execution below. One Minor
rollup: inherited third-party LangChainPendingDeprecationWarning, not suppressed.
Whole-development/branch review remains a later full-Phase1 gate, not completed here.

## Fresh ROOT verification

Working directory: this linked worktree. Existing environment only.

- Final exact command: `.venv/bin/python -m pytest -q tests/unit/auth/test_local_console_post_auth.py tests/security/test_local_presence.py -k 'local_console_post_auth or macos_local' --tb=short`.
  ab600b: exit0, 87passed,11deselected,1inheritedwarning in0.36s.
  Full raw terminal saved in local-console-post-auth-root-terminal.json.
- Ruff check on both changed files: e3b54f, exit0, All checks passed.
- Ruff format --check on both changed files: e9fbee, exit0,2files already formatted.
- `env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/services/auth/local_presence.py`: 6c063a,exit0,no issues in1file.
- Scoped git diff --check: d17310,exit0. Source and test final hashes match author.
- All18 previously accepted time/shared/timer/release source hashes remain intact,
  checked with their four manifests at d17310.

Focused unit tests inject every console/native seam. Existing covering tests stub
Security, Quartz, LocalAuthentication, account/process and console subprocess seams;
no actual authentication prompt, installed DB, Keychain, network or robot operation
was exercised. No auth_database fixture is selected, and relevant conftests have no
autouse fixtures. Test successes are source behavior evidence, not installed proof.

## Remaining full objective

Approved first-owner OptionA remains incomplete: installed-account/request-bound
admission, native cancellation/schema qualification, authenticated never-owned
genesis, permanent SQL plus external closure, real first-pair producer/cancellation,
CLI/browser service integration and durable recovery qualification remain required.
Existing canonical credential insertion does NOT yet close initial pairing.
The newly identified live lockout replacement rule is a separate UNADOPTED major
authority proposal. No task/goal completion beyond this repair is claimed.
