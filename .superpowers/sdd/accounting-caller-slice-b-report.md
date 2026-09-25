# Accounting constructor caller slice B — source-only handoff

Date: 2026-09-23

## Frozen artifacts

- Exact dirty-before review diff: `.superpowers/sdd/accounting-caller-slice-b-review.diff`
- Review diff SHA-256: `3461d6c8518e5dcd470e3845ea1966f6e9f75b7d98db2c62c16bd03e385932b5`
- Immutable before copies: `.superpowers/sdd/accounting-caller-slice-b-before/` using each repository-relative source path.
- The twelve assigned caller paths, before copies, review diff, and this report are frozen at handoff.

## Exact before and final hashes

| Path | Before SHA-256 | Final SHA-256 |
| --- | --- | --- |
| `tests/integration/storage/test_owner_consent_views.py` | `f8fded859033af0c7d3c0afedda6aa85a71ffbe63aa71ad61a0b258d495a3b17` | `3334074832296b367f7e2caffa98d0e893edd28c451ad8d4ed6c6be7eea9fdb4` |
| `tests/integration/storage/test_owner_memory_mutations.py` | `69623d13378f306be4eeb139d930e8802c42b43dc5803bc9ee3613db78cd8bb5` | `50d0b9444991319626c34118a293ae48c53c233550ed81867b6ecdc57f3e6405` |
| `tests/integration/storage/test_owner_metadata_views.py` | `9a86f611db2cfebaf027e69d223b75c08976948ef64c525434fe18e1c8dcccdb` | `119f7013087ccc0a3ca4455dee83d9cfc73e99d998516c9bd6452a6e2fa26cf7` |
| `tests/integration/storage/test_owner_profile_mutations.py` | `717f2e4e0c1ec548c2842c39181aad1cfede087fa0045861f1956e4f10b82cc5` | `d06eb9572cc23d0a0105fec5d193e182b8d0f4ebb15a40f1a0bb082ed6a060af` |
| `tests/integration/storage/test_owner_profile_results.py` | `ee55ecebabbed3b3782bbbf9e0df6e75a58e5bea027415b76d6a6f5ee1b4c385` | `07c021d94ea75705bb5e415b4433263987b8c09f7ab8447af99101e525a1204c` |
| `tests/integration/storage/test_owner_read_runtime.py` | `d497614ddb7cd292c56bd1345e7a1d5df0d17afc957a24cbfc490b497aba34cd` | `5d910ff0a76fbd2750a405fa57e5668572c4eceb58852c2f409c8c799067521c` |
| `tests/integration/storage/test_owner_recovery_runtime.py` | `ab7eac3ea12a852ad6b2073fdacacf8f615fe3ef3a00b7e2f92dab9b1cab97da` | `fd6439c822827d15f5d74c379b4534f4825a57b793268e8363baf6c1ba2b64ef` |
| `tests/integration/storage/test_production_owner_passkeys.py` | `0e53f573adbb0e2bb15d5afd56fbf1162473f8cb0daf8c394a456639f6b963ff` | `053f5e5c750df93d2deca78f7b547c4b1caa6420d65a5144498c98f46e3621ed` |
| `tests/integration/storage/test_profile_persona_version_coherence.py` | `2f6df00efcecf6858053385ca87981d91b792d650223d207d164a8233022cc31` | `6a32958791de957d4617c88a0816293d07fb7d96f2cfb5e069de0646280376e9` |
| `tests/integration/test_owner_provider_budget_http.py` | `46c96168d2377a1328f857fbc53013b00598dfe88ed953255d54a4c83540031a` | `4b781e5167357becbe9a1cd2f5f169044fdb7878367ab0e16c94706d0eff248a` |
| `tests/security/test_persisted_suppression_receipts.py` | `cb015c9edc979a19d220b54ad7218506b5249ea9c9c91da843dc94160c4cd83f` | `bc9ff5b2d18138c0f9b43df3d2444fe9e8f4bc815cbb5fb3f9c9deb42465133c` |
| `tests/security/test_recovery.py` | `1b9a636b8a1dd52c8476b308c0f5e6bad7d81427035e730ca5d4dfa1ee7f8bdc` | `9ab1dfc00fab735ebc4414c5fcc6c018f092831be555502ccbd795cfb68efeac` |

Every before-copy hash was verified equal to its owned source immediately before caller edits.

## Caller inventory and transformation

- Updated 15 full `build_task1_identity_container(...)` call sites across the twelve assigned paths.
- Replaced 13 matching full-runtime factory constructions with tuple-unpack from `build_test_task1_accounting_factory(...)` and passed each returned guard only to the identity builder bound to that exact factory.
- `test_owner_consent_views.py` consumes the metadata runtime's factory, so `test_owner_metadata_views.py` now constructs that runtime with the accounting helper, retains its matching guard, and the consent caller threads that same guard. No late facade registration or private-facade lookup was added.
- `test_owner_metadata_views.py` similarly reuses its retained matching guard for both later full identity constructions, while registration still occurs at the fixture's initial factory creation before its first UoW.
- Preserved clock/key objects, existing keywords, authority assertions, and factory cleanup.
- Removed the base-factory import only from paths with no remaining base-only use.
- Preserved the four base-only `build_task1_sqlcipher_uow_factory(...)` constructions in `tests/security/test_recovery.py`; they build repository/service-only objects and do not construct a full identity container.

## Unresolved cases

None in the assigned slice. No negative absent-facade or intentionally invalid full-container construction was found among these callers.

## Source-only limit

This lane performed mechanical dependency wiring only. No production/helper source, prior deletion-integrity source, or unassigned test was changed. No Python/application import, pytest, static analysis, SQL execution, Node, network, provider, device, credential, installed-state, Git, or external action was run. Runtime behavior and combined accounting acceptance remain with the primary implementation owner.
