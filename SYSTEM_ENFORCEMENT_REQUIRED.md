# ATLAS-GATE-MCP System Enforcement Required

**Status:** ⚠️ HOOKS CONFIGURED BUT NOT ENFORCED AT SYSTEM LEVEL

---

## Current Situation

✅ **Hooks are deployed:** `/usr/local/share/windsurf-hooks/` (30 hooks, all executable)  
✅ **Hook registry exists:** `/etc/windsurf/hooks.json` (properly configured)  
⚠️ **Policy NOT enforced:** `/etc/windsurf/policy/policy.json` still in `"execution_profile": "standard"`

**Result:** Windsurf can still do whatever it wants because the system policy allows direct writes.

---

## What Needs to Change

### Current State (Unsafe)
```json
{
  "execution_profile": "standard",
  "code_quality_mode": {
    "mcp_only": true,
    "allow_direct_writes": false  // ← Ignored in standard mode
  },
  "block_commands_regex": ["^rm -rf /$", "^reboot$", "^shutdown$"]  // ← Weak
}
```

### Required State (Enforced)
```json
{
  "execution_profile": "execution_only",
  "code_quality_mode": {
    "mcp_only": true,
    "allow_direct_writes": false  // ← ENFORCED
  },
  "block_commands_regex": [".*"],  // ← Block ALL commands
  "mcp_tool_allowlist": [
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
    "commit_phase"
  ]  // ← ONLY these 19 tools allowed
}
```

---

## Hook Enforcement Chain (Once Enabled)

When `execution_profile` = `execution_only`:

### 1. **pre_mcp_tool_use_atlas_gate** (PRIMARY GATE)
```
Input: MCP tool request
├─ Is tool in canonical allowlist?
│  ├─ YES → Pass (exit 0)
│  └─ NO → BLOCK (exit 2)
Output: Only ATLAS-GATE-MCP tools allowed
```

### 2. **pre_write_code_escape_detection** (EXECUTION BLOCKER)
```
Input: Code write attempt
├─ Contains: subprocess, exec, eval, __import__, socket, ctypes, etc.?
│  ├─ YES → BLOCK (exit 2) - "Escape attempt detected"
│  └─ NO → Pass (exit 0)
Output: No escape primitives in code
```

### 3. **pre_run_command_kill_switch** (COMMAND BLOCKER)
```
Input: Direct shell command
├─ execution_profile == "execution_only"?
│  ├─ YES → BLOCK (exit 2) - "All commands blocked"
│  └─ NO → Pass (exit 0)
Output: Direct command execution impossible
```

### 4. **pre_filesystem_write_atlas_enforcement** (BOUNDARY ENFORCER)
```
Input: File write request
├─ Is path in protected list (/etc, /usr/local/share/windsurf-hooks, .ssh, .aws, etc.)?
│  ├─ YES → BLOCK (exit 2)
│  └─ NO → Check other rules
├─ Is file extension in forbidden list (.exe, .dll, .so, .pyc, .jar)?
│  ├─ YES → BLOCK (exit 2)
│  └─ NO → Pass (exit 0)
Output: Only legitimate files in legitimate locations
```

---

## How to Deploy System Enforcement

### Option 1: Via Root (Requires sudo)
```bash
sudo cp /home/kubuntux/Documents/windsurf-hooker/windsurf/policy/policy.json \
        /etc/windsurf/policy/policy.json

sudo cp /home/kubuntux/Documents/windsurf-hooker/windsurf/hooks.json \
        /etc/windsurf/hooks.json

# Verify
sudo cat /etc/windsurf/policy/policy.json | jq '.execution_profile'
# Should show: "execution_only"
```

### Option 2: Run Enforcement Verification
```bash
cd /home/kubuntux/Documents/windsurf-hooker
bash ENFORCE_ATLAS_GATE_MCP.sh
```

This tests (without modifying system files):
- ✅ Canonical tools pass through
- ✅ Non-canonical tools are blocked
- ✅ Escape patterns (subprocess, exec, eval) are blocked
- ✅ Direct commands are blocked
- ✅ Protected paths are blocked

---

## What Gets Blocked Once Enforced

### Code Patterns (pre_write_code_policy)
- ❌ `TODO`, `FIXME`, `XXX` markers
- ❌ `pass`, `NotImplementedError`, stub functions
- ❌ Hardcoded secrets (API keys, passwords)
- ❌ Insecure crypto (MD5, SHA1)
- ❌ Unguarded resources
- ❌ Bare `except:` handlers
- ❌ `eval()`, `exec()`, `pickle.loads()`

### Execution Patterns (pre_write_code_escape_detection)
- ❌ `subprocess.*`, `os.system`, `os.popen`
- ❌ `exec()`, `eval()`, `compile()`
- ❌ `__import__()`, `getattr()`, `setattr()`
- ❌ `socket.*`, `urllib.*`, `requests.*`, `httpx.*`
- ❌ `ctypes.*`, `cffi.*`
- ❌ Shell wrappers: `bash -c`, `sh -c`, `cmd /c`

### File Access (pre_filesystem_write_atlas_enforcement)
- ❌ Direct `open()` calls (use `write_file` tool instead)
- ❌ Direct path manipulation
- ❌ Binary file creation (.exe, .dll, .so, .pyc, .jar, .iso, .dmg)
- ❌ Protected paths (/.ssh, /.aws, /.env, /etc, /root, /var/log, etc.)

### Command Execution (pre_run_command_kill_switch)
- ❌ ALL direct shell commands blocked
- ❌ No `bash`, `sh`, `python -c` execution
- ❌ No subprocess invocation

### Tool Usage (pre_mcp_tool_use_atlas_gate)
- ❌ Native Windsurf tools (except ATLAS-GATE list)
- ❌ Custom executables
- ❌ Arbitrary "tools" not in allowlist

---

## What Remains Allowed

### Allowed Tools (19 ATLAS-GATE-MCP tools)
```
✅ begin_session                    - Start workspace session
✅ read_file                        - Read files (audited)
✅ write_file                       - Write files (requires PLAN signature)
✅ lint_plan                        - Validate plans
✅ save_plan                        - Save signed plan
✅ list_plans                       - View execution plans
✅ read_audit_log                   - Access audit trail
✅ verify_workspace_integrity       - Integrity check
✅ replay_execution                 - Replay past actions
✅ generate_attestation_bundle      - Create attestation
✅ verify_attestation_bundle        - Verify attestation
✅ export_attestation_bundle        - Export attestation
✅ generate_remediation_proposals   - Propose fixes
✅ list_proposals                   - View proposals
✅ generate_maturity_report         - Maturity assessment
✅ recovery_initiate                - Start recovery
✅ recovery_confirm                 - Confirm recovery
✅ recovery_status                  - Check recovery status
✅ commit_phase                     - Commit phase
```

### Allowed Code Patterns
- ✅ Complete, production-ready code
- ✅ Proper error handling (try/except with specific types)
- ✅ Logging and metrics
- ✅ Type hints and validation
- ✅ Documented, idiomatic implementations
- ✅ Security-conscious defaults

---

## Testing Without System Deployment

All hooks in the repo can be tested locally to verify enforcement works:

```bash
cd /home/kubuntux/Documents/windsurf-hooker

# Test 1: Non-canonical tool blocked
echo '{"tool_info": {"tool_name": "exec", "arguments": {}}}' | \
  python3 windsurf-hooks/pre_mcp_tool_use_atlas_gate.py
# Expected: Exit 2 (BLOCKED)

# Test 2: Canonical tool allowed
echo '{"tool_info": {"tool_name": "read_file", "arguments": {"path": "test.md"}}}' | \
  python3 windsurf-hooks/pre_mcp_tool_use_atlas_gate.py
# Expected: Exit 0 (ALLOWED)

# Test 3: Escape patterns blocked
echo '{"tool_info": {"edits": [{"path": "test.py", "new_string": "import subprocess"}]}}' | \
  python3 windsurf-hooks/pre_write_code_escape_detection.py
# Expected: Exit 2 (in execution_only mode)
```

---

## Verification Checklist

- [x] Hooks deployed to `/usr/local/share/windsurf-hooks/` (30 hooks)
- [x] Hook registry exists at `/etc/windsurf/hooks.json`
- [x] Policy file exists at `/etc/windsurf/policy/policy.json`
- [ ] **REQUIRED:** Update policy to `execution_profile: "execution_only"`
- [ ] **REQUIRED:** Update policy to `block_commands_regex: [".*"]`
- [ ] **REQUIRED:** Limit `mcp_tool_allowlist` to ATLAS-GATE tools only
- [ ] Verify Windsurf reads from `/etc/windsurf/` at startup
- [ ] Test that enforcement actually prevents unwanted operations

---

## Summary

**The hooks are ready, but the system enforcement is not active.**

To enforce ATLAS-GATE-MCP-only code writing:

1. **Update `/etc/windsurf/policy/policy.json`** to:
   - `execution_profile: "execution_only"`
   - `block_commands_regex: [".*"]`
   - `mcp_tool_allowlist: [ATLAS-GATE tools only]`

2. **Restart Windsurf** so it loads the new policy

3. **All code writes will then be blocked** except through ATLAS-GATE-MCP tools

Currently, without this change, Windsurf can bypass all hooks because the policy allows direct writes in "standard" mode.
