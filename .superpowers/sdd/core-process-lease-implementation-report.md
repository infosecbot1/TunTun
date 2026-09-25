# Acquired process lease implementation handback

2026-09-24. Bounded implementation complete; ROOT acceptance/independent review
remain separate. All five worker runtime sessions are terminal, no live job.
Runtime ownership returns to ROOT. No further worker runtime is authorized.

## Scope and implementation

Only lifecycle.py's CoreProcessLease block/private registration/imports and the
focused lease-identity test additions changed. Implemented adopted plan3f57db56
plus ROOT's GC restore0600/sticky-denial assertion refinement. Mechanical changes:
owned-block wrapping/blank line and explanatory SIM105 suppression retain the
allocation-safe diagnostic try/except instead of constructing a context manager
on the uncertain-native-close path.

Exact successful-acquire originals have registered authority; direct constructors
and shallow copies cannot read or release. Original records/strong custody precede
native open. Unopened failures remove their registration; opened originals remain
retained until positive close. Checks serialize through one RLock. Full metadata
drift denies held authority; genuine dev/inode/type-identical descriptor release
remains possible after path/permission drift without touching replacement paths.
Uncertain release preserves error/stage/native custody and never retries. Known
close clears saved traceback and removes the strong anchor.

## TDD and verification

- ROOT original RED2 a45384: direct unlocked descriptor and copied original
  incorrectly passed held checks. ROOT RED1 527899: copy actually unlocked/closed
  original. Exact original baseline file29676dd4 and all three bodies preserved.
  Raw evidence: core-process-lease-root-baseline-terminal.json. No setup failures
  are counted as RED and no baseline reversion was needed.
- Initial new-source GREEN16 d059e9, compatibility GREEN9 cbbc99.
- Initial static feedback retained raw: Ruff SIM105299115; format74c0dc.
  Scoped mechanical corrections only; initial strict mypy4aece5 passed.
- FINAL exact combined GREEN25: 50e595, 25 passed in0.51s.
- FINAL Ruff exact2: a1ae12, all checks passed.
- FINAL format exact2: fd8373, two files already formatted.
- FINAL strict mypy exact1: 978e6c, no issues; `--strict --no-incremental
  --cache-dir=/dev/null`.

Pytest warnings: existing LangChain pending deprecation and provider_routes
assertion-rewrite warning. Mypy notes unused LocalAuthentication configuration.
No new test failure or behavior deviation occurred.

All runtime commands used existing .venv under bounded180s, with private temporary
filesystem and finite child cleanup. Sessions33600,86775,51833,72943,44802 all exited0.
Initial Ruff/format failures were synchronous exited1 and corrected as recorded.

## Preservation and self-review

Compared source strings before/after: lifecycle prefix is identical after removing
only the four new imports/type import extension; the entire suffix starting with
DataLifecycleStartupReconcilerPort is byte-for-byte identical. The original test
helper and all three baseline bodies are a verbatim retained substring. Beforeimage
file hashes exactly match ROOT60876c17/29676dd4.

Self-review checked exact-instance lookup, one owned descriptor, no acquire path in
require/release, no weak eviction of held/uncertain originals, mutation-free copied
release denial, strong unknown-native retention, primary acquire-error preservation,
successful-close traceback clearing, sticky denial after restored mode, genuine
path-drift release, and unchanged original lifecycle barriers. No broad lifecycle
refactor, new public reset, migration, accepted binding16, Git/dependency or external
action occurred.

## Evidence and limits

- Exact beforeimages: core-process-lease-before/{original repository path}.
- Final task-only diff: core-process-lease-review-diff.patch.
- Verbatim15 worker command/poll/result objects:
  core-process-lease-implementation-terminal.json.
- Final source/test/evidence hashes: core-process-lease-final.sha256.

Final lifecycle SHA25690d6056f0dc81b211fadad3b019da38eddfc10e9268851a3bb5dee6e8f811eb7.
Final test SHA2560c78e4b32fcab2a92c051a65270564ddbbf35876b0c269322170b6cc8d60ed3c.

This proves only supported-API acquired-instance custody. Same-inode descriptor
ABA/out-of-band unlock, arbitrary native manipulation and asynchronous termination
between native return/immediate assignment are not claimed prevented. Shutdown
barrier proof still belongs to original callers. Factory/database qualification,
authenticated persisted operation linkage, restart takeover, target quiesce and
profile-deletion completion remain separate unfinished work.

Skills applied: test-driven-development (including anti-pattern guidance),
subagent-driven-development as ROOT's bounded implementer, and
verification-before-completion. ROOT owns independent review and final acceptance.
