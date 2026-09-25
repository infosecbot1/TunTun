# Independent child-memory saved-execution audit

**Saved execution + final 86-pin verdict: ACCEPT.** No evidence blocker was found. This is a bounded audit of saved artifacts and live source pins; tests, imports, static checks, modeled controls and native execution were not rerun.

## Reviewed source and reviews

Fresh SHA-256 reads confirm:

| Item | SHA-256 / size |
| --- | --- |
| Actual `tests/integration/storage/test_owner_approval_evidence_producers.py` | `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`, 74,882 bytes |
| `approval-child-memory-exact-review.md` | `8d57e186653003f0c8c21827bbf55d44d5a888de154ca1d521e666574cef1f0c` |
| `approval-child-memory-applied-review.md` | `a20e1860bb5dc7dee7b5801b4710e3e901110f7e4469e05013da457970756780` |

The exact and applied reviews accept the full child-memory source shape and preserve their explicit evidence limits. This execution audit does not broaden those reviews.

## Saved native evidence

`approval-child-memory-final52.json` SHA-256 `1089c63206b20d2d5b876d0a147a9dda4eab8e67c5115fd12c622bfdf5b88091` contains **22 named selectors, all unique**. Exactly 21 select the 21 test definitions present in the producer source, with no missing or extra producer definition; the remaining selector is the existing identity services-only regression. The saved AST inventory reports the producer's 21 definitions expand to **51 accepted producer cases**, and the services-only source has one indirect phase value, giving **51 producer + 1 existing services-only = 52**.

Final terminal `b6acf4`, session `69135`, is exit 0. Its progress line has exactly 52 case dots and its summary is `52 passed, 2 warnings in 24.64s`. The capture has exactly two warning entries: LangChain's pending `allowed_objects` default change and pytest's already-imported `tests.owner_lockout_support` assertion-rewrite warning.

`approval-child-memory-focus2.json` SHA-256 `36d56d900fd040bf33f06dad8e6a51a29db1ed115a207a465cbc0adc43a57961` contains the single child-memory producer selector, which is an exact subset of final52 and expands over `profile_class=("k2", "n1")`. Terminal `f4a9f5`, session `31816`, is exit 0; its progress line has exactly two case dots and its summary is `2 passed, 2 warnings in 1.86s`.

Source inspection confirms every producer test definition now has an indirect `lockout_case` parameter using one of the actual accepted phases `action_evidence`, `guest_identity_services_only_inputs`, or `guest_identity_base`. No test definition consumes the retained legacy `production` fixture or imported `child_runtime` fixture. The same-name legacy helper aliases remain imports/exports but are not test consumers.

## Saved structural, static and modeled-control evidence

All four saved groups are terminal with exit 0:

- `approval-child-memory-ast.json` SHA-256 `aee841e3d6a9dc22ea8235525fee5785207d8c028e97cbfbbb010e7f4fd2c024`, terminal `db6407`: 32 unchanged named nodes, four expected added helpers, original read oracles AST-identical, normalized seed identical, exact 16 receipt INSERT arguments/SQL, genuine route/turn/receipt and mapper preservation, full identity enabled, no async in the receipt wrapper, and the 21-definition/51-case/two-focused-case inventory.
- `approval-child-memory-ruff.json` SHA-256 `dc9c4d74efbcbd4b17a78f42eddae6397d8498b16356d2e64fb49baaad0c37fd`, terminal `5d24e5`: `All checks passed!`.
- `approval-child-memory-format.json` SHA-256 `2ec3873e0829b91871cc388a247245f2c7e5340c612dd23f0dc4a18b0c9c0939`, terminal `197eb8`: `1 file already formatted`.
- `approval-child-memory-flow-control.json` SHA-256 `305385a0a8699124fafe060126ce46a9319280eb226c52c597eb91d56bcd6314`, terminal `cb9acf`: exactly eight modeled cases, all preserving the primary; expected cleanup failures become sticky. The artifact explicitly records `native_acceptance: false` and limits itself to AST-extracted modeled behavior with no native/SQLCipher imports or database acceptance. These eight cases are therefore **modeled control only, not native coverage**.

Together with final52 and focus2, every saved ROOT execution/check group reviewed here is terminal and exit 0. This authenticates the saved results; it is not a fresh execution claim.

## Final 86-pin manifest

`approval-child-memory-final86-manifest.json` SHA-256 `3902470383fc8a7063e98d4541f333646cb4771e066a379a2822ce1e0ed9f4b8` has identical 86-path before/after keysets. Fresh SHA-256 reads of all 86 actual paths match every saved `after` value with zero mismatches. Recomputing before versus after yields exactly one delta, `tests/integration/storage/test_owner_approval_evidence_producers.py`, and exactly **85 unchanged** paths. The live producer hash is the exact final source pin `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.

## Boundary

No Python command, import, static checker, modeled-control script, runtime/native test, Git command or source change was performed by this auditor. Activity was limited to source/JSON/Markdown reads, JavaScript, SHA-256 calculation and creation of this Markdown report. The saved evidence proves neither additional native branches beyond the 52 selected cases nor broader suite, HTTP, installed/home, provider-dispatch, authenticated-consent, qualified-family, child-approval, clean foreign-key, hardware or deployment readiness.
