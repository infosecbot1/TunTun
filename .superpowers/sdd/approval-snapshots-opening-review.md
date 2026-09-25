# Independent opening-snapshot SPEC and QUALITY review

**SPEC: ACCEPT. QUALITY: ACCEPT.** No blocking source finding was identified in the complete proposal. This accepts the proposed two-test migration shape for application and bounded verification; it does not claim that the proposal has been applied or that imports, static checks, collection, SQLCipher, native execution or runtime acceptance pass.

Reviewed complete proposal `approval-snapshots-opening-proposal.md`, SHA-256 `d1a8a0c22a8d67535704b67c3edadb290546f00c76b1279f3f7d671321d9f4f6`, against the complete original opening tests and helpers in `tests/integration/storage/test_owner_approval_snapshots.py`, SHA-256 `5a6fbbcb6c8b976d710376b1c416b910908063896c7d6b6a7b50a239ea2dc356`. Also read the actual accepted composition/attachment helpers and the live custody, selection, snapshot-loading, authentication, staging and async-UoW implementations. Fresh supporting pins were producer `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`, lockout support `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`, and custody `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

## Exact two-test preservation

The proposed replacements retain the original module async mark and add one indirect `guest_identity_services_only_inputs` value to each definition, so the two original definitions remain exactly two cases. The plugin declaration exposes the already existing accepted fixture when this module is selected alone; it does not define or mutate a phase.

Independent text extraction finds **20 original assert statements and 20 proposed assert statements with identical assertion heads and operands**: five in the empty snapshot and fifteen in the staged action/memory snapshot. The complete multiline verified-request-ID set is also unchanged. The empty case therefore retains the exact evidence tuple, exact nine-element zero selection, empty supports, and empty verified requests/decisions. The mixed case retains all source-table, evidence-count, request-ID, exact UUID/int/datetime/UTC/bytes/None type, selection, support and verified-ID obligations.

The proposed action helper copies the original context/draft/stage path and changes only the attachment entry point to the accepted owned helper. Its default input remains `kind="sensitive_change"`; as in the original source, `_action` resolves that fallback to the same `TimerCreateActionDraft` with `action_name="timer.create"`. The memory helper is reused byte-for-byte and still creates the same default create draft before invoking the public memory stage. No assertion is weakened to accommodate the fixture migration.

## Accepted composition, authority and staging

The selected guest phase is yielded after the sole base factory and offline scope authority exist, but before accounting, identity/action facades, registrations or originals. It deliberately skips the legacy owner seed. The existing `_accepted_action_memory_production` then verifies that exact state, reuses the same factory/scope authority/clock/keys, installs the real budget/accounting facades, builds full identity with `action_authorities_installed=True`, and builds the actual action-memory runtime. Its facade, signal, authentication, consent and mutation-scope identity checks occur before the existing generation-seven household/owner/device/session seed is committed through the same factory.

The action path issues the genuine local source receipt in an `owner_original`, commits it, proves committed exit/release, attaches that exact receipt through real provenance, and calls the public action stage. The public action service validates provenance and policy, authenticates the current subject and writes the request plus approval evidence in its own committed UoW. The unchanged memory path calls the public local-memory stage, which validates exact draft/context scope, loads the actual profile and writes its request/evidence in its own committed UoW. The two stage operations retain their original order and independent transaction boundaries.

No proposal code allocates an engine or second factory, replaces keys or clocks, reopens registration, creates an owner/lease/finalizer, changes authority policy, or edits production code. Retained legacy fixture/helper imports remain available for the other 19 snapshot definitions; these two replacements no longer consume the legacy `production` fixture. The independent direct-memory composition work is outside and untouched by this proposal.

## Snapshot selection, SQL and authentication

The accepted reader opens exactly one custody-owned original and performs exactly two native callbacks on it, in the original order: `load_approval_evidence_data`, followed by `load_approval_support_data`. The first loader still selects scoped action and memory candidates plus bounded request/event evidence, converts every row to validated typed scalar fields, and returns only the household, observation time and immutable row tuples. No SQLAlchemy Row, Result, connection or UoW crosses the callback boundary.

Between callbacks, `approval_history_snapshot_from_data` validates the source shape and `approval_history_support_selection` performs actual request-evidence authentication with the unchanged deterministic task identity key material, checks candidate relationships, and constructs the same nine-element bounded support selection. After support loading, the proposal rebuilds the combined snapshot and calls the real `verify_approval_history`, preserving its authentication, relationship and support validation. `verify=False` retains the original snapshot-return behavior, though both migrated tests use verification.

For the empty case, the accepted seed adds no approval candidate/evidence rows, so the exact empty assertions remain meaningful rather than being fabricated. For the mixed case, the real action and memory public stages yield the same action, memory and two request-evidence rows. Only the action request enters the action support vector; absent prepared/claim/receipt/grant/enrollment references leave supports empty, while final verification contains both request IDs. No unsigned-envelope shortcut, fake authenticator, synthetic proposal row or substituted support baseline is introduced.

## Transaction and custody quality

The reader's `finally` unconditionally attempts rollback for load, selection, support and verification failures, preserving the original rollback behavior. Moving the return after `owner_original` exit is a sound tightening: successful return now requires a real `rolled_back` transaction outcome, completed SQL exit and terminal original release. The existing `owner_original` remains the sole cleanup authority and retains same-task exit/close/release failures in custody; the proposal neither adds a competing close nor clears diagnostics.

Each test runs one tracked canonical exercise. Composition/seed, provenance attachment, public stages and reader all execute on that worker and the same registered factory. `_canonical_sql` and `owner_original` open owned originals on the current tracked worker; they do not create nested canonical workers. After worker settlement, `require_owner_observation` checks all originals, native/path registrations and SQLAlchemy connections before the test returns. Runtime/draft/snapshot objects remain local to the exercise, and the tests return no factory or native handle across worker ownership.

The proposal preserves the accepted case clock throughout. Both original cases use runtime-relative times and contain no fixed-date oracle, so no clock translation, rewind or second operational clock is required.

## Scope and evidence boundary

The proposal is restricted to additive imports/plugin registration, two accepted-local helpers and replacement of the first two test definitions. The other 19 snapshot definitions and their legacy helpers/fixture consumers remain source-unchanged. It adds no owner, factory, authority, production policy, provider dispatch, child/family, foreign-key manipulation, HTTP or installed/home capability.

Reviewer activity was limited to shell source/Markdown reads, JavaScript text comparison, SHA-256 checks and this Markdown report. No Python command, import, static checker, collection, native/runtime test, Git command or source edit was performed. ROOT still must apply the exact proposal and obtain its authorized structural/static and native evidence before claiming implementation or runtime acceptance.

## Applied-source addendum

**Applied SPEC: ACCEPT. Applied QUALITY: ACCEPT.** No blocking applied-source finding was identified. The actual snapshot module is SHA-256 `c6bd6da06cd46ba55f0b34bf0be2ceabb3224419bf1b742e28400fb0c022a493`, 47,267 bytes. The complete beforeimage `/private/tmp/tuntun-direct-composition.SPfLAR/snapshot-before.txt` freshly matches the reviewed baseline SHA-256 `5a6fbbcb6c8b976d710376b1c416b910908063896c7d6b6a7b50a239ea2dc356`.

I read the full ordinary beforeimage-to-actual diff and independently reconstructed the entire actual file from that beforeimage plus the four Python blocks in proposal `d1a8a0c22a8d67535704b67c3edadb290546f00c76b1279f3f7d671321d9f4f6`. After exactly the following two non-semantic normalizations, the reconstruction equals the actual file byte-for-byte at all 47,267 bytes:

1. Combine `_accepted_action_attach` and `_accepted_action_memory_production` into the existing import block from `test_owner_approval_evidence_producers`, instead of adding a second block from the same module.
2. Remove one surplus blank line between `_accepted_snapshot_stage_action` and `_accepted_snapshot_read`.

There is no third deviation. The complete applied change is therefore restricted to the reviewed additive custody/support imports, the two accepted helper imports, plugin declaration, two accepted-local helpers, and the two opening definition replacements. The legacy `_stage_action`, `_read`, production/head-engine fixture exports, remaining helpers and all later snapshot definitions remain textually present and unchanged in the full ordinary diff.

The applied empty definition retains its five exact assertions. The applied mixed definition retains its fifteen exact assertions, including the multiline verified request-ID set. Both select the single accepted guest-services input, compose through `_accepted_action_memory_production` inside one tracked canonical worker, and perform the explicit post-settlement owner observation. The applied action helper still uses the same default input and real accepted provenance attachment before the public action stage; the unchanged memory helper still invokes the public memory stage. The applied reader has the reviewed one-owned-original/two-callback order, authenticated selection between callbacks, unconditional rollback, post-exit rolled-back outcome and terminal-release assertions, and return only after ownership exit.

Accordingly, every semantic finding and evidence boundary in the complete review above carries forward to the actual source. Application adds no engine, factory, authority, owner, lease, finalizer, production-policy change, native-value escape or cleanup path. ROOT separately reported AST `24113f`, Ruff `466b4e` and format `efbc18`; this source-only reviewer did not execute or independently substitute for those checks. Native results were still in progress and are not inferred by this addendum.
