#!/usr/bin/env python3
"""pre_run_command_kill_switch: Policy-aware command execution gate.

Consolidates kill-switch and blocklist logic into one policy-driven hook.

Behaviour by execution profile:
  standard       → pattern blocklist (dangerous commands blocked, safe ones pass)
  execution_only → all direct commands blocked (must use MCP tools)
  locked         → everything blocked (panic button)
"""

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# --------------------------------------------------------------------------
# Policy resolution
# --------------------------------------------------------------------------

def _resolve_policy_path() -> Path:
    system = Path("/etc/windsurf/policy/policy.json")
    local = Path(__file__).resolve().parents[1] / "windsurf" / "policy" / "policy.json"
    return system if system.exists() else local


_POLICY_PATH = _resolve_policy_path()
_policy_cache: Optional[Dict[str, Any]] = None


def _load_policy() -> Dict[str, Any]:
    global _policy_cache
    if _policy_cache is not None:
        return _policy_cache
    try:
        _policy_cache = json.loads(_POLICY_PATH.read_text())
    except FileNotFoundError:
        _policy_cache = {}
    except Exception:
        _policy_cache = {}
    return _policy_cache


# --------------------------------------------------------------------------
# Safe read-only commands allowed in standard mode
# --------------------------------------------------------------------------

_SAFE_PREFIXES = (
    "ls", "cat", "head", "tail", "wc", "file", "stat", "du", "df",
    "find", "which", "whereis", "type", "echo", "printf",
    "git status", "git log", "git diff", "git show", "git branch",
    "git remote", "git tag", "git stash list",
    "python3 -m py_compile", "python3 -c",
    "node -e", "node --check",
    "go vet", "go build", "go test",
    "cargo check", "cargo test", "cargo clippy",
    "npm test", "npm run lint", "npx eslint",
    "pytest", "ruff", "flake8", "mypy",
    "tsc --noEmit",
)

# Dangerous patterns always blocked even in standard mode
_DANGEROUS_PATTERNS: List[re.Pattern] = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\brm\s+-rf\s+/",
        r"\bmkfs\b",
        r"\bdd\s+if=",
        r">\s*/dev/sd",
        r"\bformat\s+[a-z]:",
        r"\bshutdown\b",
        r"\breboot\b",
        r"\binit\s+0\b",
        r"\bsystemctl\s+(stop|disable|mask)\b",
        r"\biptables\s+-F\b",
        r"\bchmod\s+-R\s+777\b",
        r"\bchown\s+-R\s+root",
        r"curl\s+.*\|\s*(?:ba)?sh",
        r"wget\s+.*\|\s*(?:ba)?sh",
        r"\beval\b",
        r";\s*(?:ba)?sh\s*$",
        r"\|\s*(?:ba)?sh\s*$",
    ]
]


def _block(msg: str):
    print(msg, file=sys.stderr)
    sys.exit(2)


def _is_safe_command(cmd: str) -> bool:
    """Check if command starts with any known-safe prefix."""
    stripped = cmd.strip()
    for prefix in _SAFE_PREFIXES:
        if stripped == prefix or stripped.startswith(prefix + " "):
            return True
    return False


def _matches_dangerous(cmd: str) -> Optional[str]:
    """Return the matched dangerous pattern label, or None."""
    for pat in _DANGEROUS_PATTERNS:
        if pat.search(cmd):
            return pat.pattern
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        _block("BLOCKED: Invalid JSON input")
        return  # unreachable, keeps linters happy

    policy = _load_policy()
    execution_profile = policy.get("execution_profile", "standard")

    # Extract command from payload
    tool = payload.get("tool_info") or {}
    command = (tool.get("command") or payload.get("command") or "").strip()

    # ── Locked mode: everything revoked ──────────────────────────────────
    if execution_profile == "locked":
        _block(
            "BLOCKED: System is in LOCKED mode (panic button activated).\n"
            "  All shell execution and capabilities are revoked.\n"
            "  Contact administrator to unlock."
        )

    # ── Execution-only mode: no direct commands ──────────────────────────
    if execution_profile == "execution_only":
        _block(
            "BLOCKED: Direct command execution is disabled.\n"
            f"  Reason: Execution-only mode (ATLAS-GATE enforced)\n"
            f"  Command: {command}\n"
            "  Solution: Use atlas_gate.exec to request execution"
        )

    # ── Standard mode: pattern-based filtering ───────────────────────────
    if not command:
        # No command in payload — nothing to block
        sys.exit(0)

    # Check dangerous patterns first
    danger = _matches_dangerous(command)
    if danger:
        _block(
            f"BLOCKED: Dangerous command pattern detected.\n"
            f"  Command: {command}\n"
            f"  Pattern: {danger}"
        )

    # Allow known-safe commands
    if _is_safe_command(command):
        sys.exit(0)

    # Check policy regex blocklist
    block_patterns = policy.get("block_commands_regex", [])
    for pattern_str in block_patterns:
        try:
            if re.search(pattern_str, command):
                _block(
                    f"BLOCKED: Command matches policy blocklist.\n"
                    f"  Command: {command}\n"
                    f"  Pattern: {pattern_str}"
                )
        except re.error:
            continue

    sys.exit(0)


if __name__ == "__main__":
    main()
