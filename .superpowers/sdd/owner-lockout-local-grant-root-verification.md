# ROOT local grant retirement verification

2026-09-24. Bounded real local-auth consumer unit implemented, not full recovery completion.

## Source
- local.py:7c4019368029324c208f020432eb45c7eb169b73f58931294a6ab4c75a74806c
- persistence.py:2877a71997973e128536453c2dbc310b0dad206462bb8f218c95834c6efba534
- tests/identity_support.py:33b57f3a1ee5dc3ffc261432b6f5b4f77fc785c60d56a1814a7d1332c3b41f7d
- test_local_authentication.py:a4af7052c38c1b2f7ff41a43c06294f515fbe195b2b4ca8a8f5d2b069dd72e67
- Sharedcustody830098bf and strictfacadedee0e2a7 unchanged. Whole before/planned and final bytes in owner-lockout-local-grant-source.json and -current-source.json.
- Exact planned strict retirement parser; local marker field/2SELECTs/rowparser; after-integrity auth_grant_revoked denial; consumed_at compare-and-set markerNULL. Signedbinding/consumedtime/history unchanged.
- Partial plainSQLite helper upgrade after0016, downgrade before0016, additive columns only; no full0026/search head. Private five-case fixture retains exactly foundation/0002/0003/0004/0014/0015/0016 +additivehelper and real qualified SQLCipher custody.

## Evidence
1. Initial90ee3f:5failed1knownwarning3.90s. Strict worker record rejection BEFORE target assertions; NOT consumer behavioralRED. Existing facade intentionally rejects dataclass defaults. The new private _GrantState default violated that invariant.
2. Root-caused correction: remove only private revoked_at default, retain required explicit strictparser at sole constructor. No validator relaxation or whitelist. See owner-lockout-local-grant-transfer-correction.md.
3. BehavioralRED80f91f/session87266 ->53ffa8 exit1:5 exact DIDNOTRAISE,1knownwarning5.56s. Real grant issuance/positiveconsumption reached all cases; then only two guardhunks applied.
4. GREEN6f4d4f/session93323 ->e4e4de exit0:5passed1knownwarning1.88s. Covers unused,consumed,consumedexpired,selfdelete,selfdeleteexpired; signedbinding/consumption bytes unchanged, actual rollback/exit/release assertions.
5. Four inheritedcompat8d7d9f/session27032 ->04cc2d exit0:4passed1knownwarning1.07s. Compatibilitycustodyaudit80b290ca fullyread; ordinary temporary plainSQLite, nofixturefinalizer/unlink. This is NOT privatequalifiednative custody evidence.
6. Strictmypy11678b/session81931 ->32c5f3 exit0:2sourcefilesclean; existingunusedconfig note.
7. Ruff/format769caa exit0; diff7a0190 exit0. Read-only firstREDscratch72b459 and behavioralRED/GREENscratch657b32 found no files after normal guardedfixturecleanup. No manual deletion.
8. All runtime groups terminal. Unique scratch/fullcommands/rawoutputs in corresponding JSON;180sec outerprocessgroup bound,512MiBguard,no bytecode/cache, maximum2concurrent.

Tests prove consumers deny deliberately marked retired synthetic grants, not that final replacement writer creates those markers. No canonicalWebAuthn factor, directsend/childmemory/prepared/proposal guard, completeclosed-scope/repository/committer/qualification or homecommissioning acceptance follows. Those planned units remain. Current public APIs/Task4 remain unexposed.

Independent current-source review6ee0d1df6f9ce306341553c101cbb54f15ff00d3a21ec885c38645dda4f80709 fullyread (2a7e56), accepted noP1/P2. Current source packet92a18e55. No source edits after GREEN. GoalACTIVE/incomplete, concrete progress. NoGit/install/network/installedDB/nativeauth/credentials/listeners/robot/VPN operations.
