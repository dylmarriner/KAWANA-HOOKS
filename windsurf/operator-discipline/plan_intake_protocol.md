# Plan Intake Protocol

**Before Windsurf touches a plan, validate it.**

This is the operator's responsibility. Implement in your planning/orchestration layer.

## Validation Checklist

### 1. ATLAS-GATE Plan Schema Validation
```
✓ Plan is valid JSON
✓ Root object contains these required keys:
    - atlas_gate_plan_signature
    - role
    - status
    - plan_metadata
    - scope_and_constraints
    - phase_definitions
    - path_allowlist
    - verification_gates
    - forbidden_actions
    - rollback_failure_policy
✓ role == "ANTIGRAVITY"
✓ status == "APPROVED"
✓ phase_definitions is a non-empty array
✓ Each phase contains the 8 ATLAS-GATE required fields
```

### 2. Plan Hash Confirmation
```
✓ Canonicalize JSON plan content exactly as ATLAS-GATE does
✓ Verify embedded `atlas_gate_plan_signature` or compare against expected signature
✓ Persist signature/hash in session context for immutability checks
```

### 3. Plan Approval Confirmation
```
✓ Plan has been reviewed and approved
✓ (Optional) Get explicit go/no-go signal
✓ (Optional) Signature verification if required
```

### 4. Workspace Scope Matching
```
✓ Plan scope (if declared) matches workspace root
✓ All paths in plan steps are within workspace
✓ No protected paths in write operations
```

### 5. Tool Whitelist Confirmation
```
✓ Each phase allowed operation maps to ATLAS-GATE-MCP tool names
✓ No legacy names such as `atlas_gate.*` or `mcp_atlas-gate-mcp_*`
✓ No disallowed or unknown tools
```

### 6. Phase Validation
```
For each phase:
  ✓ phase_id is deterministic and uppercase with underscores
  ✓ objective is concrete and plain English
  ✓ allowed_operations are explicitly listed
  ✓ verification_commands are fully specified
  ✓ failure_stop_conditions are explicit and non-ambiguous
```

### 7. Determinism Check
```
✓ Plan is deterministic (no ambiguous language such as may/should/optional)
✓ All randomness and variation is represented explicitly in phase_definitions
✓ Execution order is fixed by the phase list
```

## Rejection Criteria

Reject plan if:
- Schema invalid
- Hash mismatch
- Contains disallowed tools or non-canonical MCP names
- Ambiguous phase definitions
- Paths outside workspace
- Writes to protected paths
- Missing required fields
- Non-deterministic structure

## Approval Signal

Only when ALL checks pass:
```json
{
  "status": "approved",
  "plan_signature": "...",
  "validated_at": "...",
  "validator": "...",
  "scope": "..."
}
```

Pass this to Windsurf executor.

## No Plan Modifications

Once approved and passed to Windsurf:
- Plan is immutable
- Windsurf will verify signature/hash continuity at each step
- Any modification is detected and rejected
- Audit trail is preserved

This ensures execution determinism.
