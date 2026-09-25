# Bound-lease current scope — independent evidence review

2026-09-24. Source/evidence-only review of `current-scope-root-verification.md`,
all adjacent `current_scope_*-launch.json` and `current_scope_*-result.json`, and
`current-scope-final-pins.json`. Also read the cited frozen-plan provenance passages
at `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md:2011` and `:2928`.
Read-only shell inspection and SHA-256 calculation were used. No Python, imports,
tests, native runtime, network, Git, or installed-system operations were performed.
Only this Markdown report was written; saved ROOT runs were not independently replayed.

## Verdict

No concrete evidence contradiction or remaining blocker found. Counts, terminal
outcomes, correction lineage, format successors, source pins, and stated component
boundaries agree with the inspected records. No new matrix or runtime rerun is
requested by this review.

## Terminal records and counting

All eight saved launch records have a corresponding terminal result with an exit
code. Launch handles alone are not used as success evidence.

| Check | Launch session | Terminal chunk | Recorded outcome |
| --- | --- | --- | --- |
| Missing-method RED | 74379 | f7ab9e | Exit 1; missing lease method in test body |
| Initial native module | 42338 | a152c8 | Exit 1; 7 passed, 1 arrangement failure |
| Initial strict mypy | 99382 | cfd6bd | Exit 0; 3 production files clean |
| Corrected complete native module | 57195 | 056fd1 | Exit 0; 8 passed, 66.23s |
| Existing closed-scope controls | 87639 | 049f62 | Exit 0; 15 passed, 112.25s |
| Existing qualification reader | 59907 | c23215 | Exit 0; 5 passed, 53.89s |
| Auth/security/dependency regression | 70718 | 9cddc9 | Exit 0; 335 passed, 4.75s |
| Final strict mypy | 87339 | ea6407 | Exit 0; 3 production files clean |

The distinct passing count is **8 + 15 + 5 + 335 = 363**. The inherited native
subtotal is 20. The initial seven passing cases overlap the corrected module and
are correctly excluded. Saved commands name the intended disjoint test modules
and include the existing venv, 180-second process-group bound, 512 MiB space check,
disabled bytecode, disabled pytest cache, and separate pytest/mypy scratch paths.
No saved terminal result reports a timeout or native cleanup failure.

## Failure and successor lineage

The RED trace reaches `_read_scope_readonly` after fixture setup and fails at
`lease.require_current_scope_in_uow` because `_ClosedEnrollmentLease` lacks that
method. It is the expected missing-method boundary, not a fixture setup failure.

The initial module's `a152c8` failure is retained explicitly. Its trace identifies
the attempted SQL closure `UPDATE` rejected by `installation_ownership_transition`
during test arrangement, before discovery. The ROOT report correctly distinguishes
that error from production behavior and does not describe the run as green. The
corrected test's actual external-fence mutation, unchanged SQL image, specific
reader rejection, and trigger-preserving correction were reviewed in the appended
superseding note in `owner-lockout-current-scope-applied-review.md`. The corrected
entire module succeeds in `056fd1`; that does not retroactively change `a152c8`.

Initial Ruff (`3326d7`, exit 1) identifies one 101-character test line. Initial format
check (`433f71`, exit 1) lists two wrapping-only edits in the new test module.
Formatter `e038fb` exits 0 and reports one file reformatted, three unchanged. Final
Ruff `54f50d` exits 0 for all four files; final format `ff04fd` exits 0 with four
files already formatted. Final mypy `ea6407` exits 0 for all three production files.
The report explicitly places behavioral runs before this test-only formatting and
makes no claim that all behavior ran on the final formatted test bytes.

Read-only hashes of the current ports, repository, lease implementation, and test
module match all four entries in `current-scope-final-pins.json` exactly:
`403a2352...2d7ac19`, `ef007893...2818610`, `6906bff5...7a803e5`, and
`56744df5...bf8d485`. These pins establish the actual workspace contents; the report
correctly does not substitute a clean tracked diff for untracked source evidence.

## Component and provenance boundaries

The report claims current-scope discovery and its internal composed read only.
It explicitly leaves both family writers, shared production custody, onboarding,
public recovery, installed qualification, and home play unfinished. It also states
that the reused test helper binds after entry and therefore does not prove future
production binding/retention before entry. That limitation matches the inspected
test helper and the applied-source review.

The trusted-composition clarification matches the frozen plan: installed composition
fixes `installed_intact`; isolated fixture composition fixes `offline_fixture` under
its own target/trust root. These are constructor choices, not request or persisted
payload choices. Reusing the real guard/authority/readers for isolated acceptance
does not create an allow double or promote fixture provenance to an attended
installation. Accordingly, a blanket installed-only condition in the reusable
guard is not required by those passages; the installed builder must enforce its
fixed installed authority. Earlier review wording about a production guard's
installed branch should be read at that composition boundary.

The report also correctly preserves the adopted distinction between trusted
already-owned non-onboarding scope, where null setup request is permitted, and
onboarding, where genuine setup/attended evidence remains additionally required.
It does not serialize already-owned work behind the missing onboarding producer
or claim full family completion from this read slice.
