# Durable subject linkage baseline — genuine behavioral RED observed

## Latest verified checkpoint

After a fresh storage recovery to1086068KiB (6b0ca1), ROOT ran just the bounded
standalone node. Launch46d433/session39193 completed248f71, exit1: **1 failed,
1 inherited warning in1.15s**, with exact `DID NOT RAISE PermissionError` at
the select assertion. Genuine production setup, capture, admitted start and actual
read reached that assertion; no setup or cleanup exception was reported. This
proves the missing-linkage projection defect, not a repair. The future denial and
post-denial snapshot assertions have not yet passed.

Before runtime, independent source review identified that the proposed lambda
returned custom SearchStatusEvidence across the original result boundary. ROOT
checked run_sync/repository_facade and the nested custom SearchOperationKey,
then changed only this test callback to select_for_denial with implicit None.
This prevents an unrelated quarantine failure from being mistaken for RED.

Final test SHA256:
`a14a3c41486b9579a43f3191ceea02727007fa1983035e7a21121ca2bad57975`.
ROOT scoped Ruff check e6a1e9 and format check bab9b6 both PASS. Full raw launch,
terminal and static results are in search-durable-baseline-root-terminal.json.
All runtime handles are terminal. No durable production/schema changes occurred.
Prior76pass/5cleanupfail remains a separate gate; this new one-case RED must not
be counted as part of that prior run or claimed resolved.

ROOT read the complete252-line positive-fixture companion proposal649a834c.
Its representative first-turn/local helpers are source proposals only; persistent
turns, existing-adult answer capture, workflow teardown and borrowed native sessions
remain explicitly incomplete. Main durable projection test addition was subsequently
read in full by ROOT: Step6b907–1239 at planSHA
58709f28de590032d7c46f64be5c227414464cd7f15d7b507e62c83a47c6873f,
reads9bb43e/70f401 plus actual removal-reader/reverse-scan/route-fixture comparison
f3d155/8b474d/b79820. The12 proposed cases cover missing/MAC linkage on nonselected
current precedence, index/owner, reverse scan and direct removal SQL readers.
They explicitly use only negative corruption for the conflicting newer index and
do not prove two genuine operations, removal ownership or terminal completion.
No test body from that addition is implemented or executed. Scope is suitable as
a source building block, NOT full plan approval or activation authority.

Both source workers returned bounded checkpoints and are idle. Remaining concrete
plan gaps1–6,8 persist. Their next work must include persistent same-source receipt
turns, exact workflow context/cleanup, existing-adult answer resources, borrowed
native managers, migration fixture custody and exact packaging/gates. The author
also flagged older proposed _select/wrong.require callbacks still returning custom
objects across run_sync; correct those before activation. Positive start whole-DB
expectations need exact newly authenticated sidecar assertions; denial/rollback
snapshot equality stays unchanged. No full durable activation or Phase1 acceptance
follows. Latest diskdeacda591148KiB (~577MiB) again approaches the runtime floor;
check space afresh before any next group. No deletion occurred.

## Earlier source checkpoint (superseded by the run above)

2026-09-24. ROOT owns all idle runtime. No test, import, lint, format or type-check
process was launched in this continuation. This is not observed RED or acceptance.

New file:
`tests/integration/search/test_search_durable_subject_binding_baseline.py`

SHA256: `a463e21fff3ba10be364200d21a9448b02fa471dbf54ae17ac23320936dc239f`.

ROOT read the complete proposed baseline in the durable plan, the entire existing
production baseline fixture, actual projection reader and complete database-row
snapshot helper. The new test implements that proposal with mechanical import/
wrapping changes and a module docstring. It uses actual private SQLCipher production
composition, held process exclusion, shared context capture and the genuine start
writer. No proposed repository API is imported. The only deletion is conditional
negative corruption of one exact future sidecar in the isolated test database;
no production erase, positive synthetic linkage or fake cleanup is introduced.

Expected pre-change failure is `DID NOT RAISE PermissionError` at actual
`select_in_uow`. This expectation remains UNOBSERVED. Fixture setup, exception
behavior, teardown and statics remain unverified for this new test. The future
passing path requires terminal rolled-back reader and unchanged complete table
row snapshots after the denial. Snapshot equality is logical row equality, not
physical SQLCipher file-byte equality.

Storage check before work reported720MiB (6ea51f); after the small apply_patch,
df d429b9 reported320984KiB (~313MiB). ROOT therefore did not launch the planned
single test, respecting the512MiB minimum. No files were deleted to make room.
User was asked to free several GB. A fresh space check is required before runtime.

ROOT read-only check4a33e0 verified all24 process-guard final hashes still match.
HEAD remainsf779ee813929fdcf142d4adc681d2704c83f3a09 and index is empty11bd36.
The existing76pass/5cleanupfail result remains the latest actual runtime evidence;
the new test must not be added to passing or failing counts.

Two workers continue SOURCE ONLY: main durable-plan projection test gap7 and a
separate positive-fixture proposal. Neither grants activation authority. Full
durable migration/fixture integration, five genuine cleanup failures, target-only
quiescence/deletion, GateB decisions and Phase1 remain unfinished. All Git,
dependency, installed-state, external/network, robot and VPN holds remain.

Resume only after sufficient storage: read exact current test/fixture hashes,
run the single named baseline with the existing180second process-group bound,
preserve complete raw output and confirm a behavioral failure rather than setup
failure. No full durable production activation follows from this checkpoint.
