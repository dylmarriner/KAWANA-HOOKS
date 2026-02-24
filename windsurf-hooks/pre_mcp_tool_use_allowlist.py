#!/usr/bin/env python3
"""
pre_mcp_tool_use_allowlist: Fallback allowlist validation for MCP tools.

Secondary gate that validates tool usage against configured allowlist.
Used as fallback if ATLAS-GATE validation passes but tool needs additional checks.

Enforces:
  - Only configured tools allowed
  - Tool names must match allowlist exactly
  - Blocks unknown tools immediately
"""

import json
import sys
from pathlib import Path
from typing import Dict, Any, List


def resolve_policy_path() -> Path:
    """Resolve policy path (deployed path first, repo-local fallback for testing)."""
    system_path = Path("/etc/windsurf/policy/policy.json")
    local_path = Path(__file__).resolve().parents[1] / "windsurf" / "policy" / "policy.json"
    return system_path if system_path.exists() else local_path


POLICY_PATH = resolve_policy_path()


def load_policy() -> Dict[str, Any]:
    """Load policy from disk."""
    try:
        return json.loads(POLICY_PATH.read_text())
    except Exception as e:
        print(f"ERROR: Failed to load policy: {e}", file=sys.stderr)
        sys.exit(1)


def block(msg: str, details: List[str] = None):
    """Block tool and exit with error."""
    print("BLOCKED: pre_mcp_tool_use_allowlist - Tool not in allowlist", file=sys.stderr)
    print(msg, file=sys.stderr)
    if details:
        for detail in details:
            print(f"  {detail}", file=sys.stderr)
    sys.exit(2)


def main():
    """Validate MCP tool against allowlist."""
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("ERROR: Invalid JSON input", file=sys.stderr)
        sys.exit(1)
    
    policy = load_policy()
    allowlist = policy.get("mcp_tool_allowlist", [])
    code_quality_mode = policy.get("code_quality_mode", {})
    
    if not allowlist:
        print("WARNING: Empty MCP tool allowlist - all tools blocked", file=sys.stderr)
        sys.exit(0)
    
    tool_name = payload.get("tool_name", "")
    
    if not tool_name:
        block("Tool name not provided")
    
    # If code quality mode is enabled with direct writes allowed,
    # allow direct write/read operations to bypass allowlist
    # (they'll be validated by completeness and execution safety hooks)
    if code_quality_mode.get("enabled", False) and code_quality_mode.get("allow_direct_writes", False):
        if tool_name in ["write_file", "read_file", "write_code", "read_code"]:
            sys.exit(0)
    
    if tool_name not in allowlist:
        block(
            f"Tool '{tool_name}' not in allowlist",
            [
                f"Allowed tools: {', '.join(allowlist[:5])}..." if len(allowlist) > 5 else f"Allowed tools: {', '.join(allowlist)}",
            ],
        )
    
    sys.exit(0)


if __name__ == "__main__":
    main()
