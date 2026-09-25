# Start replay authenticated corruption ROOT report

Only the expected rejection in test_independent_corruption_rejects_exact_replay_without_repair changes. For current-row turn/admitted tampering, authenticated subject binding now rejects before replay tuple comparison. Those two variants require exact PermissionError and args(search_operation_subject_unavailable); the other five retain prior conflict/source-unavailable guards. All seven parameter IDs and original SQL/read-only/full snapshot/cursor checks stay.
No production code changed.

Fresh fullstart baseline6d7a29/session94056:32PASS,2FAIL turn/admitted,1knownUNKNOWNdeselected,14.87s; both expose actual binding error, no cleanup failure.
Beforeimage .superpowers/sdd/start-corruption-before/test_search_status_start_replay.py (d7c0ec6509ae32f0ddfbaad16a36feaf262c0485755d981ef05bfbd82babc5d6).
Delta search-start-corruption-repair.patch; final at this checkpoint b93b2ddaf9813ab17f01372f2fd05f00e0aedf67f34e1308a54ba255c1c056d2.
Lint0b1e90/formatfbfe47 PASS. Independent Spec/Quality PASS, fullyread16c320.
Final2b7c6f/session77092 exit0:50PASS,1knownUNKNOWNdeselected,1dependencywarning43.80s.
Covers full start except exactUNKNOWN, both closing child parents and normal/ordering series tests.
Scratch /private/tmp/tuntun-start-corruption-green-QllOEq retained; raw search-start-corruption-terminal.json.
The separate UNKNOWN migration is now released and must preserve this correction; its beforeimage is start-unknown-before/. It will intentionally supersede this checkpoint's whole-file hash. No fullmodule/Phase1/home acceptance.
