# Legacy metadata helper retirement — independent applied review

**Spec: ACCEPT. Quality: ACCEPT for the single dead-helper deletion only.** No unrelated source difference was found. ROOT's fresh regression was running when review was requested; no runtime outcome is inferred here.

Verified source pins:

- Beforeimage `/private/tmp/tuntun-metadata-retirement.wznayJ/before.py`: `090e2de800bfd33e4abb93ddab0960277e24ff66549316c4458575a0284203f1`, **68,059 characters**.
- Current `tests/integration/storage/test_owner_metadata_views.py`: **`279000366f39aea141c50f7c8c97b6d3337d24fa7b2f6634ea61a24d89af5f1d`**, **65,261 characters**.
- Reviewed deletion proposal: `d657552f9831275458f7a0a82fe609c37425710b3d5c873b429a049e10e25941`.

Independent JavaScript text extraction found one span from `def _enrollment(` through its two separating blank lines before `async def _accepted_enrollment(`. It is **2,798 characters / 75 lines: 73 function lines plus two separators**. The removed span exactly equals every deletion line in the reviewed proposal hunk. Removing precisely that span from the complete beforeimage yields the **entire current file byte-for-byte**. The sole exact-token `_enrollment` occurrence becomes zero; no replacement helper, import edit or formatter successor is hidden in the result.

Consequently every other import, annotation, helper, fixture, test, SQL value and assertion remains unchanged, including `_accepted_profile`, `_accepted_enrollment`, `Clock`, `Runtime`, decorated legacy `runtime` and its existing finalizer, synchronous `_profile`, `_metadata_sql(rt: Runtime)`, the accepted fixture alias, and genuine persona/enrollment coverage. This deletion resolves the old enrollment seed duplication without retiring the still-used legacy fixture or altering a current native lifetime.

Fresh read-only source search still finds the same five importing modules. Their SHA-256 hashes independently match the proposal's external-source pins: overview views `ee319387...`, overview snapshots `e980a9ab...`, overview HTTP `fdb0b7cf...`, search HTTP `5971e99e...`, and search views `118106bc...`. Both legacy `metadata_runtime` aliases remain intact. The retained names and imports needed by their Clock/profile/fixture uses are unchanged. No external Python source was modified by this patch, and no current alias/direct import of the removed helper was found in the bounded repository search.

This is source preservation, not proof that those external legacy runtimes are safe or passing. Their migrations remain separate; the full-builder count and whole shared legacy lifetime do not disappear because this unreferenced function was removed. ROOT-reported static outcomes are separate execution evidence; this reviewer ran no Python/import/static/test/native command, Git/network action or source edit. Only read-only source/hash inspection, JavaScript text comparison and this Markdown artifact were performed.
