# Execution Lifecycle Workflow

The canonical workflow Windsurf must follow. No branching except as explicitly defined in the plan.

## Phases

### 1. BEGIN_SESSION
- Invoke `begin_session`
- Transition session state to ACTIVE
- Capture session ID
- Initialize plan hash
- Verify workspace exists

### 2. FOR EACH PLAN STEP

#### 2a. CREATE INTENT ARTIFACT (required for write_file)
If step is write_file:
- Create `<target_path>.intent.md` BEFORE calling write_file
- Include 9 sections:
  1. **Purpose** - Plain English explanation (min 30 chars, no code symbols)
  2. **Authority** - "Plan Signature: <sig>\nPhase ID: <phase_id>"
  3. **Inputs** - What this operation depends on
  4. **Outputs** - What files/state are created/modified
  5. **Invariants** - Rules that must hold (e.g., "Coverage > 80%")
  6. **Failure Modes** - How this can fail
  7. **Debug Signals** - Observable markers for debugging
  8. **Out-of-Scope** - Explicit boundaries

#### 2b. INVOKE TOOL WITH AUTHORIZATION
```
loop:
  - Validate step schema
  - Verify plan hash unchanged
  - For write_file: verify intent artifact exists and validates
  - For write_file: pass plan_signature and phase_id to tool
  - Invoke tool with exact arguments
  - Capture response
  - Append to audit trail
  - Verify response status
  - On failure: HALT (do not continue)
```

**No:**
- Retry on transient failure
- Repair arguments
- Substitute tools
- Reorder steps
- Merge steps
- Skip steps

**On step failure:**
- Preserve full context
- Return error to caller
- Do NOT attempt recovery
- Antigravity decides next action

### 3. VERIFY WORKSPACE
After all steps complete:
- Invoke `verify_workspace_integrity`
- Confirm no unexpected mutations
- Confirm all expected files exist
- Confirm permissions correct

### 4. OPTIONAL: GENERATE ATTESTATION
For production plans or high-risk operations:
- Invoke `generate_attestation_bundle`
- Capture immutable proof of execution
- Include plan hash, step list, responses
- Return bundle to caller

### 5. END_SESSION
- Invoke `end_session`
- Transition session state to CLOSED
- Flush audit trail
- Return results

## Failure Handling

```
FAIL FAST
FAIL LOUD
FAIL STRUCTURED
```

Return:
```json
{
  "status": "failed",
  "step_id": "...",
  "tool": "...",
  "error": "...",
  "plan_hash": "...",
  "audit_trail": [...]
}
```

**Never attempt partial success unless explicitly supported by plan.**

## Determinism

- No randomness in decision-making
- All branches explicit in plan
- Session ID deterministic from plan hash
- RPC IDs deterministic from session + step index
- No concurrent execution
- No speculation

## Audit Trail

At each step, capture and persist:
- plan_hash (verify immutability)
- step_index
- tool_name
- arguments (sanitized)
- response (full, including errors)
- timestamp (ISO8601)
- session_id

Never discard audit data.
