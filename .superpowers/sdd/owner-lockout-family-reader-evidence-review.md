# Current recovery qualification reader — independent evidence review

2026-09-24. Reviewed `family-reader-root-verification.md`, every adjacent
`family_reader_*-launch.json` and `family_reader_*-result.json`, and
`family-reader-final-pins.json`. Read the adopted provenance requirements at
`owner-lockout-persistence-design.md:191` and `:521`. This review used read-only shell
inspection and SHA-256 calculation; it did not run Python, imports, tests, static
analysis, native application runtime, network operations, or Git writes. Only this
Markdown report was written.

## Finding

No concrete contradictions or blocking evidence findings. The ROOT report's
counts, terminal outcomes, intentional RED, format successors, and distinction
between the internal reader and the unfinished full family workflow agree with
the inspected records. No new test matrix or runtime rerun is requested.

## Counts and terminal evidence

All eight saved launch records have a corresponding saved terminal result with an
exit code. None of the reported passes relies only on a launch/session handle.

| Saved check | Launch session | Terminal chunk | Terminal result |
| --- | --- | --- | --- |
| Missing-reader RED | 41578 | 272dea | Exit 1; expected missing-method AttributeError |
| Initial three reader cases | 90692 | 224382 | Exit 0; 3 passed in 43.39s |
| Initial strict mypy | 12702 | e196c0 | Exit 0; 2 source files clean |
| Five reader cases | 95478 | e773e8 | Exit 0; 5 passed in 85.40s |
| Auth units | 60467 | d7a62e | Exit 0; 292 passed |
| Security/dependency contract | 54704 | 8a075f | Exit 0; 43 passed |
| Inherited DPoP module | 73835 | 3e61e8 | Exit 0; 3 passed in 43.71s |
| Final strict mypy | 5916 | 7cc59c | Exit 0; 2 source files clean |

The nonoverlapping reported test count is 5 + 3 + 292 + 43 = **343**. The grouped
unit/security/contract subtotal is 335. The initial three reader passes overlap
the final five and are correctly excluded from that total. The launch commands
identify the intended modules, existing venv, 180-second child-process-group bound,
512 MiB free-space check, disabled bytecode, disabled pytest cache, and distinct
pytest/mypy scratch directories. The saved terminal results contain no timeout or
cleanup failure. This is inspection of ROOT's saved results, not independent replay.

## RED and formatting lineage

`family_reader_red-result.json` records the failure in
`test_current_qualification_reader_denies_genuine_login_before_dpop`, after its
producer setup and at the `_read_current_readonly` method call. The concrete
exception is that `SqlOwnerLockoutRepository` lacks
`require_current_qualification_in_uow`; it is not a fixture setup failure or a
generic denied-authentication result. This agrees with the previously inspected
test source and the reported test-first boundary.

The initial Ruff check (`8ffca9`) passed. The initial format check (`735015`, exit 1)
prints only line wrapping/parentheses changes in the repository and test module.
The formatter successor (`d7e951`, exit 0) reports two files reformatted and one
unchanged. Final Ruff (`1b9f64`) and final format (`5e264f`) both exit 0 for all three
files; final strict mypy is terminal and clean for both production files. The report
explicitly says the five reader cases and 335 regression cases preceded formatting,
and that inherited DPoP and final static checks followed it. It makes no unsupported
claim that every test ran on the final formatted bytes.

Read-only SHA-256 calculation of the current three files matches every entry in
`family-reader-final-pins.json` exactly: ports `112827e7...4c2e4cd`, repository
`99197ca3...ceda7c`, and tests `973665ea...126c80`. Thus the recorded final pins still
identify the workspace source reviewed at this handoff.

## Already-owned installation and onboarding scope

`family-reader-root-verification.md:81` explicitly corrects the earlier blanket
dependency wording. This correction is supported by the adopted design:
`owner-lockout-persistence-design.md:191` allows a null original setup request for
trusted already-owned non-onboarding scope, while `:521` demands the additional
real setup request/closure and attended provenance **for onboarding**.

Accordingly, the missing onboarding producer does not block proceeding with the
already-owned `installed_intact` family guard and its required authenticated scope,
physical installation custody, fresh family action authorization, and both actual
writer integrations. The ROOT report states this directly and does not imply a
blanket onboarding dependency for existing installations. Offline fixture evidence
still cannot become a production allow, and this internal reader's verification
does not establish installed family wiring or attended onboarding completion.

The report also keeps public recovery, exposure choice, commissioning, and home play
unfinished and the full goal active. The prior source review's mention of a separate
onboarding provenance requirement must be read with this narrower distinction; it
does not postpone the authorized already-owned guard work.
