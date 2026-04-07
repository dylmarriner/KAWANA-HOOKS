#!/usr/bin/env python3
"""
Plan Policy Hook — Enforces JSON plan structure compliance for ATLAS-GATE-MCP.
Only activates when JSON plans are being written to docs/plans/.
- Checks all required top-level keys
- Validates each phase has the 8 required fields
- Checks for forbidden patterns (stubs, ambiguous language)
- Enforces JSON structure and validity
"""
import json
import re
import sys
from pathlib import Path

DEBT_FILE = Path("/tmp/antigravity_debt.json")


def fail(msg):
    print(f"PLAN_POLICY_VIOLATION: {msg}")
    sys.exit(1)


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception as e:
        print(f"WARN: Failed to parse input JSON in pre_write_plan_policy.py: {e}", file=sys.stderr)
        sys.exit(0)

    path = payload.get("path", "")
    # ATLAS-GATE-MCP plans are canonical JSON artifacts under docs/plans/
    if not ("docs/plans/" in path and path.endswith(".json")):
        sys.exit(0)

    content = payload.get("content", "")
    if not content:
        sys.exit(0)

    # Parse JSON plan
    try:
        plan = json.loads(content)
    except json.JSONDecodeError as e:
        fail(f"Plan is not valid JSON: {e}")

    # --- 1. Check required top-level keys (exact ATLAS-GATE keys) ---
    required_keys = [
        "atlas_gate_plan_signature",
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
            fail(f"Plan missing mandatory key: '{key}'")

    # --- 2. Validate role and status ---
    if plan.get("role") != "ANTIGRAVITY":
        fail(f"Plan 'role' must be 'ANTIGRAVITY', got '{plan.get('role')}'")

    if plan.get("status") != "APPROVED":
        fail(f"Plan 'status' must be 'APPROVED', got '{plan.get('status')}'")

    # --- 3. Validate phase fields ---
    phases = plan.get("phase_definitions", [])
    if not phases:
        fail("Plan has no phases defined in 'phase_definitions'")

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
        if not isinstance(phase, dict):
            fail(f"Phase {i} is not an object")
        for field in required_phase_fields:
            if field not in phase:
                fail(f"Phase {i} missing required field: '{field}'")

        # Phase IDs must be UPPERCASE_WITH_UNDERSCORES
        phase_id = phase.get("phase_id", "")
        if not re.match(r'^[A-Z_][A-Z0-9_]*$', phase_id):
            fail(f"Phase {i} has invalid phase_id '{phase_id}' — must be UPPERCASE_WITH_UNDERSCORES")

    # --- 4. HARD BLOCK patterns in plan ---
    stub_patterns = ["TODO", "FIXME", "XXX", "HACK", "stub", "mock", "placeholder", "TBD", "WIP"]
    content_str = json.dumps(plan, indent=2)
    for pat in stub_patterns:
        if re.search(r'\b' + re.escape(pat) + r'\b', content_str, re.IGNORECASE):
            fail(f"HARD_BLOCK: Plan contains forbidden pattern '{pat}'. Plans must not prescribe stubs or non-real code.")

    # --- 5. Check for ambiguous language (non-deterministic plans) in objectives ---
    ambiguous_patterns = ["may", "should", "if possible", "optional", "try to", "attempt to"]
    
    overall_objective = plan.get("scope_and_constraints", {}).get("objective", "")
    for pat in ambiguous_patterns:
        if re.search(r'\b' + re.escape(pat) + r'\b', overall_objective, re.IGNORECASE):
            fail(f"AMBIGUOUS_LANGUAGE: Overall objective contains non-deterministic language '{pat}' — plans must be concrete and enforceable")
            
    for i, phase in enumerate(phases):
        phase_objective = phase.get("objective", "")
        for pat in ambiguous_patterns:
            if re.search(r'\b' + re.escape(pat) + r'\b', phase_objective, re.IGNORECASE):
                fail(f"AMBIGUOUS_LANGUAGE: Phase {i} objective contains non-deterministic language '{pat}' — plans must be concrete and enforceable")

    # --- 6. Remediation Gate --- if The Auditor detected debt, enforce it
    if DEBT_FILE.exists():
        try:
            debt = json.loads(DEBT_FILE.read_text())
            if debt.get("debt_found"):
                plan_id = plan.get("plan_metadata", {}).get("plan_id", "")
                if "REMEDIATION" not in plan_id and "FIX" not in plan_id and "REPAIR" not in plan_id:
                    fail(
                        f"DEBT_GATE: Technical debt exists in {debt.get('count', '?')} location(s). "
                        f"Your plan MUST address this debt before proposing new features. "
                        f"Add 'REMEDIATION' or 'FIX' to the plan_id."
                    )
        except:
            pass  # If debt file is malformed, don't block

    sys.exit(0)


if __name__ == "__main__":
    main()
