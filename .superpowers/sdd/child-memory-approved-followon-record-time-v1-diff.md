# child-memory-approved-followon incremental review record-time-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/migrations/versions/0020_child_memory_record_auth.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/migrations/versions/0020_child_memory_record_auth.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0020_child_memory_record_auth.py
index 553c42c..553fc8f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/apps/core/migrations/versions/0020_child_memory_record_auth.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0020_child_memory_record_auth.py
@@ -27,25 +27,34 @@ def _uuid_shape(value: str) -> str:
         )
     )
 
 
 def _uuid_check(column: str, *, nullable: bool = False) -> sa.CheckConstraint:
     shape = _uuid_shape(column)
     return sa.CheckConstraint(f"{column} IS NULL OR ({shape})" if nullable else shape)
 
 
 def _utc_shape(column: str) -> str:
-    return (
-        f"typeof({column})='text' AND length({column})=27 AND {column} GLOB "
-        "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
-        "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]."
-        "[0-9][0-9][0-9][0-9][0-9][0-9]Z'"
+    seconds = f"substr({column},1,19)"
+    return " AND ".join(
+        (
+            f"typeof({column})='text'",
+            f"length({column})=27",
+            f"{seconds} GLOB "
+            "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
+            "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]'",
+            f"substr({column},20,1)='.'",
+            f"substr({column},21,6) NOT GLOB '*[^0-9]*'",
+            f"substr({column},27,1)='Z'",
+            f"substr({column},1,4) BETWEEN '0001' AND '9999'",
+            f"COALESCE(strftime('%Y-%m-%dT%H:%M:%S',{seconds},'+0 seconds')={seconds},0)",
+        )
     )
 
 
 def _commitment_check(column: str) -> sa.CheckConstraint:
     key_id = f"json_extract({column},'$.key_id')"
     value = f"json_extract({column},'$.value_b64')"
     canonical = (
         '\'{"algorithm":"HMAC-SHA-256","key_id":\' || '
         f"json_quote({key_id}) || "
         "',\"value_b64\":' || "

## tests/integration/storage/test_child_memory_record_authority_migration.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_child_memory_record_authority_migration.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_record_authority_migration.py
index f8b36a6..93f1ff9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-followon-review-before/tests/integration/storage/test_child_memory_record_authority_migration.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_record_authority_migration.py
@@ -573,20 +573,106 @@ def test_0020_rejects_json_escaped_uuid_spelling_in_source_receipts(tmp_path: Pa
     values = _authority_values(ids)
     source = str(ids.source_receipts[0])
     escaped_source = f"\\u{ord(source[0]):04x}{source[1:]}"
     values["source_receipt_ids_json"] = f'["{escaped_source}"]'
 
     with pytest.raises(IntegrityError, match="CHECK constraint failed"):
         _insert_authority(engine, values)
     engine.dispose()
 
 
+@pytest.mark.parametrize("field", ("approved_at", "valid_until"))
+@pytest.mark.parametrize(
+    "invalid_value",
+    (
+        "0000-09-20T09:00:00.000000Z",
+        "2026-00-20T09:00:00.000000Z",
+        "2026-13-20T09:00:00.000000Z",
+        "2026-09-00T09:00:00.000000Z",
+        "2026-09-31T09:00:00.000000Z",
+        "2026-02-29T09:00:00.000000Z",
+        "2026-09-20T24:00:00.000000Z",
+        "2026-09-20T09:60:00.000000Z",
+        "2026-09-20T09:00:60.000000Z",
+    ),
+)
+def test_0020_rejects_invalid_calendar_and_clock_domains(
+    tmp_path: Path,
+    field: str,
+    invalid_value: str,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values[field] = invalid_value
+
+    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+@pytest.mark.parametrize("field", ("approved_at", "valid_until"))
+@pytest.mark.parametrize(
+    "valid_value",
+    (
+        "0001-01-01T00:00:00.000001Z",
+        "2000-02-29T12:34:56.123456Z",
+        "9999-12-31T23:59:59.999999Z",
+    ),
+)
+def test_0020_preserves_canonical_calendar_extremes_and_leap_day(
+    tmp_path: Path,
+    field: str,
+    valid_value: str,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values[field] = valid_value
+
+    _insert_authority(engine, values)
+
+    with engine.connect() as connection:
+        stored = connection.exec_driver_sql(
+            f"SELECT {field} FROM memory_record_child_authorities"
+        ).scalar_one()
+    assert stored == valid_value
+    engine.dispose()
+
+
+@pytest.mark.parametrize(
+    "valid_until",
+    (
+        None,
+        "2026-09-19T09:00:00.654321Z",
+        "2026-09-21T09:00:00.123456Z",
+    ),
+)
+def test_0020_preserves_null_past_and_future_validity(
+    tmp_path: Path,
+    valid_until: str | None,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values["valid_until"] = valid_until
+
+    _insert_authority(engine, values)
+
+    with engine.connect() as connection:
+        stored = connection.exec_driver_sql(
+            "SELECT valid_until FROM memory_record_child_authorities"
+        ).scalar_one()
+    assert stored == valid_until
+    engine.dispose()
+
+
 @pytest.mark.parametrize(
     "mutate",
     (
         _set("memory_version", 0),
         _set("guardian_generation", 0),
         _set("child_profile_class", "adult"),
         _set("kind", "working"),
         _set("audience", "subject_private"),
         _set("sensitivity", "secret"),
         _set("decision_kind", "reject"),
