# Installation-owned mutation custody — ROOT verification

2026-09-25. Implemented shared pre-entry custody and task-bound lease borrowing.
The scope acquires ownership and binds its exact original before native entry,
revokes borrowing before cleanup, preserves primary exceptions, and refuses normal
completion for unknown outcomes. A pending lifetime strongly retains original,
factory and lease if cleanup or retention callbacks fail. Scope entry performs
no family qualification check, and the scope never commits or creates an observer.

Finite checks: **387 distinct passes** =10 new native (3 initial,6 boundaries,
1 isolated terminal)+11 protocol-only+13 inherited native+353 existing regression.
Protocol-only doubles establish control flow, never native/authorization success.
The terminal child intentionally exits with held resources: cleanup_complete=false,
unknown commit outcome, three same-task close attempts, exact factory/lease/native
quarantine retained and genuine fixture finalizer refusing disposal/unlink.
That pass is retention evidence, not successful cleanup.

| Check | Terminal chunk | Result |
| --- | --- | --- |
| Missing module RED | 7cdca8 | Expected missing component after real fixture |
| Initial native lifecycle and genuine qualification borrowing | 095036 | 3 passed |
| Native boundary/cancellation/unknown-outcome | 61804e | 6 passed,48.64s |
| Protocol-only failures | 48a0b5 | 11 passed,0.18s |
| Isolated native exhausted-close retention | 77a0cc | 1 passed,9.71s |
| Existing scope/qualification | d7b05e | 13 passed,126.65s |
| Existing mutation/auth/security/contracts | 5c0217 | 353 passed,4.88s |
| Strict mypy final | 668267 | 2 production files clean |
| Ruff final | 97ceec | 7 files clean |
| Format final | e45d33 | 7 files formatted |
| Source hashes | ab9667 | 7 hashes in family-custody-final-pins.json |
| Tracked diff check | dbd6de | Clean; source hashes also cover untracked files |

Commands/results are adjacent family_custody_*-launch/result.json. All custody
handles terminal, including49007/58403/89291/11950/50372/44861. Existing venv only,
ROOT-only Python,180s process-group limit,512MiB floor,max2 groups; isolated terminal
probe ran alone. Unique scratch/private/tmp/tuntun-family-custody.Vlmf7o,
no bytecode/pytest cache. Existing warning classes unchanged. Disk13–14GiB.

Format check4ba0df found three function-signature wraps in two production files;
ROOT changed only those wraps after new behavioral tests and before final static
checks. Inherited native controls straddled those whitespace-only changes.
No all-final-bytes/full-suite claim. Initial Ruff265786 also passed.
Proposal/applied/boundary reviews found no concrete blockers; ROOT fully read
the complete boundary review1d504d. ROOT alone applied all Python.

Family guard, BOTH actual writers, exact shared composition and fresh genuine action
grants remain next. Custody component success is not Phase1 or home-play completion.
Guard proposal dc2411 and review38c3f0 fully read; guard test-first work now underway.
Trusted installed/offline provenance remains constructor-fixed with real readers;
no fixture promotion, hardcoded reusable installed-only gate or optional allow.
Onboarding needs separate setup evidence; existing non-onboarding does not.

No Git writes, installs, network/listeners, installed DB/credentials, native auth,
VPN/robot changes, manual cleanup or quarantine clearing. Full goal ACTIVE.
