# Admin-session insertion fences — ROOT verification, 2026-09-24

Status: this bounded Task4 component is implemented and verified. Overall project/goal and Task4 remain incomplete. This is not installed/public recovery or home-play qualification.

## Implemented

- Required proposal insertion observation time; both proposal service and mutation coordinator resample time immediately before their lower insertion call.
- Same synchronous SQL writer rechecks live session, exact current owner/profile, session validity, and LAN overlay/current enabled origin/freshness. It establishes SQL authority, not WebAuthn RP qualification.
- New prepared rows require exact captured owner/profile/session/access/LAN fields and an exact pending, unretired admin proposal. Existing duplicate/conflict resolution runs before new-write checks, while existing active/retired record checks and history/reconciliation are unchanged.
- Updated mandatory-time collaborators and historical test fixtures. Foreign-owner fixture now has actual owner projection; expired-operation fixtures insert during valid session life. Local-origin legacy preparation remains explicit test-only history, not a production writer bypass.
- Frozen search evidence readers normalize only the exact two historical dataclass shapes missing retirement marker and exact historical 12-key grant shape. Current explicit markers remain intact; other omissions/extras fail. Synthetic grants now expose/recheck revoked_at. No production missing-column guard, frozen JSON, approved digest, encoder, source manifest or capture gate was weakened.

## Behavioral evidence

Native SQLCipher uses accepted isolated custody, genuine positive controls, whole-database no-write comparisons, real rollback/outcome/release checks. 17 new cases plus3 existing history controls passed across bounded groups, not one broad native-suite run.

| Check | RED | GREEN |
| --- | --- | --- |
| Lower proposal/prepared writer, retirement/expiry4 | c470c3:4 exact missing-denial failures after API plumbing | e33452:4 passed |
| Linked proposal retired/expired and owner/profile drift4 | bcc19c:4 exact missing-denial failures | 4952ee:4 passed |
| Captured authority4 | c559a3:3 missing-denial,1 different-error/schema denial | 48f668:4 passed |
| LAN overlay/origin4 | New helper coverage, no behavioral baseline claim | ba2c1e:4 passed |
| New exact retry + existing prepared open/pending/history3 | Compatibility controls | 2efb81:4 passed |
| Fresh writer-time service tests2 | 0b815f:2 wrong/missing-time assertion failures | Included final149 |
| Frozen dataclass shape4 | 31b43b:4 exact-fields failures | Included final149 |
| Frozen grant projection/guards9 | 085651:7 failures,2 explicit-marker controls pass | Included final149 |

Initial prerequisite635e24 had proposal keyword TypeError plus genuine prepared-retirement denial failure; not two behavioral reds. Broad pure run70d3a2:4 failed132passed revealed frozen dataclass mismatch. After that narrow fix, f0545e:4 failed136passed reached missing grant marker. Final full affected run3c3f66:149 passed,1 explicitly excluded pre-extension-capture test,1 known LangChain warning,1.98s. It covers proposal security, owner mutation coordinator, action coordinator/executor/external/approval history, and frozen search compatibility. Counts from earlier runs are not additive.

Commands and available terminal outputs are in admin-session-*-evidence.json artifacts. The authority RED artifact is explicitly a condensed result; full c559a3 remains in task transcript. All ROOT runtime handles are terminal. No timeouts or manual cleanup in this increment.

## Static and independent review

Strict mypy8f2914:4 production files clean (existing unused native-module note). Final Ruff3121f7 clean for16 touched files; final formatting9245f9 clean. Read-only diff check9874a1 clean. Production source pins match reviewed61231323/e4bdf223/6c8ac85a/74f24e1b. admin-session-write-final-pins.json records current16-file hashes and unchanged frozen JSON digest750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e.

Independent source reviewers found no blocking defects in production fences, added retry control, fixture adaptations, narrow dataclass normalization or grant projection. LAN cases exercise the shared helper directly, while real lower writers are covered with loopback sessions; do not claim end-to-end LAN or RP qualification. Native test's final successor only wraps one SQL literal after passing behavioral groups; no test logic changed.

Broader historical native fixtures (owner action sessions/auth persistence/expiry/overview/action repository) were source-reviewed and linted but not executed: their existing custody qualification remains unresolved. Do not call the full repository suite green.

## Continuation

Task4 next: capture/recheck owner recovery epoch in login-options and local-presence producers; genuine lockout reservation/challenge/factor recorder; ordinary replacement login and first-DPoP qualification; both family writers. Public transport/UI and separately unresolved owner/Edge installed composition remain later boundaries. Existing internal policy is adopted; no new major design approval is needed for the insertion component.

Existing prior byte-capacity intermittent timing caveat is untouched. No Git writes, installs, network, installed DB/credentials, native authentication, listeners, VPN or robot operations. Existing venv only, bounded180s process groups,512MiB prelaunch space guard, at most2 ROOT runtime groups. Latest observed disk~5.2GiB free. Goal active/incomplete.
