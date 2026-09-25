# Script capability-composition repair — ROOT verification

2026-09-25. Approved small internal dependency refactor. Full delivery goal remains ACTIVE. Four production files, one accepted fixture, six new test modules, and two legacy test-hook adaptations are pinned in script-capability-final-pins.json (13 files).

## Implemented boundary

- ConsentReadService owns the original read implementation; ConsentService inherits it with the same mutation constructor and shared signer field. Complete read block (12053 characters), mutation block and remaining tail are preserved. Real receipt HMAC, current guardian/subject checks and latest-row/no-fallback behavior remain unchanged.
- ActionEvidenceRuntime and narrow real authentication construction extract the original common graph. Common block is identical except for selecting the explicitly supplied exact authentication object; the general provider/coordinator remainder is identical. General action_memory still requires the exact installation-owned scope and exact factory BEFORE evidence construction/registration. Real key mappings, registrations and shared collaborators remain.
- security_gate and release_ceremony_composition now construct the actual evidence/authentication dependencies they use; release also uses the real standalone consent reader. Removed two required-authority omissions without a guessed installation authority, optional family guard or configuration relaxation. Script engine/factory/Runner/partial-resource ownership, validators, writers and cleanup remain unchanged. Release's action_memory field name is retained with narrower type.
- Accepted action_evidence phase branches inside existing issued_install/lockout_case, before the full identity builder/first original; no new native lifetime. Two real signed-evidence tests exercise local source→encrypted proposal→actual local confirmation grant→consume→signed claim/receipt transitions and four rolled-back tamper denials. Stored diagnostic evidence is NOT robot/provider execution or WebAuthn.
- Two direct exact ConsentReadService native tests use existing identity_base, real HMAC receipts and accepted originals; current/latest checks, corrupt latest without older fallback, complete snapshot equality and owner/qualification invariants pass. Captured SQL-prefix checks are bounded observation, not a universal SQL parser or proof that ciphertext never enters memory.
- Three release and four security no-native constructor cases exercise real key loader/base facade builder/auth/evidence/consent/verifier constructors behind explicit engine/factory allocation recorders. They verify wiring and simulated cleanup/error sequencing, not real script-owned native closure or suppression/release execution.
- Legacy partial-runtime fault hooks now target authentication/action_evidence; held-read observer targets ConsentReadService. These two modules retain their original bodies/oracles but remain UNVERIFIED NATIVE after source adaptation. They were not collected/executed in the approved verification below.

## Test-first and accepted runtime evidence

All ROOT runtimes use the existing 180-second process-group bound,512MiB floor/no bytecode/no pytest cache; native groups run alone. Logs retain exact commands/results.

| Final scoped selection | Cases | Terminal evidence |
| --- | ---: | --- |
| Consent new/current/latest/full units; action evidence; family guard; both script constructors; release async utility/callers; dependency direction; four no-native lifetime controls | 250 | 6ac8db, exit0,3.10s (final-units-v2) |
| Owner-consent42; exact child-trial6; direct-reader2; action-evidence2, accepted originals only | 52 | 53f7cf, exit0,42.47s (exact-native) |
| Existing family composition/builder/profile/enrollment selection, final fixture bytes | 7 | fa2894, exit0,35.92s (final-general) |

These three non-overlapping selections establish309distinct focused checks on final source bytes, not a full-suite run. The final7 comprise3 no-native builder-signature cases and4 accepted component cases, not7native tests. Every ROOT runtime is now terminal, including25180/86621/92783/97717/78748/32522/55473/9301/88250/81454/44839/29093/50075/22007/12362/22248.

Earlier runs overlap and are not added: consent baseline11152500f, expected new2RED1f5484 then2045c2289; action unit expected2RED+1control1016a6 then5green5a46bd; general7a5d28d before fixture-only formatting; direct-reader2a10f0b; security49b3271; release3 expected REDddb1ed then12combinedc9b564. Earlier250340473 precedes import-blank-line correction; final2506ac8db supersedes it. Unit/construction acceptance does not equal full-suite or installed acceptance.

**Selection incident:** terminal813ae1 reported76pass49.15s after ROOT mistakenly selected the entire mixed child-trial file, which included legacy native lifetimes outside the approved route. Exclude that run from approved acceptance; it grants no future authority. The process was already terminal when identified. Exact approved replacement52 is separately recorded. See script-capability-selection-incident.md. No manual cleanup, installed DB/credentials, network, robot or VPN operation was performed. Do not hide this error or count the76 as accepted evidence.

## Static/source checks and reviews

- Ruff13:1523a8 exit0. Format13:5a4a28 exit0. Final diff whitespace:66bcaf exit0; final pins:b12eaa. Fresh scripts-only builder searchd8aa05 returns no matches.
- Initial strict mypy over consent/action_memory/security passed3 c8687c. Adding release to unrestricted strict checking produced one imported-dependency diagnostic e82036: scripts/run_acceptance.py:16 lacks installed jsonschema typing stubs. No install or source/config suppression was added. This unrestricted4-file gate is NOT green.
- Scoped strict mypy4 with explicit --follow-imports=silent passed a66f73; imported diagnostics are not claimed resolved. Existing unused LocalAuthentication config note remains.
- Known test warnings: LangChain pending deprecation; native harness pytest assertion-rewrite warning. No warning suppression.
- ROOT fully read consent-read-extraction-review.md(ed919e), action-evidence-extraction-review.md(9681ed), consent-read-accepted-review.md(9470f2), script-capability-integration-review.md(701a45). No blocking source/spec/quality findings; all reviews distinguish native component proof from script-owned lifetimes.
- Final independent report/pins/evidence audit script-capability-final-evidence-review.md fully ROOT-read2138a6:309count/13pins/selection/static-scope/incident and remaining limitations agree; no blockers. No Git write/staging/commit.

## Remaining delivery / next work

Fresh named-expression inventory c6cebd/d145ad:57 full-builder test expressions includes1accepted fixture, hence56outstanding; plus1services-only test expression. Both live script services-only expressions are removed: remaining56+1=57named expressions, NOT57tests. No aggregate historic pass-count inflation.

The real script-owned release/suppression native lifecycles, release-consent13 cases and adapted legacy lifetime modules remain unverified under the current accepted route. Do not borrow identity_base under a no-op-close wrapper or invent a reopen/transfer owner. Next concrete independent migration: one actual persisted suppression verifier positive on accepted action_evidence, described in post-script-next-caller.md. It removes one test execution dependency, not a textual shared-builder call.

Public recovery transport/API/CLI/UI, retired-approval UI, onboarding receipts, installed HTTP/Edge exposure decision, other Phase1 integration, commissioning/home play remain. Missing original setup blocks onboarding, not already-owned non-onboarding installed_intact. VPN and robot remain untouched. No reliable calendar ETA or project-complete claim follows from this repair. Disk~10GiB(adb48f), no space blocker. Full goal ACTIVE.
