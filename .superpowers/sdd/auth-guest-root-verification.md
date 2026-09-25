# Accepted local-authentication and guest-consent consumer verification

2026-09-25. PROGRESS toward full delivery, not project completion. Two test modules changed; no production/shared fixture change. Design and plan: docs/superpowers/specs/2026-09-25-auth-guest-consumers-design.md and docs/superpowers/plans/2026-09-25-auth-guest-consumers.md.

## Delivered and preserved

One original local-authority revocation test now reuses existing identity_base. Real local-secret credential bootstrap, open passkey timer-cancel challenge, confirmed unconsumed timer-create grant, passkey access-change grant and actual local admin session remain. Actual transactional action-authority handler performs same generation2/profile_revoked closure. Four exact credential/challenge/grant/session timestamps and same consumed-grant denial remain. One tracked worker, actual owned commit/read/rollback originals; no new owner, standalone factory, raw engine or local close. Existing handler also revokes the fixture base credential; not a new authenticator/recovery qualification claim.

Two original guest tests now use the same existing accepted identity graph. All original synthetic device/presentation/session fields preserved except duplicate household insertion omitted. Real challenge/haan acceptance/current HMAC/revoke at now+1s and later deny; exact accepted challenge, ordered two receipt rows, both audit actions remain. Real no response commits declined challenge and raises; exact denied timestamp/zero receipt remain. Input presentation rows are synthetic, not verified Reachy ingress/attended disclosure. No service/signer/validator mocks or family/recovery denial substitutes.

## Actual observed failure and fix

First guest selection3fbcb4 FAILED bothcases2.84s at run_sync readback boundary. Proposal and initial review incorrectly assumed fully fetched SQLAlchemyRows could cross the closed-data result guard. Real guard correctly rejected them and retained result objects; no manual quarantine clear/close or production change. Process61496 terminal; no teardown error reported. ROOT traced exactguarde146f4/46a20c and working auth tuple return; corrected only callbacks to built-in tuple/tuple-of-tuples insideworker. All SQL/order/count/time/assertions unchanged. Corrected2 pass20194c. Independent author/reviewer corrected their earlier source claim; guest-consent-readback-diagnosis.md and guest-consent-worker-boundary-review.md retain failure evidence. Not an expected missing-helper RED, not a successful original run.

## Verification

| Check | Evidence | Outcome |
| --- | --- | --- |
| Existing identity-base baseline |19225d|1passed2.11s; overlaps final control|
| Auth migration first |967412|1passed1.83s|
| Guest initial |3fbcb4|2failed2.84s; readbackRow boundary|
| Guest corrected |20194c|2passed3.37s|
| Final combined exact selection |f6dc0d|27passed25.93s; actual terminalexit0|
| Final Ruff2 |216fa2|Allchecks passed|
| Final format2 |fafc7c|2alreadyformatted|
| Final hashes |de6b77|2pins in auth-guest-final-pins.json|
| Prior unaffected pins |fad690|15unchanged:3priorconsumer+12scriptcapability|
| Final whitespace |0d6841|git diff --check exit0|

Final27 distinct = new migrated3 + preceding24 scoped controls. This is22accepted database cases and5non-native controls. Prior baseline/first/corrected runs overlap; do not sum with27 or old309. Command/exactnodes in auth-guest-final-launch.json; mixed legacy modules use exactnodes, only fullmodule is3non-native unitcases. Existing LangChain and fixture-import warnings remain, not suppressed. Full suite not run/green. No production code or newstrictmypyclaim; previously recorded importedjsonschema-stub gap unchanged.

Firststatic check937e61 and format115eeb identified only long tuple-return line. ROOT wrapped expression; final27 and finalstatics use successor hash075834d5. Applied source reviews record pre-wrap75d6209e; auth pin unchangeda1e2064a. Both are expression-equivalent except required representation fix preceding correctedrun.

ROOT captured full pre-edit modules147584/93447chars and verified entire unaffectedprefix (allowing plannedimports) and entiretail exact; see auth-guest-source-preservation.json. Original _binding/_bootstrap and all otherhelpers/tests unchanged. Guestsharedhelper IN-MODULE consumers12→10;15externaluses also remain and its direct builderexpression remains. Authfile's sole directfullbuilderexpression removed. Independent proposal/applied reviews ROOT-read72e824/f32edd/13f96e/bc0cef. No remaining sourceblockers after Rowfix.

## Remaining project scope

Final evidence audit auth-guest-final-evidence-review.md fully ROOT-read08b862:27case/exit/failure-correction chronology,2current+15prior pins and finalstatics confirmed. Requested ten-local/15external qualifier now applied. Nextinventory96a757 is feasibility only:3signedenvelope cases must use actual signing/sequence acceptance without synthetic presentation seeding;2restoredexpiry cases retainvalidHMAC29/31minute boundary;5bootstrap cases retainexactordering/partialcommit. Two existing global subject_count==0 cases need explicit original-oracle/precondition resolution before migration, not casually changingcountto1 or claiming ownerless-installation acceptance onownerfulbase. No nextpatch/runtime started.

Fresh auth-guest-remaining-inventory.json:56full expressions including1acceptedfixture =>55remaining across22legacyfiles. Services-only1textualexpression accepted,0remaining; scripts0namedidentitybuildercalls. Counts are expressions, notcases/percentcompletion. Ten IN-MODULE guesthelper consumers plus15externaluses remain unaccepted; next batch inventory in guest-consent-remaining-batch-inventory.md is source-only until applied/verified.

Broader helper-use audit correction: ten is IN-MODULE, not total. ROOT d8e246 also verifies15 unchanged importer uses in test_guest_cloud_signed_event_ingress.py. Thus25helper-call expressions remain acrossthese2modules. Migrating only ten cannot remove sharedhelper/directbuilder. This does not change55namedfull-builder-expression count; it shows why that count is not a test count. Final wholeprefix/tail preservation rechecked afterformat in auth-guest-preservation-final.json.

Script-owned suppression/release native lifecycle, release-consent13/legacyhookcases, in-memoryfamily positives, public recovery/API/CLI/UI, retired approvals/onboarding, installed HTTP/Edgechoice, otherPhase1 andhome commissioning remain. No reliablecalendarETA, whole-goal, whole-suite or homeplay-readyclaim. Goal ACTIVE.

AllROOT runtimehandles terminal75447/73880/61496/47662/97116/84077. Existingvenv,180second process-group supervisor,512MiBfloor,max2groups,nativealone,no bytecode/pytestcache,unique/private/tmp/tuntun-auth-guest-consumers.mJZy2I. Disklatest8.0GiB9376d2,stillabovefloor. NoGitwrite/install/network/listeners/installedDB/credentials/nativeauth/VPN/robot/manualcleanup/quarantineclear. Existinglinkedworktree881f97/fa6107/non-submodule40b4cd. Prior overbroadnative-selection incident excluded and grantsnoauthority.
