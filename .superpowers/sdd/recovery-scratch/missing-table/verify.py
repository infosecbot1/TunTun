import ast
from pathlib import Path

path = Path("tests/integration/actions/test_owner_approval_final_boundaries.py")
tree = ast.parse(path.read_text())
name = "test_direct_enrollment_fails_closed_when_modern_action_table_is_missing"
target = next(n for n in tree.body if getattr(n, "name", None) == name)
assert target.args.args[0].arg == "lockout_case", "legacy unowned migrated_database fixture remains"
assert not any(isinstance(n, ast.Attribute) and n.attr == "engine" for n in ast.walk(target)), "unowned raw connection remains"
print("PASS owned missing-table target")

