from __future__ import annotations

import re
from typing import Any, Dict, List


class FlowError(RuntimeError):
    pass


def check_unbounded_loops(source_text: str) -> List[Dict[str, Any]]:
    """Check for unbounded while loops without break guards."""
    violations: List[Dict[str, Any]] = []

    # Pattern: while True without clear termination
    pattern = re.compile(r"\bwhile\s+[Tt]rue\s*:", re.MULTILINE)

    for match in pattern.finditer(source_text):
        line_num = source_text[: match.start()].count("\n") + 1
        violations.append(
            {
                "rule_id": "flow.unbounded_loop",
                "description": "while True loop without visible termination guard",
                "start": match.start(),
                "end": match.end(),
                "line": line_num,
            }
        )

    return violations


def check_unguarded_resource_access(source_text: str, language: str) -> List[Dict[str, Any]]:
    """Check for unguarded resource access (file opens, DB connections without try/except)."""
    violations: List[Dict[str, Any]] = []

    if language == "python":
        # Pattern: open(...) not in with statement or try/except
        pattern = re.compile(r"^\s*(?!with\s).*open\s*\(", re.MULTILINE)

        for match in pattern.finditer(source_text):
            # Check if it's wrapped in with or try
            line_num = source_text[: match.start()].count("\n") + 1
            line = source_text.split("\n")[line_num - 1]

            # Simple heuristic: if line has 'open(' but no 'with', it's potentially unsafe
            if "with" not in line and "open(" in line:
                violations.append(
                    {
                        "rule_id": "flow.unguarded_resource",
                        "description": "file open() not in with statement or try/except",
                        "start": match.start(),
                        "end": match.end(),
                        "line": line_num,
                    }
                )

    return violations


def check_silent_error_swallowing(source_text: str, language: str) -> List[Dict[str, Any]]:
    """Check for silent error handling (except: pass)."""
    violations: List[Dict[str, Any]] = []

    if language == "python":
        # Pattern: except ... : pass (any exception silently ignored)
        pattern = re.compile(r"except\s+[^:]*:\s*(?:pass|\.\.\.)\s*(?:\n|$)", re.MULTILINE)

        for match in pattern.finditer(source_text):
            line_num = source_text[: match.start()].count("\n") + 1
            violations.append(
                {
                    "rule_id": "flow.silent_error",
                    "description": "exception handler silently swallows errors (except: pass)",
                    "start": match.start(),
                    "end": match.end(),
                    "line": line_num,
                }
            )

    return violations


def check_debug_artifacts(source_text: str) -> List[Dict[str, Any]]:
    """Check for debug artifacts (print statements in production code)."""
    violations: List[Dict[str, Any]] = []

    # Pattern: print(...), console.log(...), System.out.println(...), println!(...)
    patterns = [
        (r"^\s*print\s*\(", "print statement"),
        (r"console\.log\s*\(", "console.log"),
        (r"System\.out\.println\s*\(", "System.out.println"),
        (r"println!\s*\(", "println! macro"),
        (r"echo\s+", "echo statement"),
    ]

    for pattern, name in patterns:
        regex = re.compile(pattern, re.MULTILINE)
        for match in regex.finditer(source_text):
            line_num = source_text[: match.start()].count("\n") + 1
            violations.append(
                {
                    "rule_id": "flow.debug_artifact",
                    "description": f"debug output ({name}) in production code",
                    "start": match.start(),
                    "end": match.end(),
                    "line": line_num,
                }
            )

    return violations
