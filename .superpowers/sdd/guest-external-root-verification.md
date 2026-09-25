# External signed-event async migration — ROOT verification

2026-09-25. Previous turn classified PROGRESS: verified guest fixture and ten migrations. This turn also makes verified progress; the full delivery goal remains active.

## Implemented scope

All15 original signed-event test definitions/27 original expanded cases in tests/integration/identity/test_guest_cloud_signed_event_ingress.py now use the existing guest_identity_base. Real scripted CoreReachySession, outer/inner signature and HMAC verification, ProductionReachySignedEventIngress, PersistentSequenceStore, real stop queue, actual guest challenge/receipt/audit services and independent commits remain. One canonical tracked exercise per case; SQL callbacks return only closed builtin data or None. Same sole accepted fixture/factory/custody; no production or fixture edits.

Original oracles retained: global zero subjects, exact signed receipt fields, delayed key-resolution freshness, forward sequence gap, wake/stop unsupported behavior, real stop signal and no duplicate on replay, three invalid-input retries, purpose ordering, ten forgery/binding mutations with distinct oversize early return, duplicate receipt/sequence replay and first-purpose-only prior commit. Generated keys, seeded devices/pairing/TLS resolver and scripted transport remain synthetic context, not attended robot proof.

Two small intentional test adaptations:
- Missing-device seed originally violated sessions.device_id NOT NULL FK before reaching ingress. Reproduced unchanged seed using accepted custody; omitted only the impossible missing-device session, retaining revoked session. Added FK-on and exact device/session count preconditions. The actual signed absent/revoked-device UPDATE denial and all zero receipt assertions remain.
- Two ceremony tests need keyword advance(seconds) adapted to the accepted clock's positional advance(delay). A test-local adapter advances the same exact clock used by real services, not a copied clock. Original121-second expiry and31/29/0 advances/issued offsets remain. Resolver-delay's separate clock and original fixed-time ingress helper are untouched.

After all15 migrations and fresh zero-call audit, removed the unused shared _build_sql_identity_container definition, its external import, and only its two newly unused dependency import bindings. Other helpers, raw-UoW legacy tests and their imports remain untouched/unexecuted.

## Runtime, including both retained REDs

All commands/results saved in adjacent guest-external-*.json artifacts. Existing ROOT-only180-second process-group supervisor,512MiB floor, native-alone sequential groups, existing venv/no bytecode/no pytest cache and unique /private/tmp/tuntun-external-ingress.bO6WU3 basetemps.

- Device RED5b14a1: exit1,1passed/1failed in3.31s; missing fails actual FOREIGN KEY constraint at setup, revoked passes. This is setup regression evidence, not the intended device denial.
- Device GREENd3fec4: exit0,2passed in2.27s, exact original ingress denial plus new preconditions.
- Clock RED766d09: exit1,2failed in2.77s, actual unexpected seconds keyword TypeError. No timing acceptance claimed from RED.
- Clock GREEN9b8936: exit0,2passed in3.03s with exact original timing oracles.
- Signed positive79a714: exit0,1passed in1.75s.
- All27 original external cases f06967: exit0,27passed in18.01s, before dead-helper removal/final formatting.
- **Final64 on final source14e3c1: exit0,64passed in57.66s.** New27 + previous37 =59accepted database cases and5non-native controls. Preliminary runs overlap; do not add them. This is not a full repository suite.

Two existing warnings remain: LangGraph allowed_objects pending deprecation and pytest already-imported fixture rewrite warning. No cleanup failure shown; mandatory actual factory/original/worker/engine closure checks remain. Every ROOT runtime handle terminal:57628,75539,41651,77920,48289,50178,47625. No repeat launch after timeout.

## Source, statics and independent review

Final Ruff2 d463fb and format2 d76d40 exit0; diffa1cd08 clean. Initialformat0c201a requested only one assertion wrap; formatter3be155 precedes final64. No new strict-mypy claim; prior imported jsonschema-stub limitation remains.

Final pins guest-external-final-pins.json:
- external signed-ingress module:527fda79a5811745a6b0ec1733b4ff5a4773889d394d16122ea84b2d8a499d47
- shared profile-consent module:1f11b2f028feba6387f5ea4b70d30d86bccdc4074aea409dbb599f6d8e528046

Fresh08a801 verifies18current pins, including16unchanged prior files (fixturece255d68 unchanged); only previous shared-module pin is superseded, external module newly pinned. Whole-file reconstruction exactly matches external65,633chars and shared98,449chars. External baseline59,714chars snapshot saved in guest-external-original-source.md with originalhash1506ba8b. Shared baseline99,029chars was captured before cleanup; only helper and two dependency bindings removed. Records in guest-external-preservation-final.json and guest-external-statics-pins.json.

Independent proposal reviews ROOT-read86302d(device),218dc1(stop),0c0fc6(clock),99ba70(ingress/retirement); no blockers. Applied reviewf84ec2 independently matches all15 definitions to proposals, permits only one supplemental assertion formatting change, and independently reconstructs entire external source/helper prefix from saved baseline. Profile full-file reconstruction is ROOT evidence; final applied review inspects deletion/import boundary. Final independent evidence audit guest-external-final-evidence-review.md ROOT-read007a68 confirms64distinctcases, exact finalselection suffix/prior37,18currentpins/16unchanged priorpins, both retainedRED meanings, helper retirement and remaining54/21counts. It makes no full-goal/homeclaim.

## Remaining scope

Freshdfd16f inventory:55textual full-builder expressions includes one accepted fixture, hence **54outstanding named expressions across21legacy files**. Accepted services-only expression remains textual but0outstanding; scripts0named full/services-only calls. The retired helper has zero Python references after cleanup. Counts describe named expressions, not tests, progress percentage or all remaining async ownership work. The shared file's three direct base-factory call sites and ten raw-UoW helper call sites remain outside this acceptance; deleting its unused fullbuilder helper does not verify those legacy consumers.

Remaining full goal: other legacy/native callers, actual script-owned release/suppression lifetimes, release-consent13/nativehooks, in-memory family positives, public recovery/API/CLI/UI, retired approval/onboarding flows, installedHTTP/Edge choice, remainingPhase1 integration and attended home commissioning. No reliable calendarETA, home-ready or full-goal completion claim. Disk7.4GiB dfd16f; space is not blocking.

NoGitwrite/install/network/listener/installedDB/credentials/nativeauth/VPN/robot/new ownership/reopen/manualcleanup/quarantineclear. Prior excluded overbroad legacy run remains excluded.

## Next bounded batch — source assessment only

ROOT fully read post-guest-next-frontier.md (ced34c, reconfirmed 046e66): nine complete action-only definitions / 18 cases in tests/integration/storage/test_owner_approval_evidence_producers.py can use existing lockout_case[action_evidence]. This is UNAPPLIED; no next-batch runtime has launched. Preserve the original generation-7 setup, actual signed local sources, primitive worker transfer and caller-thread authentication, exact retry bytes, rollback counts, and typed-draft passkey-floor disclaimer. Read the actual shared production constructor before implementation; use one tracked canonical exercise per case and the unchanged sole accepted custody.

Keep mixed action/memory tests and their shared production fixture unchanged. This batch does not retire its shared builder expression, so it cannot itself reduce the outstanding count of 54. The module source pin is 9701aef76134ddc6027bb84e364dfcde0a35d7eae7f12126214b40b66f70054f. The inventory ranks five ordinary revocation cases and two already-seeded adult reader cases as alternatives; malformed constructors, family-positive enrollment and reopened-factory oracles need separate plans. Full Phase 1 and attended home delivery remain unfinished.
