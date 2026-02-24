#!/usr/bin/env python3
"""
pre_write_enforcer: Deterministic fail-closed code completeness enforcement.

Integrates the windsurf enforcer system to validate code against mandatory rules:
- No incomplete markers (TODO, FIXME, XXX, HACK, TEMP)
- No explicit unimplemented errors (NotImplementedError, unimplemented!(), etc)
- No placeholder returns (None, null, {}, [], etc as sole return)
- No empty function/method bodies (AST-validated)

This is deterministic, unconditional, and always enabled.
Violations block code write immediately.
"""

import json
import sys
import os
from pathlib import Path
from typing import Dict, Any, List, Optional

# Add enforcer module to path
enforcer_dir = Path(__file__).parent / "enforcer"
sys.path.insert(0, str(enforcer_dir))

try:
    from validator import validate_payload, ValidationError
    from config_loader import ConfigError
except ImportError as e:
    print(f"BLOCKED: pre_write_enforcer - Enforcer module load failed: {e}", file=sys.stderr)
    sys.exit(2)


def resolve_policy_path() -> Path:
    """Resolve policy path (deployed path first, repo-local fallback for testing)."""
    system_path = Path("/etc/windsurf/policy/policy.json")
    local_path = Path(__file__).resolve().parents[1] / "windsurf" / "policy" / "policy.json"
    return system_path if system_path.exists() else local_path


POLICY_PATH = resolve_policy_path()


def get_language_from_path(path: str) -> Optional[str]:
    """Infer language from file extension."""
    path_lower = path.lower()
    mapping = {
        ".py": "python",
        ".js": "javascript",
        ".mjs": "javascript",
        ".cjs": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".mts": "typescript",
        ".cts": "typescript",
        ".java": "java",
        ".cs": "csharp",
        ".cc": "cpp",
        ".cpp": "cpp",
        ".cxx": "cpp",
        ".c": "cpp",  # Treat C as C++ for simplicity
        ".h": "cpp",
        ".hpp": "cpp",
        ".hh": "cpp",
        ".hxx": "cpp",
        ".go": "go",
        ".rs": "rust",
        ".php": "php",
        ".swift": "swift",
    }
    for ext, lang in mapping.items():
        if path_lower.endswith(ext):
            return lang
    return None


def block(msg: str, details: List[str] = None):
    """Block code and exit with error."""
    print("BLOCKED: pre_write_enforcer - Code failed deterministic enforcement", file=sys.stderr)
    print(msg, file=sys.stderr)
    if details:
        for detail in details:
            print(f"  {detail}", file=sys.stderr)
    sys.exit(2)


def main():
    """Validate code edits against enforcer rules."""
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("ERROR: Invalid JSON input", file=sys.stderr)
        sys.exit(1)
    
    # Check execution profile from policy
    try:
        policy_text = POLICY_PATH.read_text().strip() if POLICY_PATH.exists() else "{}"
        policy = json.loads(policy_text)
    except Exception as e:
        # Policy load failure is non-fatal for this hook
        policy = {}
    
    execution_profile = policy.get("execution_profile", "standard")
    
    # In locked mode: block all writes
    if execution_profile == "locked":
        block(
            "System is in LOCKED mode (panic button activated).",
            ["All code writes are blocked.", "Contact administrator to unlock."],
        )
    
    # Extract edits from windsurf payload
    edits = (payload.get("tool_info", {}) or {}).get("edits", [])
    
    if not edits:
        # No edits to check
        sys.exit(0)
    
    all_violations: List[Dict[str, Any]] = []
    
    for edit in edits:
        new_code = edit.get("new_string", "") or ""
        path = edit.get("path", "unknown")
        
        if not new_code or not path:
            continue
        
        # Infer language from file path
        language = get_language_from_path(path)
        if not language:
            # Skip unsupported languages
            continue
        
        # Prepare enforcer payload
        enforcer_payload = {
            "event": "post_generate",
            "language": language,
            "inputs": [
                {
                    "path": path,
                    "content": new_code,
                }
            ],
        }
        
        # Validate against enforcer rules
        try:
            allowed, report = validate_payload(enforcer_payload)
        except Exception as e:
            # Enforcer error = hard failure
            block(
                f"Enforcer validation failed for {path}",
                [f"Error: {type(e).__name__}: {e}"],
            )
        
        if not allowed:
            # Collect violations
            results = report.get("results", [])
            for result in results:
                if "violations" in result:
                    for violation in result["violations"]:
                        all_violations.append({
                            "file": path,
                            "rule_id": violation.get("rule_id", "unknown"),
                            "description": violation.get("description", "Code violation"),
                            "excerpt": violation.get("excerpt", ""),
                            "line": violation.get("start", 0),
                        })
                if "error" in result:
                    all_violations.append({
                        "file": path,
                        "error": result["error"],
                        "description": f"Validation error: {result['error']}",
                    })
    
    if all_violations:
        details = []
        for v in all_violations:
            if "error" in v:
                details.append(f"{v['file']}: {v['description']}")
            else:
                details.append(f"{v['file']} - {v['rule_id']}: {v['description']}")
                if v.get("excerpt"):
                    details.append(f"    {v['excerpt'][:60]}")
        
        block(
            "Code failed mandatory completeness enforcement. "
            "All code must be fully implemented (no TODOs, stubs, or incomplete constructs).",
            details,
        )
    
    sys.exit(0)


if __name__ == "__main__":
    main()
