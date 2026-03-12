# Hooks Broken - Root Cause & Fix

## Problem

Hooks stopped working after commit `94559e2`. They no longer fire in Windsurf Cascade chat.

## Root Cause

The `windsurf/hooks.json` was expanded from **5 hooks** to **30+ hooks** with additional metadata fields ("phase" attributes, nested hook chains, etc).

**Windsurf cannot handle that many hooks or that hook format.** The overly-complex configuration broke the hook loading system.

## The Fix

Revert `windsurf/hooks.json` to the minimal working version from commit 94559e2:

```json
{
  "hooks": {
    "pre_user_prompt": [
      {
        "command": "python3 /usr/local/share/windsurf-hooks/pre_user_prompt_gate.py",
        "show_output": true
      }
    ],
    "pre_write_code": [
      {
        "command": "python3 /usr/local/share/windsurf-hooks/pre_write_code_policy.py",
        "show_output": true
      }
    ],
    "pre_mcp_tool_use": [
      {
        "command": "python3 /usr/local/share/windsurf-hooks/pre_mcp_tool_use_allowlist.py",
        "show_output": true
      }
    ],
    "pre_run_command": [
      {
        "command": "python3 /usr/local/share/windsurf-hooks/pre_run_command_blocklist.py",
        "show_output": true
      }
    ],
    "post_write_code": [
      {
        "command": "python3 /usr/local/share/windsurf-hooks/post_write_verify.py",
        "show_output": true
      }
    ]
  }
}
```

This is now committed to the repo as the correct version.

## Deploy

```bash
# Copy the fixed hooks.json to system
sudo cp windsurf/hooks.json /etc/windsurf/hooks.json

# Restart Windsurf (close and reopen)
```

## Why This Works

1. **5 core hooks only** - Windsurf can handle this many
2. **Simple flat structure** - No nested "phase" metadata
3. **show_output: true** - Ensures hook output appears in Cascade
4. **Basic hook types** - Only the essential ones that Windsurf recognizes:
   - `pre_user_prompt` - Before user input
   - `pre_write_code` - Before code generation
   - `pre_mcp_tool_use` - Before tool calls
   - `pre_run_command` - Before command execution
   - `post_write_code` - After code written

## What These 5 Hooks Do

1. **pre_user_prompt_gate** - Validates user intent and plan references
2. **pre_write_code_policy** - Enforces code quality (no TODOs, stubs, escape patterns)
3. **pre_mcp_tool_use_allowlist** - Restricts to ATLAS-GATE tools only
4. **pre_run_command_blocklist** - Blocks direct shell execution
5. **post_write_verify** - Verifies written code after generation

## Verification

After deploying, test that hooks fire:

1. **In Windsurf Cascade**, generate code
2. **Look for hook output** showing policy checks, tool validation, etc.
3. **Test blocking**: Try to write code with `subprocess` - should be blocked
4. **Test tool restrictions**: Try to use non-canonical tools - should be blocked

## Historical Context

- Commit `94559e2` (initial): 5 hooks, working
- Later commits: Expanded to 30+ hooks with "phase" metadata and nested chains
- Result: Windsurf stopped loading hooks (too complex, unrecognized format)
- Fix: Reverted to minimal working version

## Going Forward

- Keep hooks.json simple (≤10 hooks)
- Only use recognized hook types (`pre_*`, `post_*`)
- No custom metadata like "phase" fields
- Test after any changes
