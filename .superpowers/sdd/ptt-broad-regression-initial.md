# Broad first-play regression result (before guest review-fix v2)

Command:

```sh
.venv/bin/python -m pytest -q tests/unit/poc tests/unit/reachy/test_live_ptt_safety_authority.py tests/integration/test_session_exclusivity.py tests/integration/test_live_voice_sql_sessions.py tests/integration/test_installed_live_cloud_context_sql.py tests/integration/test_installed_guest_context_lifecycle.py tests/integration/test_managed_reachy_ptt_cleanup.py tests/integration/identity/test_local_guest_disclosure_presentation.py tests/integration/identity/test_guest_cloud_signed_event_ingress.py tests/unit/identity/test_guest_cloud_consent_bootstrap.py tests/integration/reachy/test_production_composition.py
```

Exit 1. Full terminal output follows. This is NOT a green-suite claim. Later source changes require fresh covering verification.

```
............          [100%]
=================================== FAILURES ===================================
____ test_reachy_deploy_a05_dry_run_inspects_bundle_without_physical_claim _____

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_a05_dry_run0')

    def test_reachy_deploy_a05_dry_run_inspects_bundle_without_physical_claim(
        tmp_path: Path,
    ) -> None:
>       bundle, bundle_sha256 = _write_bundle(tmp_path)
                                ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:122: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
______ test_reachy_deploy_a05_dry_run_does_not_construct_physical_runtime ______

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_a05_dry_run1')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x113333260>

    def test_reachy_deploy_a05_dry_run_does_not_construct_physical_runtime(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
>       bundle, bundle_sha256 = _write_bundle(tmp_path)
                                ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:135: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
__ test_reachy_deploy_a05_dry_run_rejects_descriptor_archive_digest_mismatch ___

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_a05_dry_run2')

    def test_reachy_deploy_a05_dry_run_rejects_descriptor_archive_digest_mismatch(
        tmp_path: Path,
    ) -> None:
>       bundle, _bundle_sha256 = _write_bundle(tmp_path)
                                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:157: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
_ test_reachy_deploy_a05_routes_validated_artifact_stream_to_physical_runtime __

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_a05_routes_0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x1136a8290>

    def test_reachy_deploy_a05_routes_validated_artifact_stream_to_physical_runtime(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
>       bundle, bundle_sha256 = _write_bundle(tmp_path)
                                ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:200: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
_ test_reachy_physical_runtime_rejects_without_exact_opt_in_before_construction _

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_physical_runtime_r0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x113864f80>

    def test_reachy_physical_runtime_rejects_without_exact_opt_in_before_construction(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
>       bundle, _bundle_sha256 = _write_bundle(tmp_path)
                                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:285: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
__________ test_reachy_deploy_rejects_partial_runtime_before_dispatch __________

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_rejects_par0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x113828260>

    def test_reachy_deploy_rejects_partial_runtime_before_dispatch(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
>       bundle, _bundle_sha256 = _write_bundle(tmp_path)
                                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:306: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
_ test_reachy_deploy_rejects_wrong_terminal_status_without_partial_success_output _

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_rejects_wro0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x1136a01d0>

    def test_reachy_deploy_rejects_wrong_terminal_status_without_partial_success_output(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
>       bundle, bundle_sha256 = _write_bundle(tmp_path)
                                ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:333: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
_ test_reachy_deploy_rejects_out_of_contract_generation_without_partial_success_output[0] _

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_rejects_out0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x1136abb60>
state_generation = 0

    @pytest.mark.parametrize("state_generation", [0, JCS_MAX_SAFE_INTEGER + 1])
    def test_reachy_deploy_rejects_out_of_contract_generation_without_partial_success_output(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        state_generation: int,
    ) -> None:
>       bundle, bundle_sha256 = _write_bundle(tmp_path)
                                ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:365: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
_ test_reachy_deploy_rejects_out_of_contract_generation_without_partial_success_output[9007199254740992] _

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_rejects_out1')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x1133bab40>
state_generation = 9007199254740992

    @pytest.mark.parametrize("state_generation", [0, JCS_MAX_SAFE_INTEGER + 1])
    def test_reachy_deploy_rejects_out_of_contract_generation_without_partial_success_output(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        state_generation: int,
    ) -> None:
>       bundle, bundle_sha256 = _write_bundle(tmp_path)
                                ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:365: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
______ test_reachy_deploy_failure_emits_no_partial_bundle_success_output _______

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_failure_emi0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x113867e90>

    def test_reachy_deploy_failure_emits_no_partial_bundle_success_output(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
>       bundle, _bundle_sha256 = _write_bundle(tmp_path)
                                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:427: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
_________ test_reachy_deploy_rejects_archive_above_bounded_input_limit _________

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_rejects_arc0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x11369f7d0>

    def test_reachy_deploy_rejects_archive_above_bounded_input_limit(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
>       bundle, _bundle_sha256 = _write_bundle(tmp_path)
                                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:453: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
_______ test_reachy_deploy_rejects_aggregate_artifact_stream_above_limit _______

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_rejects_agg0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x11382a2d0>

    def test_reachy_deploy_rejects_aggregate_artifact_stream_above_limit(
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
>       bundle, _bundle_sha256 = _write_bundle(tmp_path)
                                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:472: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
____ test_reachy_deploy_rejects_compressed_archive_even_when_digests_match _____

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_rejects_com0')

    def test_reachy_deploy_rejects_compressed_archive_even_when_digests_match(
        tmp_path: Path,
    ) -> None:
>       bundle, _bundle_sha256 = _write_bundle(tmp_path)
                                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:495: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
______________ test_reachy_deploy_rejects_symlinked_bundle_input _______________

tmp_path = PosixPath('/private/var/folders/qk/vrgw8x4x1xs3qmljfs_5ygs00000gq/T/pytest-of-smishra9/pytest-1301/test_reachy_deploy_rejects_sym0')

    def test_reachy_deploy_rejects_symlinked_bundle_input(tmp_path: Path) -> None:
>       bundle, _bundle_sha256 = _write_bundle(tmp_path)
                                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/poc/test_reachy_a05_cli.py:519: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/unit/poc/test_reachy_a05_cli.py:76: in _write_bundle
    built = build_reachy_a05_bundle(
scripts/build_reachy_a05_bundle.py:132: in build_reachy_a05_bundle
    wheels = _load_bundle_wheels(wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in _load_bundle_wheels
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:207: in <genexpr>
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
                   ^^^^^^^^^^^^^^^^^^^^^^^
scripts/build_reachy_a05_bundle.py:272: in _load_wheel
    verifier(body)
scripts/build_reachy_a05_bundle.py:265: in verifier
    _verify_project_wheel_body(body, distribution=distribution, version=version)
scripts/build_reachy_a05_bundle.py:297: in _verify_project_wheel_body
    _verify_edge_entrypoint_chain(body)
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

body = b'PK\x03\x04\x14\x00\x00\x00\x00\x00\x02e4]\xce\x86XvR\x00\x00\x00R\x00\x00\x00&\x00\x00\x00tuntun_edge-0.1.0.dev0.dis...x01\xb3\x01\x00\x00tuntun_edge/cli/wake.pyPK\x05\x06\x00\x00\x00\x00\x05\x00\x05\x00k\x01\x00\x00d\x02\x00\x00\x00\x00'

    def _verify_edge_entrypoint_chain(body: bytes) -> None:
        try:
            with zipfile.ZipFile(BytesIO(body)) as archive:
                members = {name: archive.read(name) for name in archive.namelist()}
        except Exception:
            raise ReachyA05BundleBuildError from None
        for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
            raw = members.get(path)
            if raw is None:
>               raise ReachyA05BundleBuildError
E               scripts.build_reachy_a05_bundle.ReachyA05BundleBuildError: reachy-a05-bundle-rejected

scripts/build_reachy_a05_bundle.py:334: ReachyA05BundleBuildError
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833: PytestAssertRewriteWarning: Module already imported so cannot be rewritten; tests.fixtures.provider_routes
    self.import_plugin(import_spec)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_a05_dry_run_inspects_bundle_without_physical_claim
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_a05_dry_run_does_not_construct_physical_runtime
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_a05_dry_run_rejects_descriptor_archive_digest_mismatch
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_a05_routes_validated_artifact_stream_to_physical_runtime
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_physical_runtime_rejects_without_exact_opt_in_before_construction
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_rejects_partial_runtime_before_dispatch
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_rejects_wrong_terminal_status_without_partial_success_output
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_rejects_out_of_contract_generation_without_partial_success_output[0]
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_rejects_out_of_contract_generation_without_partial_success_output[9007199254740992]
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_failure_emits_no_partial_bundle_success_output
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_rejects_archive_above_bounded_input_limit
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_rejects_aggregate_artifact_stream_above_limit
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_rejects_compressed_archive_even_when_digests_match
FAILED tests/unit/poc/test_reachy_a05_cli.py::test_reachy_deploy_rejects_symlinked_bundle_input
14 failed, 1775 passed, 2 skipped, 2 warnings in 112.52s (0:01:52)

```

