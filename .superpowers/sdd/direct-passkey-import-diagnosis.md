# Direct passkey collection-cycle diagnosis

Initial reader-only run4b5ecf exit4 failed collection, before any fixture. It is NOT the planned helper setup RED.
Actual traceback: reader imports production_passkeys; that imports approval_evidence_producers; that imports owner_lockout_support; support tries to import _assertion from still-partial production_passkeys before its definitions.
ROOT inspected exact import chain55b2bc and compared working approval-evidence module, which imports owner_lockout_support before its dependent helpers. Metadata runs also reach support first through consent support. A module pytest_plugins declaration is only processed after its module executes, too late to solve this cycle.

Small test-only correction: promote the already-required support alias from the two function-local imports to the reader module's tests import group before passkey_support. Remove those two now-redundant local imports. No shared support/production/fixture change, import-time native call, plugin ordering flag, new owner or changed test oracle.
This bootstraps support first; its production_passkeys import may import approval_support, whose reference back to partial support is a module alias only and has no eager attribute use. Production_passkeys then completes its actual helper definitions before support imports their named symbols. Existing accepted import path is reused, not a fake sys.modules stub.
Expected next observation: standalone selected positive collects, fixture performs accepted seeds, then exact missing third-helper custody keyword raises TypeError with terminal accepted cleanup. Do not treat mere collection success as product behavior verification.
