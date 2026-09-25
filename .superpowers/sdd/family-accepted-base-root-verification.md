# Accepted non-family identity base — ROOT verification

2026-09-25. Applied explicit identity_base fixture view inside the existing
issued_install/lockout_case custody lifetime and migrated exactly one existing
eight-purpose child-consent test. No production code changed.

The opt-in branch selects before any original/action registration, retains the
full real identity container and exact services/keys/clock/budget/authority/layout/
factory/custody, inserts the existing SYNTHETIC canonical credential fixture
through the real repository, and uses real ownership reconciliation to establish
the enrolled fence. That is not a WebAuthn enrollment ceremony or recovery
qualification. No recovery run/login/DPoP/qualification or old action setup runs
on this branch; it keeps zero run/qualification rows.

The migrated test seeds one pre-existing child and retains its original synthetic
direct consent AuthContext inputs. It exercises real consent signing/persistence,
not fresh passkey issuance or ProfileService.create. All eight original purposes
and ordered current pointers are preserved; owner ID/generation remain unchanged.
An always-raise family-guard probe observes zero calls. Normal consent writes need
not acquire family recovery qualification. Existing shared fixture finally alone
owns factory/engine cleanup; no new native lifetime or manual cleanup was added.

| Check | Terminal chunk | Result |
| --- | --- | --- |
| Test-first unsupported base selection | 592328 | Expected old phase assertion; exit1 |
| Initial migrated consent test | b5c0a1 | 1 passed,2.09s |
| Initial Ruff | 7c2143 | Import-order-only finding |
| Format after explicit import fix | 01186a | 1 formatted,1 unchanged |
| Final migrated test + existing builder/profile controls | ca129e | 3 passed,24.39s |
| Final Ruff | cfbafd | 2 files clean |
| Final format | 5dd207 | 2 files formatted |
| Final pins/whitespace check | 6b4a4c | 2 hashes;git diff --check clean |

Final3 are one newly migrated test plus2 controls already included in the preceding
380-case activation evidence. Do not add380+3. Combined distinct coverage is381
across the two slices, not an all-final-bytes/full-suite claim. The initial one
overlaps the final migrated test. Final3 ran after formatting/import ordering.
No new mypy claim: this slice changes tests only; prior4 production pins/statics
are unchanged.

Complete independent proposal review4b490c and applied review025c0d found no
blocking source/API issue. ROOT read both. The review checks exact target additions,
default ordering and common cleanup, not a whole-repository baseline (these test
files are untracked). Source body matches the proposal; ROOT retains the original
consent module text in the current functions store for bounded preservation checks.

family-accepted-base-final-pins.json supersedes the overlapping
tests/owner_lockout_support.py hash in family-writers-final-pins.json. Other18
activation hashes are unchanged. Earlier writer reports remain historical evidence.

Fresh inventory783e21:62full-builder calls across27files including the accepted
fixture =>61remaining full-builder calls, plus1services-only caller. In-memory
family-positive migration is additional. The two other full-builder calls in
test_child_trial_consent.py still need migration; this file's full native suite
was NOT run or claimed green. Next reuse this accepted nonfamily base for suitable
consent/persona consumers. Pre-composition negative tests, production action-memory,
qualified family positives and reopen/crash tests remain distinct adaptations.

All ROOT handles terminal:2151,63234,8734; prior activation handles already terminal.
Commands/results:family_base_*-launch/result.json. Existing venv and ROOT-only
runtime;180s process-group bound,512MiB floor,max2 groups,native alone; same unique
/private/tmp/tuntun-family-writers.XKBC08 scratch,no bytecode/pytest cache.
Existing LangChain/fixture-import warning classes remain. Latest prior disk check
1bf217:14GiBfree. No Git writes/install/network/listeners/installedDB/credentials/
native authentication/VPN/robot/manual cleanup/quarantine clear.
Full goal ACTIVE; concrete verified progress, not full Phase1 or home-play readiness.
