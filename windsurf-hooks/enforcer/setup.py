#!/usr/bin/env python3
"""Setup script for windsurf enforcer package."""

from setuptools import setup, find_packages

setup(
    name="windsurf-enforcer",
    version="1.0.0",
    description="Fail-closed policy layer preventing incomplete code constructs",
    author="WindSurf Team",
    license="MIT",
    packages=find_packages(),
    python_requires=">=3.9",
    install_requires=[
        "pyyaml>=6.0",
        "tree_sitter>=0.20.0",
        "tree_sitter_languages>=0.4.0",
    ],
    entry_points={
        "console_scripts": [
            "windsurf-enforce=windsurf_hooks.enforcer.validator:main",
        ],
    },
    include_package_data=True,
    package_data={
        "windsurf_hooks.enforcer": [
            "etc/windsurf/enforcer/**/*.yaml",
        ],
    },
)
