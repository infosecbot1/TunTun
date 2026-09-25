# Independent review: memory singleton v2

**Spec: ACCEPT. Code quality/source API readiness: ACCEPT.** No remaining actionable source blocker found for the complete successor `approval-memory-singleton-custody-proposal-v2.md`, SHA-256 `9079b89e92a7a342d86903b7144855509a4184d65fec47f69fa7a875af1b04d5`, against baseline target `7af4594814f1403b309ba63096e04f4e814c8c29469fd705a0ea629f22f39c04`. This is source acceptance for one singleton, not native/collection/static acceptance or approval of the mixed module. No Python/import/runtime/static/native operation or source edit was performed.

## R1 resolution

The prior review `approval-memory-singleton-custody-review.md` (`c5f28f0e`) remains the correct blocked verdict for v1. The 25-byte literal label cannot satisfy the accepted facade's real `Profile` model minimum of 28 bytes.

V2 makes exactly ROOT's approved correction: construct real `ProfileCrypto` with `case.keys.profile.root_key` and matching key ID; precompute sealed bytes for **both** original subject UUIDs, using the original household UUID, profile version 1 and original plaintext `memory-test-subject-label`; insert the corresponding bytes in the existing seed tuple. No padding, fake facade, model bypass, synthetic decrypt success or changed authority path is introduced. No statement that those ciphertext bytes are identical to the legacy literal survives in v2.

Actual `ProfileCrypto.seal_display_label` binds the record context to the original household/subject/version, `subjects`, schema `1.0`, and `profile-display-label`. Its real `RecordCipher` generates the data-encryption key and nonces, encrypts/wraps with AEAD, and returns the structured envelope. These constructor/encryption operations do not open SQL, allocate a UOW/factory or alter fixture clock/authority. The two precomputed UUID-to-bytes values are consumed inside the callback; neither crypto object nor SQL object is returned through the worker boundary.

ROOT's retained pure contract control `approval-memory-label-contract-control.json` records actual terminal `ce2248`, exit 0: both old labels fail only the model's `bytes_too_short`, and real sealed labels validate and decrypt to the original string. That control uses representative UUIDs and real key material/adapter/model, not the installed database; v2's exact original IDs/version arguments were independently checked in source. The control is not native evidence for this singleton, and I did not rerun it.

## Independent preservation checks

- Full source/Markdown read completed. Read-only JavaScript reconstruction gives **45,353 candidate characters** from the **43,082-character baseline**, with a **3,279-character** complete replacement including final newline. Reversing only the specified imports and final definition recovers the entire original file exactly. All preceding definitions, the accepted action singleton, mixed fixture and shared helpers remain unchanged.
- The complete **1,359-character seed** matches the original after only `memory_support.` qualification and normalization of `sealed_labels[subject_id]` back to the old label literal. Thus IDs, SQL/order/placeholders, household label/timezone, two adult rows, all nulls/guardian fields, consent bytes, active/generation/version fields and fixed timestamps are unchanged. The only semantic seed change is the explicitly approved two encrypted-label values.
- The complete **790-character stage/read/assert/rollback block** matches exactly. There is one actual `stage_in_uow` call, the two original SELECTs/parameters/assertions, and one rollback in the same original. Setup commits once beforehand; proposal/request evidence does not commit.
- Fixed `_Clock()`, `_draft()` and `_context()` remain real unchanged helper calls. Repository/service share that original-time clock; there is no `case.clock` reference, rewind, advance or substitution. The approved real `profiles.get_scoped` model-reconstruction path remains installed and untouched.
- Imports add the exact repository/crypto classes and an alias to the already-imported memory module. Only the three no-longer-used fixture/factory/repository import entries are removed; all other imports remain. The import hunk's full surrounding context is unambiguous, even though the child-memory module has two separate import statements. Existing explicit/alias consumer checks from the prior review remain applicable.
- Prior constructor and custody checks remain valid: real repository/service collaborators allocate no extra factory or SQL original during construction; one canonical worker owns sequential setup and staging originals; callbacks return None/tuple/scalar; no nested worker, native-handle escape, local factory close, registry reopening or new lifetime appears.

## Evidence limits and next gate

This still tests original adult memory staging with synthetic session/source/claim metadata, not actual source verification, authentication, memory execution/approval, child consent or family qualification. Genuine encryption resolves the profile-model prerequisite but is not a new label-decryption test. The proposal accurately preserves these limits.

Ready for ROOT's coherent application, full-file/source preservation checks, statics and exact supervised singleton selector. Any actual setup/producer/teardown failure must remain evidence; a source ACCEPT or the pure contract control must not be counted as a native pass. No broader selection or implementation is authorized by this review.

Additional crypto pins verified: `profile_crypto.py` `87d5edfd9c25b131b3cdba3749342b1c9fb24eaa34dfabf2a4c6e1bf53149cf4`; `crypto.py` `ff43da965efaa27d53979d0c738b8d56ddca974062f339938e90dbecfceaf048`. Remaining unchanged helper/service/fixture pins are recorded in the complete successor and prior review.

## Formatting-only successor

The initially reviewed `a1f1dbe7` successor used a three-line `ProfileCrypto` constructor. Final `9079b89e` collapses only that constructor to one line and corrects its reconstruction counts from 45,367/3,293 to 45,353/3,279, with an explanatory formatting note. Arguments and behavior are unchanged. ROOT reported candidate format terminal `f37d4c`, exit 0; I did not run it. The final applied-source and bounded execution audit is recorded separately in `approval-memory-singleton-applied-review.md`.
