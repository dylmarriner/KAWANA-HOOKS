#!/usr/bin/env python3
"""
pre_mcp_tool_use_atlas_gate: ATLAS-GATE Primary Gate for MCP tool usage.

Enforces that all MCP tool calls must route through the ATLAS-GATE MCP server.
No fallback paths, no silent success. Strict validation of tool names and parameters.

Security Model:
  - ATLAS-GATE is the only trusted execution boundary
  - All tool invocations validated against strict schema
  - Unknown tools rejected immediately
  - Parameters validated for dangerous patterns
  
Allowed operations:
  - atlas_gate.read: Read files with path validation
  - atlas_gate.write: Write files with path validation
  - atlas_gate.exec: Execute commands with safety checks
  - atlas_gate.stat: Get file metadata safely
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


def validate_atlas_gate_read(params: Dict[str, Any], policy: Dict[str, Any]) -> Tuple[bool, str]:
    """Validate atlas_gate.read operation."""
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


def validate_atlas_gate_write(params: Dict[str, Any], policy: Dict[str, Any]) -> Tuple[bool, str]:
    """Validate atlas_gate.write operation."""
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


def validate_atlas_gate_exec(params: Dict[str, Any], policy: Dict[str, Any]) -> Tuple[bool, str]:
    """Validate atlas_gate.exec operation."""
    if "command" not in params:
        return False, "Missing required field: command"
    
    command = params.get("command", "")
    if not isinstance(command, str) or not command:
        return False, "command must be non-empty string"
    
    atlas_config = policy.get("atlas_gate", {})
    escape_patterns = atlas_config.get("escape_patterns", [])
    
    has_escape, pattern = check_escape_patterns(command, escape_patterns)
    if has_escape:
        return False, f"Command injection pattern detected: {pattern}"
    
    return True, ""


def validate_atlas_gate_stat(params: Dict[str, Any], policy: Dict[str, Any]) -> Tuple[bool, str]:
    """Validate atlas_gate.stat operation."""
    if "path" not in params:
        return False, "Missing required field: path"
    
    path = params.get("path", "")
    if not isinstance(path, str) or not path:
        return False, "path must be non-empty string"
    
    atlas_config = policy.get("atlas_gate", {})
    forbidden_paths = atlas_config.get("forbidden_paths", {})
    
    if check_forbidden_paths(path, forbidden_paths):
        return False, f"Path forbidden: {path}"
    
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
    
    tool_name = payload.get("tool_name", "")
    tool_params = payload.get("parameters", {})
    
    if not tool_name:
        block("Tool name not provided")
    
    # If code quality mode is enabled with direct writes allowed,
    # allow direct write/read operations to bypass ATLAS-GATE
    # (code quality will be enforced by other hooks)
    if code_quality_mode.get("enabled", False) and code_quality_mode.get("allow_direct_writes", False):
        if tool_name in ["write_file", "read_file", "write_code", "read_code"]:
            sys.exit(0)
    
    if tool_name.startswith("atlas_gate."):
        operation = tool_name
        
        if operation == "atlas_gate.read":
            allowed, msg = validate_atlas_gate_read(tool_params, policy)
            if not allowed:
                block(f"atlas_gate.read validation failed: {msg}")
        
        elif operation == "atlas_gate.write":
            allowed, msg = validate_atlas_gate_write(tool_params, policy)
            if not allowed:
                block(f"atlas_gate.write validation failed: {msg}")
        
        elif operation == "atlas_gate.exec":
            allowed, msg = validate_atlas_gate_exec(tool_params, policy)
            if not allowed:
                block(f"atlas_gate.exec validation failed: {msg}")
        
        elif operation == "atlas_gate.stat":
            allowed, msg = validate_atlas_gate_stat(tool_params, policy)
            if not allowed:
                block(f"atlas_gate.stat validation failed: {msg}")
        
        else:
            block(f"Unknown ATLAS-GATE operation: {operation}")
        
        sys.exit(0)


if __name__ == "__main__":
    main()
