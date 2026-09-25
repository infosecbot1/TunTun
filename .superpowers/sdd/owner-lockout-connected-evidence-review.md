# Owner-lockout connected evidence accounting review

Read-only source/evidence inspection, 2026-09-24. This reviewer ran no Python, imports, repository runtime, tests, lint, Git commands, network, or installed operations. ROOT owns execution. The conclusions below concern saved evidence and selector coverage, not independently rerun behavior.

## Coverage disposition

No omitted or double-counted authored case found in the updated connected report. The launch selectors and terminal outputs support **83 distinct cases with passing results across separate bounded groups**, not one all-green full-suite execution and not proof that an intermittent timeout is fixed.

| Module | Source-derived cases | Non-overlapping terminal accounting |
| --- | ---: | --- |
| `test_owner_lockout_transaction.py` | 53 | guard single 1; guards A 4; guards B 4; base effects 8; child 1; history 6; races 5; canonical consumers/claims 6; prepared history/readback 5; preservation A/B/C/D 3+3+3+4 |
| `test_owner_lockout_record_boundaries.py` | 11 | initial 4 successful cases; corrected count 1; byte-capacity 1; remaining boundaries 5 |
| `test_owner_lockout_terminal_readback.py` | 4 | one held-close case, two entered-readback failures, one pre-commit rollback/retry |
| `test_owner_lockout_closed_scope.py` | 15 | eleven named rejection variants in disjoint 6+5 selections, plus four identity/positive cases |

The transaction preservation source has eleven `_RETIREMENT_FAMILIES` plus `receipt_insert`, and a separate positive preservation test: thirteen cases in total. A selects the positive plus `action_proposals`/`auth_credentials`; B selects `admin_sessions`/`authentication_challenges`/`authentication_grants`; C selects `lan_admin_sessions`/`local_presence_receipts`/`loopback_session_proofs`; D selects `prepared_mutations`/`webauthn_challenges`/`webauthn_credentials`/`receipt_insert`. All are distinct.

The record source has three loader damages, three capacity parameters, two epoch limits, one cross-household case and two version-overflow fixtures. The initial module run stopped at `six-artifact-slots` after the first four passes; its earlier failure is not counted as a pass. `dfeb22` supplies the count case, `827a08` plus terminal exit `ee4673` supplies the byte case, and `80c186` supplies the final five. The later byte confirmation `baf9dd` is another observation of the same case and must not increase eleven or eighty-three.

The final transaction additions are supported by `cbed60` (3 passed, exit 0) and `2c77f6` (4 passed, exit 0). Each other counted group has its corresponding terminal exit 0, except the initial record module run whose four passes occur within exit 1 and are accurately labeled as such. The 161 affected action units come from `b95067` and remain separate from the 83 native connected cases; the earlier 157 passes in `0f9dfe` are not additional distinct cases.

## Evidence precision

The report correctly retains the byte failure `5ffde5` and states that its cause/fix is not established. The second isolated confirmation `baf9dd` reports 1 passed, 10 deselected, exit 0, 19.71 seconds; it supports another pass under the existing bound, not resolution of the earlier intermittent failure. The isolated pre-correction count failure `06dc38` is also retained separately from the corrected pass.

One minor report wording overclaim was found and corrected by ROOT during this review: the JSON files were said to retain “all output chunks,” but `owner-lockout-byte-capacity-result1.json` contains a condensed failure summary and points to full tool output in the task. The final inspected report now says “available output chunks” and explicitly identifies that exception. The summary does not invalidate the independently retained passing outputs. `owner-lockout-terminal-result2.json` contains the intermediate `8406ba` chunk and parses correctly on the final read.

ROOT reported subsequent import-order-only edits in the terminal/readback and closed-scope modules, with fresh collection/static evidence pending or in progress. Those successors should be distinguished from the runtime source snapshots; this review does not turn prior runtime outputs into a fresh execution after those edits. Likewise, no commit range is asserted for this dirty work.

No coverage/accounting P1 or P2 finding. This bounded assessment does not accept public producers, normal-login qualification, installed commissioning, owner/Edge composition or the broader goal as complete.
