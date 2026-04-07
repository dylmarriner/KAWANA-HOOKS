#!/usr/bin/env python3
"""
Antigravity Plan Hook — validates ATLAS-GATE-MCP planning tool payloads.

This hook mirrors the current ATLAS-GATE-MCP ANTIGRAVITY tool contract:
- canonical tool names are bare MCP names (`lint_plan`, `save_plan`)
- plan artifacts are strict JSON
- schema follows the live ATLAS-GATE JSON planning contract
"""
import json
import sys
import re
from pathlib import Path

def fail(msg):
    print(f"ANTIGRAVITY_POLICY_VIOLATION: {msg}")
    sys.exit(1)

def main():
    try:
        payload = json.load(sys.stdin)
    except Exception as e:
        print(f"WARN: Failed to parse input JSON in pre_mcp_tool_antigravity.py: {e}", file=sys.stderr)
        sys.exit(0)

    tool_name = (
        payload.get("tool_name")
        or payload.get("name")
        or payload.get("tool", {}).get("name", "")
        or payload.get("params", {}).get("name", "")
        or ""
    )
    args = (
        payload.get("arguments")
        or payload.get("parameters")
        or payload.get("params", {}).get("arguments")
        or {}
    )

    if tool_name in ["save_plan", "lint_plan"]:
        content = args.get("content", "")
        if tool_name == "save_plan" and not content:
            fail("Plan content is empty or missing.")

        if tool_name == "lint_plan" and not any(k in args for k in ["content", "path", "signature"]):
            fail("lint_plan requires one of: content, path, or signature.")

        if not content:
            print(json.dumps({"allow": True}))
            sys.exit(0)

        # Parse JSON plan
        try:
            plan = json.loads(content)
        except json.JSONDecodeError as e:
            fail(f"Plan is not valid JSON: {e}")

        # --- 1. Check required top-level keys ---
        required_keys = [
            "role",
            "status",
            "plan_metadata",
            "scope_and_constraints",
            "phase_definitions",
            "path_allowlist",
            "verification_gates",
            "forbidden_actions",
            "rollback_failure_policy",
        ]
        for key in required_keys:
            if key not in plan:
                fail(f"Plan missing required key: '{key}'")

        # --- 2. Validate role is ANTIGRAVITY ---
        if plan.get("role") != "ANTIGRAVITY":
            fail(f"Plan 'role' must be 'ANTIGRAVITY', got '{plan.get('role')}'")

        # --- 3. Validate status is APPROVED ---
        if plan.get("status") != "APPROVED":
            fail(f"Plan 'status' must be 'APPROVED', got '{plan.get('status')}'")

        # --- 4. Validate plan_metadata ---
        metadata = plan.get("plan_metadata", {})
        required_metadata = ["plan_id", "version", "author", "timestamp", "governance"]
        for key in required_metadata:
            if key not in metadata:
                fail(f"plan_metadata missing required key: '{key}'")

        # --- 5. Validate scope_and_constraints ---
        scope = plan.get("scope_and_constraints", {})
        if "objective" not in scope:
            fail("scope_and_constraints missing 'objective'")
        if "affected_files" not in scope:
            fail("scope_and_constraints missing 'affected_files'")
        if "constraints" not in scope:
            fail("scope_and_constraints missing 'constraints'")

        # --- 6. Validate phase_definitions ---
        phases = plan.get("phase_definitions", [])
        if not phases or not isinstance(phases, list):
            fail("phase_definitions must be a non-empty array")

        required_phase_fields = [
            "phase_id",
            "objective",
            "allowed_operations",
            "forbidden_operations",
            "required_intent_artifacts",
            "verification_commands",
            "expected_outcomes",
            "failure_stop_conditions",
        ]
        for i, phase in enumerate(phases):
            for field in required_phase_fields:
                if field not in phase:
                    fail(f"Phase {i} missing required field: '{field}'")

        # --- 7. Validate path_allowlist ---
        allowlist = plan.get("path_allowlist", [])
        if not isinstance(allowlist, list) or not allowlist:
            fail("path_allowlist must be a non-empty array")

        # --- 8. Check for forbidden patterns (stubs, TODO, FIXME, etc.) ---
        stub_patterns = ["TODO", "FIXME", "XXX", "HACK", "stub", "mock", "placeholder", "TBD", "WIP"]
        content_str = json.dumps(plan, indent=2)
        for pattern in stub_patterns:
            if re.search(r'\b' + re.escape(pattern) + r'\b', content_str, re.IGNORECASE):
                fail(f"Plan contains forbidden pattern '{pattern}' — plans must be concrete, not stubs")

        # --- 9. Check for ambiguous language in objectives ---
        ambiguous_patterns = ["may", "should", "if possible", "optional", "try to", "attempt to"]
        
        # Check overall objective
        overall_objective = plan.get("scope_and_constraints", {}).get("objective", "")
        for pattern in ambiguous_patterns:
            if re.search(r'\b' + re.escape(pattern) + r'\b', overall_objective, re.IGNORECASE):
                fail(f"Overall objective contains ambiguous language '{pattern}' — plans must be deterministic")
                
        # Check phase objectives
        for i, phase in enumerate(phases):
            phase_objective = phase.get("objective", "")
            for pattern in ambiguous_patterns:
                if re.search(r'\b' + re.escape(pattern) + r'\b', phase_objective, re.IGNORECASE):
                    fail(f"Phase {i} objective contains ambiguous language '{pattern}' — plans must be deterministic")

    print(json.dumps({"allow": True}))
    sys.exit(0)

if __name__ == "__main__":
    main()
