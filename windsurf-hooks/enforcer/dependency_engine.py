from __future__ import annotations

import json
import re
from typing import Any, Dict, List


class DependencyError(RuntimeError):
    pass


def check_unpinned_dependencies_python(source_text: str, path: str) -> List[Dict[str, Any]]:
    """Check requirements.txt for unpinned dependencies."""
    violations: List[Dict[str, Any]] = []

    if not path.endswith("requirements.txt"):
        return violations

    lines = source_text.split("\n")
    for line_num, line in enumerate(lines, 1):
        line = line.strip()

        # Skip comments and empty lines
        if not line or line.startswith("#"):
            continue

        # Check for unpinned versions (*, >=, latest)
        if "==" not in line or "*" in line or line.endswith((">=", ">")):
            # Extract package name
            pkg_match = re.match(r"^([a-zA-Z0-9_-]+)", line)
            if pkg_match:
                violations.append(
                    {
                        "rule_id": "dep.unpinned",
                        "description": f"dependency {pkg_match.group(1)} is not pinned to exact version",
                        "start": sum(len(l) + 1 for l in lines[:line_num - 1]),
                        "end": sum(len(l) + 1 for l in lines[:line_num]),
                        "line": line_num,
                    }
                )

    return violations


def check_unpinned_dependencies_nodejs(source_text: str, path: str) -> List[Dict[str, Any]]:
    """Check package.json for unpinned dependencies."""
    violations: List[Dict[str, Any]] = []

    if not path.endswith("package.json"):
        return violations

    try:
        data = json.loads(source_text)
    except json.JSONDecodeError:
        return violations

    for dep_type in ["dependencies", "devDependencies"]:
        deps = data.get(dep_type, {})
        for pkg_name, version in deps.items():
            if version in {"latest", "*"} or version.startswith((">=", ">")):
                violations.append(
                    {
                        "rule_id": "dep.unpinned",
                        "description": f"{pkg_name} is not pinned to exact version (version: {version})",
                        "start": 0,
                        "end": len(source_text),
                        "line": 1,
                    }
                )

    return violations


def check_suspicious_dependencies(source_text: str, path: str) -> List[Dict[str, Any]]:
    """Check for suspicious or known-bad dependencies."""
    violations: List[Dict[str, Any]] = []

    # Known suspicious packages (non-exhaustive example)
    suspicious = {
        "eval": "eval package allows code execution",
        "exec": "exec package allows code execution",
        "crypto-js": "crypto-js is not recommended; use native crypto",
    }

    for pkg, reason in suspicious.items():
        pattern = re.compile(rf'"{pkg}"\s*:', re.IGNORECASE)
        for match in pattern.finditer(source_text):
            line_num = source_text[: match.start()].count("\n") + 1
            violations.append(
                {
                    "rule_id": "dep.suspicious",
                    "description": f"suspicious dependency: {pkg} - {reason}",
                    "start": match.start(),
                    "end": match.end(),
                    "line": line_num,
                }
            )

    return violations


def check_missing_lock_file(path: str, all_files: List[str]) -> List[Dict[str, Any]]:
    """Check that lock files exist if dependency files present."""
    violations: List[Dict[str, Any]] = []

    has_package_json = any(f.endswith("package.json") for f in all_files)
    has_package_lock = any(f.endswith("package-lock.json") for f in all_files)
    has_yarn_lock = any(f.endswith("yarn.lock") for f in all_files)

    if has_package_json and not (has_package_lock or has_yarn_lock):
        violations.append(
            {
                "rule_id": "dep.missing_lock",
                "description": "package.json present but no package-lock.json or yarn.lock",
                "start": 0,
                "end": 0,
                "line": 0,
            }
        )

    has_requirements_txt = any(f.endswith("requirements.txt") for f in all_files)
    has_poetry_lock = any(f.endswith("poetry.lock") for f in all_files)
    has_pip_lock = any(f.endswith("Pipfile.lock") for f in all_files)

    if has_requirements_txt and not (has_poetry_lock or has_pip_lock):
        # Only warn if it's a serious project (has setup.py or pyproject.toml)
        has_project_file = any(
            f.endswith(("setup.py", "pyproject.toml", "setup.cfg")) for f in all_files
        )
        if has_project_file:
            violations.append(
                {
                    "rule_id": "dep.missing_lock",
                    "description": "requirements.txt present but no lock file (consider poetry.lock or Pipfile.lock)",
                    "start": 0,
                    "end": 0,
                    "line": 0,
                }
            )

    return violations
