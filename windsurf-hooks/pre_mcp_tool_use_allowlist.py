#!/usr/bin/env python3
"""pre_mcp_tool_use_allowlist: MCP tool allowlist gate.

Validates MCP tool invocations against the configured allowlist in policy.
Supports multiple payload shapes and uses O(1) set lookups.

Behaviour by execution profile:
  standard       → allowlist enforced
  execution_only → allowlist enforced (strict)
  locked         → everything blocked
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# --------------------------------------------------------------------------
# Policy resolution (cached at module level)
# --------------------------------------------------------------------------

def _resolve_policy_path() -> Path:
    system = Path("/etc/windsurf/policy/policy.json")
    local = Path(__file__).resolve().parents[1] / "windsurf" / "policy" / "policy.json"
    return system if system.exists() else local


_POLICY_PATH = _resolve_policy_path()
_policy_cache: Optional[Dict[str, Any]] = None
_allowlist_cache: Optional[frozenset] = None


def _load_policy() -> Dict[str, Any]:
    global _policy_cache, _allowlist_cache
    if _policy_cache is not None:
        return _policy_cache
    try:
        _policy_cache = json.loads(_POLICY_PATH.read_text())
    except FileNotFoundError:
        _policy_cache = {}
    except Exception as exc:
        print(f"WARNING: Cannot load policy ({exc}); passing through", file=sys.stderr)
        _policy_cache = {}
    _allowlist_cache = frozenset(_policy_cache.get("mcp_tool_allowlist", []))
    return _policy_cache


def _get_allowlist() -> frozenset:
    global _allowlist_cache
    if _allowlist_cache is None:
        _load_policy()
    return _allowlist_cache  # type: ignore[return-value]


# --------------------------------------------------------------------------
# Tool name extraction — supports multiple payload shapes
# --------------------------------------------------------------------------

def _extract_tool_name(payload: Dict[str, Any]) -> str:
    return (
        payload.get("tool_name")
        or payload.get("name")
        or (payload.get("tool") or {}).get("name", "")
        or (payload.get("params") or {}).get("name", "")
        or (payload.get("tool_info") or {}).get("tool_name", "")
        or ""
    )


# --------------------------------------------------------------------------
# Core
# --------------------------------------------------------------------------

def _block(msg: str, details: Optional[List[str]] = None):
    print("BLOCKED: pre_mcp_tool_use_allowlist", file=sys.stderr)
    print(msg, file=sys.stderr)
    if details:
        for d in details:
            print(f"  {d}", file=sys.stderr)
    sys.exit(2)


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        print("ERROR: Invalid JSON input", file=sys.stderr)
        sys.exit(1)

    policy = _load_policy()
    execution_profile = policy.get("execution_profile", "standard")

    # Locked mode — block everything
    if execution_profile == "locked":
        _block(
            "System is LOCKED (panic button). All MCP tool usage revoked.",
            ["Contact administrator to unlock."],
        )

    # Check atlas_gate enabled
    if not (policy.get("atlas_gate") or {}).get("enabled", False):
        sys.exit(0)

    tool_name = _extract_tool_name(payload)
    if not tool_name:
        # No tool context — don't false-positive block
        has_context = any(
            k in payload
            for k in ("tool_name", "name", "tool", "params", "tool_info", "arguments")
        )
        if not has_context:
            sys.exit(0)
        _block("Tool name not provided")

    # Code quality direct-writes bypass
    cq = policy.get("code_quality_mode") or {}
    if cq.get("enabled") and cq.get("allow_direct_writes"):
        if tool_name in ("write_file", "read_file", "write_code", "read_code"):
            sys.exit(0)

    allowlist = _get_allowlist()
    if not allowlist:
        # Empty allowlist with atlas_gate enabled means nothing is allowed
        _block(f"Tool '{tool_name}' blocked: empty allowlist")

    if tool_name not in allowlist:
        sample = ", ".join(sorted(allowlist)[:5])
        suffix = "..." if len(allowlist) > 5 else ""
        _block(
            f"Tool '{tool_name}' not in allowlist",
            [f"Allowed: {sample}{suffix}"],
        )

    sys.exit(0)


if __name__ == "__main__":
    main()
