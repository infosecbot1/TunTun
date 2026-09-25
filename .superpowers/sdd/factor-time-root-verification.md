# Recovery factor time — ROOT verification, 2026-09-24

Status: temporal prerequisite implemented and verified. Task4/Phase1/project
remain incomplete. This does not implement the actual run factor recorder,
reservation/candidate producer, ordinary replacement login/DPoP qualification,
family gates, public exposure or home play.

## Implementation

The exact credential.owner_lockout.replace action samples one actual writer
timestamp for genuine PIN, presence and recovery-code consumption, recovery
challenge/grant issuance and both recovery audits. Private timestamp-taking
helpers retain the original validation and write logic. Public consumers still
sample their own clocks; ordinary RecoveryService retains public delegates and
post-presence issuance (including its existing +9second contract).

After all factor/audit awaits, recovery reads the actual consumed PIN row's
expiry using context.consumed_at, samples fresh time, rejects clock regression
and expired PIN/presence/recovery grant, then commits once. Local presence also
rejects consumption before its signed issuance. Existing evidence V1 equality
is unchanged; no schema, public time parameter or global clock mutation.

The accepted lockout fixture has an early factor_inputs yield with genuine
PIN grant, signed presence and code inputs, before recovery consumption.
Reservation/candidate production remains synthetic fixture construction.
No fixture repair of the production factor recorder is claimed.

## Behavioral evidence

| Selection | Terminal output | Result |
| --- | --- | --- |
| Initial advancing-clock / +61s / -1s before temporal fix | dec0ad | 3 intended failures |
| Advancing-clock / +61s / -1s with fix | 1d52b8 | 3 passed,2 deselected |
| Ordinary +9s and final PIN +121s controls | 076c3f | 2 passed,3 deselected |
| Public presence pre-issuance without new guard | aaf8b5 | 1 intended missing-denial failure |
| Same real presence case with guard | a56772 | 1 passed |
| Existing replacement / later grant / historical replay | c3d83e | 3 passed |
| Async presence, console, lockout records/links, dependency contract | 04b2cd | 139 passed |

Six new native cases plus three existing connected controls pass across bounded
groups, not one full-suite run. The initial three-case RED preceded production;
the PIN and ordinary controls were added later and have no separate RED claim.
The not-yet-valid guard was explicitly removed for its genuine RED and restored;
final production behavior is the same as in earlier five-case and unit GREENs.

The advancing clock checks six actual stored timestamps plus both recovery audit
times against grant issuance. Late shifts happen after the genuine last audit
append. Full application snapshots prove rollback without durable factor/audit
effects. Presence pre-issuance uses the real signature verifier/public consumer,
one-microsecond regression, actual original rollback and full snapshot equality.
No manufactured factor result, fake audit append, direct resource cleanup or
quarantine bypass was used.

Native runs report the two known warnings (LangChain pending deprecation and
already-imported support pytest rewrite); unit run reports the former only.
No setup/teardown failure or timeout occurred in these final selected runs.
All ROOT runtime handles for this component are terminal. Scratch is retained.

## Static/review evidence

Strict mypy0b444b:3 production files clean.
Ruff7bbea2:5 touched Python files clean.
Format778fc4:5 files already formatted; preceding formattingbe8d94 unchanged.
Read-only diff/shasum/diskf1b958 clean; exact hashes in factor-time-final-pins.json.
An initial Ruff long SQL literal was wrapped before these final checks.

Source-only independent review found no important defect and confirmed dedicated
versus ordinary behavior, actual PIN expiry read and final after-audit freshness.
Its optional not-yet-valid coverage suggestion was implemented and RED/GREEN
verified above. The same reviewer then checked the actual final test and found
no custody/oracle blocker. ROOT alone edited Python and ran tests/statics; agents only
reviewed source or prepared Markdown proposals.

Exact commands and terminal results: factor_time_*-launch/result.json.
Existing producer-epoch evidence remains historical; local_presence.py's prior
source pin is superseded by this component's final pin. No assertion that the
whole dirty branch or unqualified older native fixture modules were tested.

## Continuation

Next: same-UoW factor recorder from
owner-lockout-factor-recorder-source-proposal.md; exact actual draft IDs, frozen
run/binding/epoch validation, candidate_verified/2 to factors_consumed/3 CAS,
unchanged prior-authority snapshot and genuine factor rows. Scope lease must
retain actual originals through positive terminal release. Recorder/audit awaits
must precede the final freshness check; add run/candidate deadline validation
without weakening this temporal fence.

Parallel reservation/candidate and qualification source proposals are not
implementation or runtime evidence. ROOT has now read all593reservationproposal
lines as well as the recorder proposal and qualification map. Owner/Edge installed-composition
decision remains unanswered. Native-cleanup frontier and earlier byte-capacity
intermittent caveat are unchanged.

Preserved constraints: no Git writes/install/network/installed DB or credentials/
native authentication/listeners/VPN/robot/manual cleanup. Existing venv,180second
process-group bound,512MiB prelaunch guard,max2 runtime groups, unique private
scratch and no bytecode/pytest caches. Latest diskf1b958~2.7GiB available.
Source-only307line recorder repository/port complete-code proposal is now saved
as owner-lockout-factor-recorder-repository-proposal.md and fully ROOT-read.
It is implementation input, not implemented or runtime-qualified code. All agents
for this component are terminal. Active goal has meaningful progress, is not
blocked and is not complete.
