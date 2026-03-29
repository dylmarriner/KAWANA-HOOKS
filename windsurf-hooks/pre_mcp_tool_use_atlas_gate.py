#!/usr/bin/env python3
"""
pre_mcp_tool_use_atlas_gate: ATLAS-GATE MCP primary gate for tool usage.

Validates Windsurf MCP tool invocations against the current ATLAS-GATE-MCP
contract. This hook intentionally mirrors the live MCP tool surface exposed by
ATLAS-GATE-MCP rather than older wrapper namespaces such as `atlas_gate.*`.

Accepted canonical tools are the bare MCP tool names registered by the server,
for example: begin_session, read_file, write_file, list_plans, lint_plan,
save_plan, read_audit_log, verify_workspace_integrity, replay_execution,
generate_attestation_bundle, verify_attestation_bundle,
export_attestation_bundle, generate_remediation_proposals, list_proposals,
generate_maturity_report, recovery_initiate, recovery_confirm,
recovery_status, commit_phase.
"""

import json
import sys
import re
from pathlib import Path
from typing import Dict, Any, List, Tuple


def resolve_policy_path() -> Path:
    """Resolve policy path (deployed path first, repo-local fallback for testing)."""
    system_path = Path("/etc/windsurf/policy/policy.json")
    local_path = Path(__file__).resolve().parents[1] / "windsurf" / "policy" / "policy.json"
    return system_path if system_path.exists() else local_path


POLICY_PATH = resolve_policy_path()

ATLAS_GATE_CANONICAL_TOOLS = {
    "begin_session",
    "read_file",
    "write_file",
    "lint_plan",
    "save_plan",
    "list_plans",
    "read_audit_log",
    "verify_workspace_integrity",
    "replay_execution",
    "generate_attestation_bundle",
    "verify_attestation_bundle",
    "export_attestation_bundle",
    "generate_remediation_proposals",
    "list_proposals",
    "generate_maturity_report",
    "recovery_initiate",
    "recovery_confirm",
    "recovery_status",
    "commit_phase",
}


def extract_tool_name(payload: Dict[str, Any]) -> str:
    """Accept common hook payload shapes and extract MCP tool name."""
    return (
        payload.get("tool_name")
        or payload.get("name")
        or payload.get("tool", {}).get("name", "")
        or payload.get("params", {}).get("name", "")
        or payload.get("tool_info", {}).get("tool_name", "")
        or ""
    )


def extract_tool_args(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Accept common hook payload shapes and extract tool arguments."""
    args = (
        payload.get("arguments")
        or payload.get("parameters")
        or payload.get("params", {}).get("arguments")
        or payload.get("tool_info", {}).get("arguments")
        or {}
    )
    return args if isinstance(args, dict) else {}


def has_tool_context(payload: Dict[str, Any]) -> bool:
    """Return True when the payload actually looks like a tool invocation.

    Windsurf may occasionally invoke hook plumbing without a fully populated
    MCP tool payload. In that case we should not hard-block the session just
    because metadata is absent.
    """
    return any(
        key in payload
        for key in ("tool_name", "name", "tool", "params", "tool_info", "arguments", "parameters")
    )


def load_policy() -> Dict[str, Any]:
    """Load policy from disk."""
    try:
        return json.loads(POLICY_PATH.read_text())
    except Exception as e:
        print(f"ERROR: Failed to load policy: {e}", file=sys.stderr)
        sys.exit(1)


def block(msg: str, details: List[str] = None):
    """Block tool and exit with error."""
    print("BLOCKED: pre_mcp_tool_use_atlas_gate - Tool not permitted", file=sys.stderr)
    print(msg, file=sys.stderr)
    if details:
        for detail in details:
            print(f"  {detail}", file=sys.stderr)
    sys.exit(2)


def check_forbidden_paths(path: str, forbidden_paths: Dict[str, str]) -> bool:
    """Check if path matches any forbidden patterns."""
    path_lower = path.lower()
    for forbidden, reason in forbidden_paths.items():
        if forbidden in path_lower or path_lower.startswith(forbidden):
            return True
    return False


def check_forbidden_extensions(path: str, forbidden_exts: Dict[str, str]) -> bool:
    """Check if file has forbidden extension."""
    for ext, reason in forbidden_exts.items():
        if path.lower().endswith(ext):
            return True
    return False


def check_escape_patterns(code: str, escape_patterns: List[str]) -> Tuple[bool, str]:
    """Check for code injection escape attempts."""
    for pattern in escape_patterns:
        if re.search(pattern, code, re.IGNORECASE):
            return True, pattern
    return False, ""


def validate_read_file(params: Dict[str, Any], policy: Dict[str, Any]) -> Tuple[bool, str]:
    """Validate read_file operation."""
    if "path" not in params:
        return False, "Missing required field: path"
    
    path = params.get("path", "")
    if not isinstance(path, str) or not path:
        return False, "path must be non-empty string"
    
    atlas_config = policy.get("atlas_gate", {})
    forbidden_paths = atlas_config.get("forbidden_paths", {})
    forbidden_exts = atlas_config.get("forbidden_extensions", {})
    
    if check_forbidden_paths(path, forbidden_paths):
        return False, f"Path forbidden: {path}"
    
    if check_forbidden_extensions(path, forbidden_exts):
        return False, f"File extension forbidden: {path}"
    
    return True, ""


def validate_write_file(params: Dict[str, Any], policy: Dict[str, Any]) -> Tuple[bool, str]:
    """Validate write_file operation."""
    required = ["path", "content"]
    for field in required:
        if field not in params:
            return False, f"Missing required field: {field}"
    
    path = params.get("path", "")
    content = params.get("content", "")
    
    if not isinstance(path, str) or not path:
        return False, "path must be non-empty string"
    
    if not isinstance(content, str):
        return False, "content must be string"
    
    atlas_config = policy.get("atlas_gate", {})
    forbidden_paths = atlas_config.get("forbidden_paths", {})
    forbidden_exts = atlas_config.get("forbidden_extensions", {})
    
    if check_forbidden_paths(path, forbidden_paths):
        return False, f"Path forbidden: {path}"
    
    if check_forbidden_extensions(path, forbidden_exts):
        return False, f"File extension forbidden: {path}"
    
    escape_patterns = atlas_config.get("escape_patterns", [])
    has_escape, pattern = check_escape_patterns(content, escape_patterns)
    if has_escape:
        return False, f"Code injection pattern detected: {pattern}"
    
    return True, ""


def validate_begin_session(params: Dict[str, Any]) -> Tuple[bool, str]:
    workspace_root = params.get("workspace_root", "")
    if not isinstance(workspace_root, str) or not workspace_root.startswith("/"):
        return False, "workspace_root must be an absolute path"
    return True, ""


def validate_plan_content(tool_name: str, params: Dict[str, Any]) -> Tuple[bool, str]:
    if tool_name == "save_plan":
        content = params.get("content")
        if not isinstance(content, str) or not content.strip():
            return False, "save_plan requires non-empty JSON plan content"
    return True, ""


def main():
    """Validate MCP tool usage against ATLAS-GATE policy."""
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("ERROR: Invalid JSON input", file=sys.stderr)
        sys.exit(1)
    
    policy = load_policy()
    atlas_config = policy.get("atlas_gate", {})
    code_quality_mode = policy.get("code_quality_mode", {})
    
    if not atlas_config.get("enabled", False):
        sys.exit(0)
    
    tool_name = extract_tool_name(payload)
    tool_params = extract_tool_args(payload)
    
    if not tool_name:
        if not has_tool_context(payload):
            # Nothing tool-specific to validate; avoid false-positive blocking.
            sys.exit(0)
        block("Tool name not provided")
    
    # If code quality mode is enabled with direct writes allowed,
    # allow direct write/read operations to bypass ATLAS-GATE
    # (code quality will be enforced by other hooks)
    if code_quality_mode.get("enabled", False) and code_quality_mode.get("allow_direct_writes", False):
        if tool_name in ["write_file", "read_file", "write_code", "read_code"]:
            sys.exit(0)
    
    if tool_name not in ATLAS_GATE_CANONICAL_TOOLS:
        block(
            f"Tool '{tool_name}' is not part of the current ATLAS-GATE-MCP contract",
            ["Use canonical bare MCP tool names exposed by ATLAS-GATE-MCP."],
        )

    if tool_name == "begin_session":
        allowed, msg = validate_begin_session(tool_params)
        if not allowed:
            block(f"begin_session validation failed: {msg}")
    elif tool_name == "read_file":
        allowed, msg = validate_read_file(tool_params, policy)
        if not allowed:
            block(f"read_file validation failed: {msg}")
    elif tool_name == "write_file":
        allowed, msg = validate_write_file(tool_params, policy)
        if not allowed:
            block(f"write_file validation failed: {msg}")
    elif tool_name in {"save_plan", "lint_plan"}:
        allowed, msg = validate_plan_content(tool_name, tool_params)
        if not allowed:
            block(f"{tool_name} validation failed: {msg}")

    sys.exit(0)


if __name__ == "__main__":
    main()
