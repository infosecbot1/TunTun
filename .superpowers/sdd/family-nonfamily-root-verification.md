# Non-family integration migration: ROOT verification

2026-09-25. Status: verified progress; full TunTun goal remains ACTIVE.

## Applied scope

Four test files only; no production, installed-state, native-authentication, network, VPN, or robot change:
- Child-trial consent: remaining grant/replace/revoke and four invalid-authority cases now consume the accepted identity_base lifetime.
- Persona coherence: all nine original cases use the exact existing installation scope and tracked workers.
- Owner-consent projections: all 42 existing cases use the accepted base and actual production owner authority over explicitly synthetic persisted session data.
- Owner metadata: only the one dependent persona replace/clear case changed; the other functions and genuine-enrollment case remain unchanged.

No family qualification or WebAuthn issuance is claimed for these synthetic non-family service/session inputs. Real production services/readers, actual HMACs, crypto, repositories, SQL and teardown remain in use. No family allow double, fallback authority, second engine/factory, manual close or loop reassignment was introduced.

## Final runtime evidence

All runs were ROOT-only through the existing venv, 180-second process-group supervisor and 512 MiB disk floor; native groups ran alone. Scratch: /private/tmp/tuntun-family-nonfamily.6RiwsO. No bytecode or pytest cache.

| Final selection | Cases | Terminal evidence |
| --- | ---: | --- |
| Three child-trial definitions (1 + 4 + 1), entire persona module, entire owner-consent module | 57 | a3261d, exit 0, 64.21s; earlier partial output5839e2 belongs to this same run |
| Exact owner-metadata persona definition after fixture-alias lint correction | 1 | 681b9e, exit 0, 2.31s |
| **Distinct cases in this batch** | **58** | **No failure or cleanup error** |

Earlier successes overlap: child6 6bb056/5657e7; persona1 2f4efc then9 3507e8; owner2 9600e2 then42 2e197c; metadata1 7dde41. Do not add these reruns to the final58. Owner42 nonterminal output5c5280 is not a separate result; terminal artifact is family_owner_matrix-terminal.json.

Child test-first failure9e782b was the intended five missing-helper NameErrors on the accepted fixture. Persona/owner/metadata are preservation migrations of existing cases, not claims of new production RED/GREEN repairs. Old ad hoc native fixtures were not run merely to demonstrate constructor errors.

The previous accepted-base/writer historical381 includes the eight-purpose consent control rerun here: this batch adds57 distinct cases, not58. Historical union438 is across slices, not a whole-suite/final-bytes run. Prefer current58 scoped claim.

Warnings remain the existing LangChain pending deprecation and pytest already-imported support-module assertion-rewrite warning.

## Statics and source review

- Final Ruff four-file pass0f899c; format-check four-file pass115f7f.
- First Ruff reported two persona operand-order SIM300 findings; reordered UUID inequality operands only. Final57 follows that correction.
- First metadata Ruff reported F811 for an imported fixture alias shadowed by its pytest argument. Replaced the import alias with a module import and assignment of the same fixture object; final1 and statics follow this correction.
- git diff --check15feab is clean; this is a whitespace check only and is not a substitute for inspecting untracked files.
- Four final SHA-256 pins: family-nonfamily-final-pins.json (a795c5, independently re-read during pin write).
- Baseline check101acd confirms all19 prior writer/base files unchanged using accepted-base hash for owner_lockout_support.py. The new child-trial pin supersedes its older base pin; no production-file hash changed.
- No new mypy claim: production was unchanged and this scoped test migration was verified with execution, lint, formatting and independent source review.

Complete proposals and independent spec/quality reviews were ROOT-read: child bf2b7a; persona/owner6588cd; metadata3953d3/f330f4. Source-preservation artifacts prove every original child-trial function except the two intended changed tests remains exact, and every original metadata function except the one intended test remains exact. Existing eight-purpose, schema-only/ninth-pointer and neighboring enrollment functions were not silently altered.

Final evidence audit family-nonfamily-final-review.md was fully ROOT-read db779a: no count, pin, result or claim-boundary inconsistency. Independent shell hashing confirms all four final files and the corrected nineteen-file baseline; fresh caller count agrees. Final metadata alias applied-source follow-up was ROOT-read1f6da5 and found no blocker.

Owner-consent privacy assertions establish no label-decrypt callback, sanitized output, read-only captured SQL and no named memory/biometric reads. They do not prove ciphertext never enters memory: existing profile repository SELECT * is outside that claim.

## Remaining work and next boundary

Fresh source inventory600db7 after the metadata change:57 total test full-builder calls including accepted fixture1, hence56 outstanding full calls; plus1 services-only test call. Two additional services-only live script callers were discovered:
- scripts/security_gate.py:1110, _ProductionSuppressionAuthority.__aenter__.
- scripts/release_ceremony_composition.py:1172, _build_release_runtime.

Both omit the newly required exact owner_lockout_authority. This is direct signature/call-source evidence, not an executed installed/runtime failure. Repository-wide remaining named obligations are56 full +3 services-only =59 call expressions, not59 tests. In-memory family positives and unrelated legacy native ownership remain outside this count.

The release-consent module cannot safely become a simple borrowed-base test: its actual production verifier owns a different runner/factory/engine and tests assert that lifecycle plus two distinct households. See family-consent-release-migration-delta.md; its thirteen cases remain unverified. No ownership-transfer or new config/authority policy was adopted.

Next useful source/design slice: actual dependencies/trusted inputs of the two script callers, paired with the already-planned accepted services-only/pre-composition seam. Only source-supported exact authority or narrower real services are candidates; no guessed installation layout or allow fallback. Any genuinely major public/lifecycle design change requires the user's approval.

Complete next-design input family-script-composition-next.md was ROOT-read d40fec. Its preferred candidate is internal extraction of real action-evidence components while retaining every release writer/receipt check and leaving the general family builder's exact scope guard unchanged; consent-only reads need a separate shared real read component. This could preserve existing config and runtime ownership without inventing installation authority. It remains design-only, not code or new native permission. Keeping full general composition instead would need an explicit installation/config/deployment decision.

Public recovery transport/API/CLI/UI, retired approvals UI, onboarding, installed owner HTTP/Edge choice, remaining integration/reopen/crash paths, live commissioning and home play remain. A reliable completion ETA is not established by these test counts. Missing onboarding receipts do not block already-owned non-onboarding installed_intact progress.

All ROOT runtime handles in this batch are terminal, including94401,28966,17145,56730,20002,69503,28059. Latest disk9f5f91:12 GiB available. No manual cleanup/quarantine clearing, Git write, install, listener, installed DB/credential/native-auth, VPN or robot action.
