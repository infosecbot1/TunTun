__all__ = (
    "ActionAuthoritySubjectRevocationHandler",
    "LocalAuthenticationService",
    "LocalConsoleInspectorPort",
    "LocalConsoleObservation",
    "LocalPresenceKeychainAuthority",
    "LocalPresenceReceipt",
    "LocalPresenceSecretProvider",
    "LocalPresenceService",
    "LocalUserPresenceVerifierPort",
    "LoopbackDpopVerifier",
    "MacOSGuiSession",
    "MacOSLocalConsoleInspector",
    "MacOSLocalUserPresenceVerifier",
    "MacOSSecuritySession",
    "ProductionOwnerPasskeyAuthService",
    "RecoveryService",
    "WebAuthnCeremonyVerifier",
    "WebAuthnRelyingParty",
    "build_production_owner_auth_ports",
)


def __getattr__(name: str) -> object:
    if name in {"ActionAuthoritySubjectRevocationHandler", "LocalAuthenticationService"}:
        from tuntun_core.services.auth import local

        return getattr(local, name)
    if name in {"LoopbackDpopVerifier"}:
        from tuntun_core.services.auth import dpop

        return getattr(dpop, name)
    if name in {
        "LocalConsoleInspectorPort",
        "LocalConsoleObservation",
        "LocalPresenceKeychainAuthority",
        "LocalPresenceReceipt",
        "LocalPresenceSecretProvider",
        "LocalPresenceService",
        "LocalUserPresenceVerifierPort",
        "MacOSGuiSession",
        "MacOSLocalConsoleInspector",
        "MacOSLocalUserPresenceVerifier",
        "MacOSSecuritySession",
    }:
        from tuntun_core.services.auth import local_presence

        return getattr(local_presence, name)
    if name in {"ProductionOwnerPasskeyAuthService", "build_production_owner_auth_ports"}:
        from tuntun_core.services.auth import owner_passkeys

        return getattr(owner_passkeys, name)
    if name in {"RecoveryService"}:
        from tuntun_core.services.auth import recovery

        return getattr(recovery, name)
    if name in {"WebAuthnCeremonyVerifier", "WebAuthnRelyingParty"}:
        from tuntun_core.services.auth import webauthn

        return getattr(webauthn, name)
    raise AttributeError(name)
