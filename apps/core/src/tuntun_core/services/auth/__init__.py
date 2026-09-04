__all__ = ("ActionAuthoritySubjectRevocationHandler", "LocalAuthenticationService")


def __getattr__(name: str) -> object:
    if name in __all__:
        from tuntun_core.services.auth import local

        return getattr(local, name)
    raise AttributeError(name)
