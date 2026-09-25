# Guest bootstrap five — independent source review

2026-09-25. **No source blocker found in the complete five-definition proposal**, conditional on ROOT applying and verifying the separately reviewed `guest_identity_base` fixture. This is source-only review, not runtime acceptance. No Python/import/runtime/native/Git operation was run.

Read all of `guest-bootstrap-delta.md`, all five original bodies in `tests/integration/identity/test_profile_consent_migration.py`, their unchanged seed/presenter/responder helpers, `_canonical_await`/`_canonical_sql`, the actual recursive worker-result inspector, and real guest bootstrap/consent service sequence and commit paths.

## Preserved oracles

| Original case | Preservation finding |
| --- | --- |
| Three-purpose success | Same household/device/session/presentation inputs, sequence 42/43/44, final device sequence 44, STT/reasoning/TTS order, responder/result challenge IDs and presentation IDs. Actual consent evidence receipt IDs and all three consumed-challenge denials remain. All original event columns, HMAC string length/distinctness, exact receipt set, literal global `subject_count == 0`, and bounded persisted prompt-text privacy assertion remain unchanged. |
| Decline | Same three synthetic presentation rows, `raw-family-name` response, anchored `^guest_disclosure_declined$`, absent cause, no raw response in public error, presenter stopping after STT, and exact global counts `(3, 1, 0)`. |
| One live challenge | Same first successful STT issue, reasoning issue denied while STT remains open, actual STT acceptance, subsequent successful reasoning issue, and exact second-purpose assertion. |
| Presentation replay | Same first successful issue and acceptance before retrying the identical presentation at explicit `now + timedelta(seconds=1)`; same replay error. |
| Mid-sequence failure | Same correctly linked first STT presentation, wrong-device second reasoning presentation, and third TTS presentation. Same actual presentation-mismatch error and exact ordered final lists: only accepted STT challenge and only its granted receipt referencing the first presentation. |

Every original assertion remains; the added phase/factory/service identity assertions are boundary checks, not replacements. Readback SELECT columns, WHERE clauses and ORDER BY clauses remain the same. This proposal adds no matrix case. It leaves neighboring tests and shared helpers unchanged.

## Worker boundary and ownership

Each definition schedules exactly one `_canonical_await(case.factory, exercise())`. Every explicit SQL operation occurs through `_canonical_sql` inside that tracked exercise: seeds use `commit=True`; reads use its rollback path. `_canonical_sql` invokes real `owner_original`, checks the committed/rolled-back outcome, exit completion and terminal release. Real guest services allocate their own sequential originals from the same already-observed factory. The exercise returns `None`; no result object or resource is carried out by an added deferred return.

The success reader converts both result sets using `dict(row._mapping)` **inside** the synchronous callback and returns lists of those dictionaries plus scalar counts/sequence. The partial-success reader likewise returns lists of materialized dictionaries; decline returns only three scalar integers. The selected columns contain plain strings, integers and `None`, and the enclosing return containers are exact built-in tuples/lists/dicts. No `Row`, `RowMapping`, result iterator, generator, cursor or connection escapes `run_sync`. This addresses the previously observed rejected-Row adapter bug without modifying the production guard.

One tracked exercise is not an encompassing SQL transaction: each call retains its real service-owned transaction. In particular `accept_challenge` commits a denied challenge before raising on a non-affirmative response; the bootstrap coordinator sequentially issues and accepts each purpose, using its trusted clock on each step. The first successful STT receipt therefore remains committed when the second presentation fails validation. No outer transaction, mocked error, patched receipt, manual rollback or close changes those semantics.

The replacements remove only their old per-test builder/engine access and `finally: aclose()` ownership. They use the existing fixture's exact services, clock and signer/audit keys, introduce no factory/engine/reopen/registration, and leave the existing fixture finalizer as the sole resource owner. The explicit replay offset remains unchanged, with no fake-clock advance introduced.

## Empty baseline and provenance

The new fixture view must return before canonical owner credential seeding/reconciliation and skip its synthetic household/owner seed. The tests still invoke `_insert_guest_device_context`, which creates their original household and Reachy-labelled synthetic device; they do not depend on a supplied owner/household. The literal global empty-subject assertion is essential and is not filtered, offset or weakened. Global guest-table counts also retain their original meaning only with the empty guest baseline.

These five tests use synthetic historical presentation rows: their `payload_hmac_b64` is the existing fixture encoding of presentation UUID bytes, not a verified Reachy signature. The unchanged presenter/responder are test inputs. Real guest challenge/receipt HMAC generation and validation, exact presentation/session checks, audit operations and commit behavior remain in the production services. The proposal correctly makes no attended-device, signed-ingress, WebAuthn, family grant, recovery qualification or installed-home claim.

The shared full-builder helper remains necessary for the 15 external signed-ingress test consumers. These five replacements alone remove five in-module helper uses; concurrent five-case edits must be counted separately. Neither helper deletion nor whole-module native execution follows from this review.

## Remaining ROOT obligations

Review the applied source and exact fixture boundary, execute only the already-selected five original nodes through the accepted bounded native-alone supervisor, retain actual terminal exit and positive custody cleanup, and record final statics/source preservation. This review author has not observed a runtime result for these replacements and does not claim they pass.
