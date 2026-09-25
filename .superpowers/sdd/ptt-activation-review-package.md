# PTT activation comparison task review

Base/head unchanged: f779ee813929fdcf142d4adc681d2704c83f3a09. No commits. Only this task's two clean-at-start files are included below as unstaged diff; the other dirty changes are pre-existing or independently owned.

```diff
diff --git a/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
index a11dcf2..8a87761 100644
--- a/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
+++ b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
@@ -452,31 +452,35 @@ def _trusted_time(value: object) -> datetime:
 
 
 def _required_uuid(value: object) -> UUID:
     if type(value) is not UUID or value.int == 0:
         raise PermissionError(_EVIDENCE_UNAVAILABLE)
     return value
 
 
 def _same_activation(
     expected: _CurrentOpenAISpeechActivation,
     actual: _CurrentOpenAISpeechActivation,
 ) -> bool:
     return (
         type(expected) is type(actual) is _CurrentOpenAISpeechActivation
         and hmac.compare_digest(expected.authority_id, actual.authority_id)
-        and expected == actual
+        and expected.generation == actual.generation
+        and expected.policy == actual.policy
+        and expected.stt == actual.stt
+        and expected.tts == actual.tts
+        and actual.observed_at >= expected.observed_at
     )
 
 
 class _FixedTask1IdentityKeyProvider:
     def __init__(self, keys: Task1IdentityKeyBundle) -> None:
         if type(keys) is not Task1IdentityKeyBundle:
             raise TypeError(_COMPOSITION_UNAVAILABLE)
         self._keys = keys
 
     def current_keys(self) -> Task1IdentityKeyBundle:
         return self._keys
 
 
 class _UnavailableFixedPromptSink:
     async def play_fixed_asset(
diff --git a/tests/unit/poc/test_installed_live_cloud_production.py b/tests/unit/poc/test_installed_live_cloud_production.py
index b561cad..c2772bd 100644
--- a/tests/unit/poc/test_installed_live_cloud_production.py
+++ b/tests/unit/poc/test_installed_live_cloud_production.py
@@ -289,30 +289,186 @@ async def test_current_activation_read_binds_one_atomic_pair_between_policy_read
         (
             encode_cloud_stt_activation_evidence(stt),
             encode_cloud_tts_activation_evidence(tts),
         )
     )
 
     current = await _read_current_openai_speech_activation(
         _pair_access(_Guard(policy, policy), store)
     )
 
     assert current.stt == stt
     assert current.tts == tts
     assert store.reads == 1
 
 
+@pytest.mark.asyncio
+async def test_current_activation_recheck_accepts_same_authority_with_advancing_clock() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(stt),
+            encode_cloud_tts_activation_evidence(tts),
+        )
+    )
+    access = _pair_access(_Guard(policy, policy, policy, policy), store)
+    expected = await _read_current_openai_speech_activation(access)
+
+    class LaterClock:
+        def now(self) -> datetime:
+            return NOW + timedelta(seconds=1)
+
+    access = replace(access, clock=cast(Any, LaterClock()))
+    actual = await _read_current_openai_speech_activation(access, expected=expected)
+
+    assert actual.observed_at == NOW + timedelta(seconds=1)
+    assert actual.authority_id == expected.authority_id
+    assert actual.stt == expected.stt
+    assert actual.tts == expected.tts
+    assert store.reads == 2
+
+
+@pytest.mark.asyncio
+async def test_current_activation_recheck_accepts_equal_time() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(stt),
+            encode_cloud_tts_activation_evidence(tts),
+        )
+    )
+    access = _pair_access(_Guard(policy, policy, policy, policy), store)
+    expected = await _read_current_openai_speech_activation(access)
+
+    actual = await _read_current_openai_speech_activation(access, expected=expected)
+
+    assert actual == expected
+    assert store.reads == 2
+
+
+@pytest.mark.asyncio
+async def test_current_activation_recheck_rejects_backwards_time() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(stt),
+            encode_cloud_tts_activation_evidence(tts),
+        )
+    )
+    access = _pair_access(_Guard(policy, policy, policy, policy), store)
+
+    class AdmissionClock:
+        def now(self) -> datetime:
+            return NOW + timedelta(seconds=2)
+
+    access = replace(access, clock=cast(Any, AdmissionClock()))
+    expected = await _read_current_openai_speech_activation(access)
+
+    class EarlierClock:
+        def now(self) -> datetime:
+            return NOW + timedelta(seconds=1)
+
+    access = replace(access, clock=cast(Any, EarlierClock()))
+    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
+        await _read_current_openai_speech_activation(access, expected=expected)
+
+    assert store.reads == 2
+
+
+@pytest.mark.asyncio
+async def test_current_activation_recheck_rejects_receipt_expiry() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(stt),
+            encode_cloud_tts_activation_evidence(tts),
+        )
+    )
+    access = _pair_access(_Guard(policy, policy, policy, policy), store)
+    expected = await _read_current_openai_speech_activation(access)
+
+    class ExpiryClock:
+        def now(self) -> datetime:
+            return NOW + timedelta(minutes=5)
+
+    access = replace(access, clock=cast(Any, ExpiryClock()))
+    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
+        await _read_current_openai_speech_activation(access, expected=expected)
+
+    assert store.reads == 2
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("replacement", ("pair", "policy"), ids=("pair", "policy"))
+async def test_current_activation_recheck_rejects_valid_replacement(
+    replacement: str,
+) -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    expected = await _read_current_openai_speech_activation(
+        _pair_access(
+            _Guard(policy, policy),
+            _PairStore(
+                (
+                    encode_cloud_stt_activation_evidence(stt),
+                    encode_cloud_tts_activation_evidence(tts),
+                )
+            ),
+        )
+    )
+    if replacement == "pair":
+        current_policy = policy
+        current_stt = replace(stt, receipt_id=UUID(int=201))
+        current_tts = replace(tts, receipt_id=UUID(int=202))
+    else:
+        current_policy = _policy(review_version=policy.review_version + 1)
+        current_stt, current_tts = _speech_pair(current_policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(current_stt),
+            encode_cloud_tts_activation_evidence(current_tts),
+        )
+    )
+
+    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
+        await _read_current_openai_speech_activation(
+            _pair_access(_Guard(current_policy, current_policy), store),
+            expected=expected,
+        )
+
+    assert store.reads == 1
+
+
+def test_same_activation_rejects_each_changed_authority_field() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    current = _current_openai_speech_activation(policy, stt, tts, observed_at=NOW)
+
+    for changed in (
+        replace(current, authority_id="openai-speech:" + "0" * 64),
+        replace(current, generation=current.generation + 1),
+        replace(current, policy=replace(current.policy, review_version=8)),
+        replace(current, stt=replace(current.stt, request_capture_sha256_b64=_sha(7))),
+        replace(current, tts=replace(current.tts, pcm_capture_sha256_b64=_sha(8))),
+    ):
+        assert not installed_production._same_activation(current, changed)
+
+
 @pytest.mark.asyncio
 async def test_current_activation_read_rejects_policy_drift_after_atomic_pair() -> None:
     policy = _policy()
     stt, tts = _speech_pair(policy)
     store = _PairStore(
         (
             encode_cloud_stt_activation_evidence(stt),
             encode_cloud_tts_activation_evidence(tts),
         )
     )
 
     with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
         await _read_current_openai_speech_activation(
             _pair_access(
                 _Guard(policy, _policy(review_version=policy.review_version + 1)),
```
