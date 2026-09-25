# Release-script fixture and root-format delta — independent source review

2026-09-23. Reviewer: /root/profile_search_cleanup_implementation.
SOURCE-ONLY review. No Python/import/pytest/Ruff/mypy/SQL/Node was executed.
Root retains sole runtime.

## Verdict

- Critical: **0**
- Important: **0**
- Minor: **0**

No actionable defect found in the bounded fixture/root-format delta. The
replacement fixture and all three composition database sections are consistent
with the existing real full-head SQLCipher harness. Existing assertions,
negative checks and cleanup behavior are preserved in the authenticated delta.
Root formatting is semantics-neutral.

No source correction requested. This is NOT an independent runtime/static PASS,
not whole-script typing acceptance, and not release/Phase1 acceptance. The held
jsonschema typing dependency remains open. Original full-source typing review
is not reopened or redesigned by this delta review.

## Scope and authenticated inputs

Reviewed complete root-format diff and cumulative fixture v2 diff8ea3bc, complete
v2 report/typing brief/original independent review54f6d7, and type-contract design
d36529. Exact input hashes verifiedfdcb5e:

| Input | SHA256 |
| --- | --- |
| release-script-typing-root-format.diff | 71673e58ceee4ca90f6917f4cc2c3dfc1cd744bf719d11a4018ae9786ffd9f89 |
| release-script-fixture-correction-v2.diff | d20c40b12ef41113db252d057412f0c09d0ea390f36657d526939cb758dab6dc |
| release-script-fixture-correction-v2-report.md | e3809d481a8d487722261cf336c0e59bf9257747e164c01afd5f15fd696d7b60 |
| release-script-typing-independent-review.md | cc05f7ec71870b306b29177978d5fffee771a9f31426a8148a074164d97d05cd |

All paths in this report are relative to the existing
live-cloud-production-composition worktree unless described otherwise.

Fixture exact before/current pairs, also verifiedfdcb5e:

| File | Before SHA256 | Current SHA256 |
| --- | --- | --- |
| tests/acceptance/test_release_action_approval.py | 270742a0cde5e57c40f293b89e51d903792af14d28b9e0750882bfb60416ffbb | 711f1390a1a32b711e6cae5d116f2f7af8b7e77a452ce004bba65ba3804bbc72 |
| tests/acceptance/test_release_ceremony_family_actions.py | 941a5a662c52cc05d05780df7ef5afdbb36e4840f546729ed60ff06ba38c17a8 | fb65e1b6222121a108009e1937fa0f161c44a34e2d17d9b3216fd15085f38bf2 |

Before files are under .superpowers/sdd/release-script-fixture-before/ with the
same relative suffixes. Independently regenerated both complete labeled unified
diffs using read-only diff and compared their concatenation to the supplied v2
artifact in orchestration text. The artifact equals the regenerated result plus
exactly ONE final LF:9013 versus9012 characters, first difference at EOF9012.
All labels, context, removed/added lines and hunk boundaries match exactly.
This harmless artifact trailing blank line is recorded transparently, not
classified as a source finding or hidden as a byte-for-byte identical diff.

The four-part root-format diff was independently regenerated EXACTLY, including
its complete text and labels. For its acceptance-test endpoint, the formatter's
after-image is the fixture-before image above; current acceptance source then
adds the authenticated fixture delta. For three script endpoints it is the
actual current script. This establishes the intended two-step provenance chain.

Format before hashes, under release-script-typing-format-before/, verified3f419f:
- record_family_stage.py:
  fc097920d2ca5e472f75a1a9b4afe3f063d5687191d0c7066d89777534954875
- approve_family_review.py:
  e465265f392895b8aff598d749b8f54293ccd66d6a3ad774c1f8f2c48e5770a7
- approve_p1r0.py:
  1dca483c158897f4854fff48f24628b17fe4342732a577dc18c50d9f16c39863
- test_release_action_approval.py:
  dad33fbdedf9ff35a166dc6b6361afbcbb4e36960d43f4de4ffa39248f1a8e84

Current formatted script hashes3f419f:
- scripts/record_family_stage.py:
  dcdf011cd80883a09c52d1b9d723165ae62bd1f8e35424d99289762683d8a270
- scripts/approve_family_review.py:
  b2b93106da9716a666f5aebba9f1cee1290dc752f5e458df28386729eefd09ba
- scripts/approve_p1r0.py:
  9eac04827ac5ad769f228f460952250e292f9af653904b874d847b000e1aaeaf

## Fixture replacement evidence

Read the complete action-approval current module2c0a0d, composition current
sourcebcf2e6 and its truncated central cleanup/result range separately16a878,
the exact old composition setup75bd59, and all authenticated before/current
differences. Inspected actual reused fixture/environment3b881b and synthetic
constant declarationb0ac63.

The old fixture in tests/identity_support.py:3805 (873b3c) constructs a plain
SQLite engine and applies the bounded identity migration helper. Its name does
not establish encrypted full-head coverage. The new explicit fixture import is
tests.integration.actions.test_external_execution.head_sqlcipher_engine,
defined at424:
- function-scoped tmp_path/private directory with mode0700;
- real Config("apps/core/alembic.ini"), SQLCipher path and _SQLCIPHER_KEY;
- actual command.upgrade(config,"head");
- create_sqlcipher_engine(db_path,_SQLCIPHER_KEY);
- yield the real sqlalchemy Engine, finally engine.dispose().

_SQLCIPHER_KEY is the existing deterministic bytes(range(32)) at source100.
No new global fixture or production migration code is edited. Both modules
explicitly re-export that fixture in its own import block, preserving pytest
fixture discovery and formatter structure.

Action-approval tests replace only the requested engine fixture/type and engine
access. The owner-authority deletion negative test still operates on that same
engine. All existing assertions and exception expectations remain unchanged:
substituted binding/receipt/purpose, wrong candidate, missing current owner,
wrong provider/reason (both family and P1R0), consumed-at rather than wall time,
idempotent close, fail-closed after close, and async close after sync verify.
The twelve malformed-role constructor cases are untouched. The full
_executed_release_authority authentication/claim/receipt helper and close helpers
remain outside the fixture delta, not replaced with mocks or fabricated success.

## Same database and static synthetic key in all three sections

Composition test lines276–335 obtains the actual main file from read-only
PRAGMA database_list on the fixture connection and requires exactly one main
row. This is necessary because the SQLCipher creator does not supply the file
through a normal engine.url.database. It neither opens an installed database nor
guesses a path. The database is the existing function-scoped private scratch file.

The unchanged configuration helper in test_soak_thresholds.py:892–1010
(a48c6d) writes a tmp_path static_file secret provider and adds latency_approval
whenever database_path is supplied. That latency database defaults to sqlite.
The v2 assignment overwrites just latency_approval.database with common.database,
closing the remaining mixed-SQLite/SQLCipher setup error.

The test appends exactly one synthetic secret:
service=tuntun.database, account=root-v1,
value_b64=base64(_SQLCIPHER_KEY), then writes canonical fixture JSON.
The helper's existing entries are release signer/identity roots, so this exact
service/account is not duplicated. Static loader453f67 validates unique pairs,
canonical JSON, base64 and secret values; _load_secret_provider e28758 selects
static_file. The test does not choose the macos_keychain branch.

The common.database mapping contains kind=sqlcipher, exact discovered path,
key_service=tuntun.database and key_account=root-v1. Latency receives that mapping
directly; family-review and P1R0 copy common with their existing expiry settings.
All three therefore reopen the same encrypted file with the same key lookup.
The outer legacy-named kind=local_passkey_sqlite is correctly PRESERVED: actual
_build_release_runtime9d4d78 requires that outer adapter kind independently, then
dispatches on nested database.kind. Its sqlcipher branch uses the declared secret
tuple and create_sqlcipher_engine. No production branch or authorization check
changes.

All fields other than latency's nested database remain intact, including its
helper-generated expiry604800. Family expiry604800 and P1R0 expiry300 remain
unchanged. The original identity authority, candidate, signing, passkey and
evidence fixture data are preserved.

## Assertions, cleanup and format neutrality

The composition fixture hunk ends before load_evidence_schema_paths; everything
from schema/evidence construction onward is byte-identical to the before-image.
This includes:
- actual production family and P1R0 approval plus persisted re-verification;
- flow-runtime closed/factory closed assertions and dispose-after-close ==[True];
- owner/passkey assurance and exact binding checks;
- passkey-file deletion before read-only receipt reopening;
- latency-inclusive release_verification_dependencies construction;
- exact candidate/evidence hashes and synthetic signature verification;
- finally composition.close().

The other composition tests, including wrong-loop cleanup refusal, dependency
shutdown/runner failure, all-resource cleanup, concurrent aclose ordering,
untrusted artifact configuration and signer-registry path rejection, remain
outside the delta and unchanged. This review does not reinterpret preexisting
fixture lifecycle behavior as newly implemented.

Root-format hunks only join/wrap existing expressions:
- two explicit exact parser keyword calls;
- family constructor ordered or predicate, with unchanged short-circuit calls;
- P1R0 callable guard and constructor predicate, removing redundant grouping;
- the test's conditional provider expression.

No literal, operand, ordering, callable lookup, error text, annotation, branch,
await, transaction or cleanup change appears in those format hunks. Parentheses
removed there are redundant grouping, not tuple or precedence changes.
scripts/release_ceremony_composition.py still has original reviewed hash
c6cbb869a32d8cb84f11ed25c9691ac02cf8bed687461281493fd3fbcbfb00ea.

## Verification boundary and remaining holds

Runtime history here is ROOT-REPORTED, not independently executed by this
reviewer: original13 migration-schema failures; v1 affected39 passed/1 failed
from the still-plain latency database; final ten-module49330→0b2af4 terminal
189 passed, one existing warning,29.85s. Root reported Ruff/checkformat7 clean
85509f. Source-aware mypy92575 was still live at dispatch with the known held
jsonschema dependency. This report does not infer its eventual outcome or
claim all-script typing success.

The author v2 report's PREPARED/AWAITING RUNTIME heading records its historical
capture time; it is not a claim that root has not subsequently run gates.
Root retains responsibility for current terminal evidence, any later source
drift, dependency resolution and final acceptance.

Only .superpowers/sdd/release-script-fixture-independent-review.md was written,
using apply_patch. All other work was read-only source/diff/hash inspection.
No runtime handle was polled or acquired; no source edit, Git mutation, network,
install, installedDB/credentials/Keychain, provider/device action or child agent
occurred. No real release ceremony or signature operation was executed.
