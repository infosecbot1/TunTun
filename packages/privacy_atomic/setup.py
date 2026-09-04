from __future__ import annotations

from setuptools import Extension, setup

setup(
    ext_modules=[
        Extension(
            "tuntun_privacy_atomic._native",
            sources=["src/tuntun_privacy_atomic/_native.c"],
            extra_compile_args=["-std=c11"],
        )
    ]
)
