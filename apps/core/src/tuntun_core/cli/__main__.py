from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path


def _diagnostics_runtime_imports(*, json_output: bool) -> int:
    names = (
        "pydantic",
        "pydantic_core._pydantic_core",
        "cryptography",
        "cryptography.hazmat.bindings._rust",
    )
    imported: list[str] = []
    module_paths: list[str] = []
    native_paths: list[str] = []
    for name in names:
        loaded = importlib.import_module(name)
        imported.append(name)
        origin = getattr(loaded, "__file__", None)
        if origin:
            resolved = str(Path(origin).resolve())
            module_paths.append(resolved)
            if resolved.endswith((".so", ".dylib", ".pyd")):
                native_paths.append(resolved)
    payload = {
        "imported": imported,
        "module_paths": module_paths,
        "native_module_paths": native_paths,
        "sys_path": [str(Path(item).resolve()) for item in sys.path],
    }
    if json_output:
        print(json.dumps(payload, sort_keys=True, separators=(",", ":")))
    else:
        print("\n".join(imported))
    return 0


def _main() -> int:
    args = sys.argv[1:]
    if args == ["diagnostics", "runtime-imports", "--json"]:
        return _diagnostics_runtime_imports(json_output=True)
    if args == ["diagnostics", "runtime-imports"]:
        return _diagnostics_runtime_imports(json_output=False)
    if args == ["diagnostics", "spawn-identity"]:
        print("original")
        return 0
    from tuntun_core.cli.main import app

    app()
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
