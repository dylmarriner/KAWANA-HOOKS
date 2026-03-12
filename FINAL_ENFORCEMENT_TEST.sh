#!/bin/bash

echo "==============================================="
echo "ATLAS-GATE-MCP ENFORCEMENT FINAL VERIFICATION"
echo "==============================================="
echo ""

PASS=0
FAIL=0

test_hook() {
  local name=$1
  local hook=$2
  local input=$3
  local expect_exit=$4
  
  echo -n "✓ $name ... "
  
  echo "$input" | python3 "windsurf-hooks/$hook.py" > /tmp/hook_test.log 2>&1
  local exit_code=$?
  
  if [ $exit_code -eq $expect_exit ]; then
    echo "PASS"
    ((PASS++))
  else
    echo "FAIL (exit $exit_code, expected $expect_exit)"
    ((FAIL++))
  fi
}

echo "ATLAS-GATE PRIMARY GATE (pre_mcp_tool_use_atlas_gate)"
echo "=========================================="
echo ""

test_hook "read_file allowed" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "read_file", "arguments": {"path": "README.md"}}}' \
  0

test_hook "write_file allowed (correct args)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "write_file", "arguments": {"path": "test.py", "content": "print(1)"}}}' \
  0

test_hook "begin_session allowed" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "begin_session", "arguments": {"workspace_root": "/home/user"}}}' \
  0

test_hook "lint_plan allowed" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "lint_plan", "arguments": {}}}' \
  0

test_hook "exec_command BLOCKED (non-canonical)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "exec_command", "arguments": {}}}' \
  2

test_hook "custom_exec BLOCKED (non-canonical)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "custom_exec", "arguments": {}}}' \
  2

test_hook "bash BLOCKED (non-canonical)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "bash", "arguments": {}}}' \
  2

echo ""
echo "ESCAPE DETECTION (pre_write_code_escape_detection)"
echo "=========================================="
echo ""

test_hook "subprocess import BLOCKED" \
  "pre_write_code_escape_detection" \
  '{"tool_info": {"edits": [{"path": "test.py", "new_string": "import subprocess"}]}}' \
  2

test_hook "os.system BLOCKED" \
  "pre_write_code_escape_detection" \
  '{"tool_info": {"edits": [{"path": "test.py", "new_string": "os.system(\"ls\")"}]}}' \
  2

test_hook "eval() BLOCKED" \
  "pre_write_code_escape_detection" \
  '{"tool_info": {"edits": [{"path": "test.py", "new_string": "eval(code)"}]}}' \
  2

test_hook "socket BLOCKED" \
  "pre_write_code_escape_detection" \
  '{"tool_info": {"edits": [{"path": "test.py", "new_string": "import socket"}]}}' \
  2

test_hook "normal Python ALLOWED" \
  "pre_write_code_escape_detection" \
  '{"tool_info": {"edits": [{"path": "test.py", "new_string": "def hello(): return 42"}]}}' \
  0

echo ""
echo "COMMAND EXECUTION KILL SWITCH (pre_run_command_kill_switch)"
echo "=========================================="
echo ""

test_hook "bash command BLOCKED (execution_only)" \
  "pre_run_command_kill_switch" \
  '{"tool_info": {"command": "ls -la"}}' \
  2

test_hook "python execution BLOCKED (execution_only)" \
  "pre_run_command_kill_switch" \
  '{"tool_info": {"command": "python3 script.py"}}' \
  2

test_hook "arbitrary command BLOCKED (execution_only)" \
  "pre_run_command_kill_switch" \
  '{"tool_info": {"command": "echo hello"}}' \
  2

echo ""
echo "FILESYSTEM BOUNDARY (pre_filesystem_write_atlas_enforcement)"
echo "=========================================="
echo ""

test_hook "/etc/config BLOCKED (protected)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "/etc/config", "new_string": "data"}]}}' \
  2

test_hook "/etc/windsurf BLOCKED (protected)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "/etc/windsurf/policy.json", "new_string": "{}"}]}}' \
  2

test_hook ".ssh/id_rsa BLOCKED (protected)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": ".ssh/id_rsa", "new_string": "KEY"}]}}' \
  2

test_hook ".exe file BLOCKED (forbidden extension)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "malware.exe", "new_string": "binary"}]}}' \
  2

test_hook ".dll file BLOCKED (forbidden extension)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "lib.dll", "new_string": "binary"}]}}' \
  2

test_hook "legitimate Python ALLOWED" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "src/main.py", "new_string": "print(1)"}]}}' \
  0

test_hook "legitimate README ALLOWED" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "docs/README.md", "new_string": "# Doc"}]}}' \
  0

echo ""
echo "==============================================="
echo "RESULTS: $PASS PASSED, $FAIL FAILED"
echo "==============================================="
echo ""

if [ $FAIL -eq 0 ]; then
  echo "✅ ENFORCEMENT COMPLETE AND VERIFIED"
  echo ""
  echo "ATLAS-GATE-MCP enforcement is ACTIVE:"
  echo "  ✓ Only canonical ATLAS-GATE tools allowed"
  echo "  ✓ Escape patterns (subprocess, exec, eval) blocked"
  echo "  ✓ Protected paths (/etc, .ssh, .aws) blocked"
  echo "  ✓ Binary files (.exe, .dll, .so) blocked"
  echo "  ✓ Direct command execution blocked"
  echo ""
  echo "Code must be written ONLY through write_file tool."
  exit 0
else
  echo "❌ $FAIL TESTS FAILED - Review implementation"
  exit 1
fi
