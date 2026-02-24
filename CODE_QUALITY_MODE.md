# Code Quality Mode: Direct Writes with Enforcement

## Overview

Code Quality Mode allows direct file writes (bypassing ATLAS-GATE MCP gating) while maintaining strict code quality enforcement. This enables faster development iteration without sacrificing code standards.

## Configuration

```json
"code_quality_mode": {
  "enabled": true,
  "description": "Enforce code quality standards (no TODOs, stubs, incomplete code) on ALL writes, regardless of gate type",
  "enforce_completeness": true,
  "enforce_documentation": false,
  "enforce_execution_safety": true,
  "enforce_file_guardrails": false,
  "allow_direct_writes": true,
  "always_run_quality_checks": true
}
```

## What's Allowed

When Code Quality Mode is enabled:

- **Direct writes** via `write_file`, `read_file` tools (no ATLAS-GATE required)
- **Code writes** via `write_code`, `read_code` tools
- **Bypass ATLAS-GATE gating** for these operations
- **Bypass allowlist restrictions** for these operations

## What's Still Enforced

Even with direct writes, all code quality checks run:

### Mandatory Enforcement
- ✓ **No TODOs/FIXMEs/XXX** - `pre_write_completeness` hook
- ✓ **No stub functions** - Empty bodies, pass statements, NotImplementedError
- ✓ **No mock data** - Placeholder returns, fake values
- ✓ **No incomplete code** - Ellipsis, pseudocode, commented-out logic
- ✓ **No command execution** - `pre_write_command_execution_blocker` hook blocks:
  - subprocess calls
  - os.system, os.popen
  - eval, exec, compile, __import__
  - Dynamic code loading
  - Network command execution (curl, wget via shell)

### Optional Enforcement (configurable)
- Documentation (when `enforce_documentation: true`)
- File guardrails (when `enforce_file_guardrails: true`)
- Language compliance (when enabled)

## Hook Flow

When writing code with Code Quality Mode enabled:

```
write_file / write_code
    ↓
pre_mcp_tool_use_atlas_gate (checks policy)
  → code_quality_mode.allow_direct_writes = true
  → BYPASS ATLAS-GATE, ALLOW WRITE
    ↓
pre_mcp_tool_use_allowlist (checks policy)
  → code_quality_mode.allow_direct_writes = true
  → BYPASS ALLOWLIST, ALLOW WRITE
    ↓
pre_write_code hooks (executed in order):
  1. pre_write_code_escape_detection → blocks injection patterns
  2. pre_write_code_policy → checks policy compliance
  3. pre_write_completeness → blocks TODOs, stubs, incomplete code ✓ MANDATORY
  4. pre_write_comprehensive_comments → documentation (optional)
  5. pre_write_command_execution_blocker → blocks shell/exec patterns ✓ MANDATORY
  6. pre_write_file_guardrails → validates file operations (optional)
  7. pre_write_language_compliance → checks language setup (optional)
    ↓
pre_write_enforcer
  → Deterministic 5-phase enforcement ✓ MANDATORY
    ↓
WRITE SUCCEEDS (or blocked by quality violations)
```

## Disabled (ATLAS-GATE still enforces these)

- Read/write to forbidden paths (/.ssh, /.aws, /.env, /etc, /sys, /proc, /root, /var/log)
- Forbidden extensions (.exe, .dll, .so, .bin, .jar, .iso)
- Code injection patterns in parameters

## Modes Explained

### Standard Mode (atlas_gate_enabled: true, direct_writes: false)
- All writes MUST route through atlas_gate.write tool
- ATLAS-GATE validates paths and injection patterns
- Code quality checks still run

### Code Quality Mode (atlas_gate_enabled: true, direct_writes: true)
- Writes can use write_file or write_code directly
- ATLAS-GATE restrictions bypassed for these operations
- Code quality checks ALWAYS RUN
- Execution patterns still blocked

### Locked Mode (execution_profile: locked)
- ALL code writes blocked immediately
- Used as panic button/emergency kill switch
- Requires administrator to reset

## Switching Modes

To enable Code Quality Mode in policy:

```bash
# Edit /etc/windsurf/policy/policy.json or repo windsurf/policy/policy.json

{
  "code_quality_mode": {
    "enabled": true,
    "allow_direct_writes": true,
    "always_run_quality_checks": true
  }
}
```

Then redeploy:
```bash
sudo ./deploy.sh
```

## Examples

### Allowed (with Code Quality Mode)
```python
# Direct write, completes successfully
def calculate_factorial(n: int) -> int:
    """Calculate factorial of n."""
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0:
        return 1
    return n * calculate_factorial(n - 1)
```

### Blocked (execution patterns)
```python
# Error: subprocess pattern detected
import subprocess
result = subprocess.run(["ls", "-la"])  # ✗ BLOCKED
```

### Blocked (incomplete code)
```python
# Error: TODO marker found
def login_user(username, password):
    # TODO: hash password
    pass  # ✗ BLOCKED
```

### Blocked (mock data)
```python
# Error: Placeholder return
def get_user_by_id(user_id):
    return None  # ✗ BLOCKED
```

## Testing

Test that direct writes work:
```bash
echo '{"tool_name": "write_file"}' | python3 pre_mcp_tool_use_atlas_gate.py
# Output: (silent, exit 0)
```

Test that code quality is still enforced:
```bash
python3 -c '
import json
payload = {
    "tool_info": {
        "edits": [{"path": "x.py", "new_string": "# TODO\\npass"}]
    }
}
print(json.dumps(payload))
' | python3 pre_write_completeness.py
# Output: BLOCKED: Code is incomplete
```

## Performance Impact

- Code Quality Mode slightly faster (no ATLAS-GATE parameter validation)
- Still enforces all semantic checks (completeness, execution patterns)
- Recommended for: Development iterations, feature branches, internal code
- Not recommended for: Sensitive operations, production deployments, security-critical code

## Compliance

Code Quality Mode maintains compliance with:
- ✓ No incomplete code (TODOs, FIXMEs, stubs)
- ✓ No command execution escapes
- ✓ 100% enforcer validation
- ✗ Removes: Path isolation, extension filtering

Use Standard Mode (ATLAS-GATE enabled, direct_writes: false) for maximum security.
