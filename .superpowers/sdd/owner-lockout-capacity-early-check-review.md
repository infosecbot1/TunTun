# Early capacity check: narrow actual-source review

## Verdict

Accept repository `44b73b0c0fc51622fb8567dc46f791d4bdc989c4ad7ae9c75fd78c110a93f75b` for this bounded correction. No actionable P1/P2 finding. This is source acceptance only, not a claim that the pending same-bound run passes or that the exact timeout stage was measured.

## Exact delta and semantics

The only change from inspected repository `95dd41d9898f753acbc69dcd4a3d9be6540fb3aa1133b24a7ab60f513584bfce` is six added lines at `owner_lockout_repositories.py:1062–1067`: four explanatory comment lines and the `len(packed) + 6 > 4096` rejection with `owner_lockout_retirement_capacity_exceeded`. A read-only inverse (`sed '1062,1067d'` piped to SHA-256) reproduces that prior full-file hash exactly.

- The check follows scope/type/generation validation, actual current-owner projection, exact epoch check and the complete real `_select_prior_in_tx` operation. It neither substitutes raw counts for authenticated successful state nor truncates member selection.
- Existing selector scope/link checks and its distinct >4,096 `owner_lockout_member_limit_exceeded` refusal remain unchanged and precede this new check.
- An admitted count still traverses every original member parse/commitment, sorted snapshot validation, preserved-state commitment and final `require_retirement_capacity(snapshot)`. In particular, the existing 2,048-member byte-capacity case is not bypassed.
- For 4,091–4,096 selected members, six required run-artifact slots cannot fit. Earlier failure removes unnecessary member commitments without enabling any formerly rejected acceptance or performing effects. As already documented, malformed over-capacity data can now fail for capacity before later member-projection/preserved-state errors; this is fail-closed acceptance equivalence, not identical error precedence for every invalid input.
- No SQL, original/task ownership, cleanup, timeout, tests, records model or shared capacity helper changed in this delta.

## Evidence limits

Read the isolated pre-correction result `owner-lockout-capacity-isolated-result1.json` (SHA-256 `17a587456fed5315f3f738e57dd226c85cf20e5080da35c12bd0f79805583939`): the same six-artifact-slots selector again hit the existing canonical wait; result was one failure, ten deselections, two warnings, 22.86 seconds total. This establishes isolated reproduction, not a timed inner-stage attribution. The post-correction run remains ROOT-owned and pending at review time.

Unchanged test hash: `191fc3521c41c486ff89a93876a44efe5bd638b4b6ece78992342ace5186b0a3`. Unchanged records hash: `ceb067e35ddc56a023995a3be467f77a59b6864f8c7d9bb8b788c7971954595a`.

Only this Markdown review is authored. No Python/source/test edits, imports, runtime, Git or network operations; no added selector, matrix or timeout widening.
