# Child-trial packaging validation audit

Date: 2026-09-20. Scope was read-only apart from this report. I did not run a build, installer, packaging smoke target, or test suite.

## Verdict

- **Do not run `make core-wheel-smoke` under the child-trial constraints.** The target creates a new venv and its real `uv build` / `uv pip install` calls have no `--offline` or `--no-index` protection. It also deliberately sets `UV_CACHE_DIR` to a new empty temporary directory, so the build-isolation requirements and project dependencies can be fetched from the network. The install resolves the highest versions in the declared ranges, not the lockfile.
- **A core wheel can be built without an install, new environment, or network by calling the already-cached Hatchling backend directly from the existing `.venv`.** The `.venv` itself has no `hatchling`, `tomlkit`, or `trove_classifiers`, but UV's cache has unpacked Hatchling 1.32.3, tomlkit 0.15.1, and trove-classifiers 2026.6.1.19. The `.venv` already has Hatchling's other runtime requirements (`packaging`, `pathspec`, and `pluggy`). A cache-backed import of all three missing packages succeeded.
- This direct backend build is suitable for **artifact-content inspection only**. It does not create an installed-wheel runtime, does not resolve/install `tuntun-core` dependencies, and therefore cannot replace the isolated install/runtime/migration checks in `core-wheel-smoke`.

## Evidence

- `apps/core/pyproject.toml` uses `hatchling.build`, requires `hatchling>=1.27,<2`, and has a custom hook at `apps/core/hatch_build.py`.
- The custom hook only checks/force-includes local canonical resources; its source contains no installer or network operation.
- Current `.venv` lookup: `hatchling=None`, `build=None`, `tomlkit=None`, `trove_classifiers=None`; `packaging`, `pathspec`, and `pluggy` resolve from this `.venv`.
- Cache paths currently present:
  - `/Users/smishra9/.cache/uv/wheels-v6/pypi/hatchling/1.32.3-py3-none-any`
  - `/Users/smishra9/.cache/uv/wheels-v6/pypi/tomlkit/0.15.1-py3-none-any`
  - `/Users/smishra9/.cache/uv/wheels-v6/pypi/trove-classifiers/2026.6.1.19-py3-none-any`
- `Makefile:90-98` replaces the ambient cache with an empty one, performs three unrestricted `uv build` calls, creates a venv, and performs an unrestricted `uv pip install`.

## Exact install-free, offline-by-construction wheel inspection

Run only after the 0016 packaging metadata is updated. These commands invoke no build frontend or installer; they expose three already-unpacked cache directories on `PYTHONPATH` and call Hatchling's backend in the existing `.venv`:

```sh
cd /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
artifact_dir="$(mktemp -d /tmp/tuntun-core-wheel-audit.XXXXXX)"
cache_pythonpath="/Users/smishra9/.cache/uv/wheels-v6/pypi/hatchling/1.32.3-py3-none-any:/Users/smishra9/.cache/uv/wheels-v6/pypi/tomlkit/0.15.1-py3-none-any:/Users/smishra9/.cache/uv/wheels-v6/pypi/trove-classifiers/2026.6.1.19-py3-none-any"
(cd apps/core && PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$cache_pythonpath" ../../.venv/bin/python -m hatchling build -t wheel -d "$artifact_dir")
wheel="$(find "$artifact_dir" -maxdepth 1 -type f -name 'tuntun_core-*.whl' -print -quit)"
test -n "$wheel" && test -f "$wheel"
.venv/bin/python -m zipfile -l "$wheel"
.venv/bin/python -c 'import sys,zipfile; names=set(zipfile.ZipFile(sys.argv[1]).namelist()); wanted="tuntun_core/_migration_assets/migrations/versions/0016_child_trial.py"; assert wanted in names, wanted; print(wanted)' "$wheel"
```

Replace `0016_child_trial.py` with the final exact migration filename. The cache symlinks are an implementation detail and may disappear if UV's cache is pruned; re-check them before using this procedure. Do **not** fall back to `uv build` if they are absent under a no-install/no-network constraint.

The standard-library `zipfile` inspections are read-only. The Hatchling invocation writes only the requested wheel into the newly created `/tmp` directory. No wheel install/runtime smoke is performed.

## Safe test selection and unsafe broader targets

`tests/unit/test_package_smoke.py` contains local imports plus TOML/Makefile assertions; it has no subprocess, installer, or network call. The packaging-specific scenario-guard test shadows `uv` with a temporary fake executable before invoking `make core-wheel-smoke`; it never reaches real UV, creates only synthetic artifacts below pytest's temporary directory, and is safe from install/network activity.

Use this narrow command after updating assertions for 0016:

```sh
cd /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges
```

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` prevents ambient pytest entry-point plugins from executing; `-p no:cacheprovider` and `PYTHONDONTWRITEBYTECODE=1` prevent repository pytest/bytecode cache writes. The selected scenario test does make a directory named `venv` below pytest temp through a fake UV program, but it is only a Python stub, not a created or provisioned environment.

Do **not** run any of the following under the stated constraints:

- `make core-wheel-smoke`, `make check`, or the full packaging check chain: real UV can install/fetch and `core-wheel-smoke` creates a real venv.
- `make privacy-atomic-wheel-smoke`: its script intentionally runs offline build, venv, and pip-install operations; even with indexes disabled it violates the no-install/no-new-venv rule.
- The whole `tests/security/test_scenario_guard.py` if "no network" includes loopback sockets or if the existing `.venv` must remain byte-for-byte untouched. Several tests intentionally bind/connect loopback sockets, and some temporarily write `.pth`/module/cache fixtures inside the current `.venv` site-packages (with cleanup in `finally`). They do not intentionally contact an external endpoint, but interruption could leave a fixture behind.

## 0016 synchronization required before verification

At audit time the worktree's packaging assertions still named `0015_owner_action_sessions`; no 0016 file/string was present yet. Once 0016 lands, keep these in sync:

1. Add the exact `migrations/versions/0016_*.py` source-to-wheel mapping under `[tool.hatch.build.targets.wheel.force-include]`.
2. Update `core-wheel-smoke` to assert the packaged 0016 file exists and that `alembic_version` equals the exact 0016 revision.
3. Update `tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head` to require 0016.
4. Update the explicit 0015 expectations in `tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges` to 0016/add its mapping expectation. Its set-equality check already catches any source migration omitted from `force-include`.

## Limitation

Without permission to create a disposable environment and install the built wheel, there is no honest way to verify dependency resolution, installed metadata behavior, console entry points, SQLCipher-backed migration execution from installed resources, or the absence of source-tree leakage. The direct Hatchling/ZIP procedure proves only that the backend can emit a wheel from the current tree and that the expected migration path is in that wheel.
