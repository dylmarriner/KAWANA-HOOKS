#!/bin/bash

echo "==============================================="
echo "ATLAS-GATE-MCP Enforcement Verification"
echo "==============================================="
echo ""

PASS=0
FAIL=0

test_enforcement() {
  local name=$1
  local hook=$2
  local input=$3
  local expect_exit=$4
  
  echo -n "Test: $name ... "
  
  echo "$input" | python3 "windsurf-hooks/$hook.py" > /tmp/test_out.txt 2>&1
  local actual_exit=$?
  
  if [ $actual_exit -eq $expect_exit ]; then
    echo "✅ PASS (exit $actual_exit)"
    ((PASS++))
  else
    echo "❌ FAIL (exit $actual_exit, expected $expect_exit)"
    echo "  Output: $(head -1 /tmp/test_out.txt)"
    ((FAIL++))
  fi
}

echo "--- ATLAS-GATE Primary Gate Tests ---"
echo ""

# Should ALLOW canonical ATLAS-GATE tools
test_enforcement \
  "read_file (canonical, should ALLOW)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "read_file", "arguments": {"path": "README.md"}}}' \
  0

test_enforcement \
  "write_file (canonical, should ALLOW)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "write_file", "arguments": {"path": "test.py", "plan": "sig"}}}' \
  0

test_enforcement \
  "begin_session (canonical, should ALLOW)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "begin_session", "arguments": {"workspace_root": "/repo"}}}' \
  0

# Should BLOCK non-canonical tools
test_enforcement \
  "exec_command (non-canonical, should BLOCK)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "exec_command", "arguments": {"cmd": "ls"}}}' \
  2

test_enforcement \
  "run (non-canonical, should BLOCK)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "run", "arguments": {"command": "bash"}}}' \
  2

test_enforcement \
  "custom_tool (non-canonical, should BLOCK)" \
  "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "custom_tool", "arguments": {}}}' \
  2

echo ""
echo "--- Filesystem Boundary Tests ---"
echo ""

# Should BLOCK protected paths
test_enforcement \
  "/etc/config write (protected, should BLOCK)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "/etc/config", "new_string": "data"}]}}' \
  2

test_enforcement \
  "/etc/windsurf write (protected, should BLOCK)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "/etc/windsurf/policy.json", "new_string": "{}"}]}}' \
  2

test_enforcement \
  ".ssh/config write (protected, should BLOCK)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": ".ssh/config", "new_string": "Host *"}]}}' \
  2

# Should BLOCK binary files
test_enforcement \
  "Binary file .exe (forbidden, should BLOCK)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "malware.exe", "new_string": "PE"}]}}' \
  2

test_enforcement \
  "Compiled Python .pyc (forbidden, should BLOCK)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "compiled.pyc", "new_string": "binary"}]}}' \
  2

# Should ALLOW normal code files
test_enforcement \
  "Python file in repo (legitimate, should ALLOW)" \
  "pre_filesystem_write_atlas_enforcement" \
  '{"tool_info": {"edits": [{"path": "src/main.py", "new_string": "def main(): pass"}]}}' \
  0

echo ""
echo "--- Code Quality Tests ---"
echo ""

test_enforcement \
  "Code with TODO (should warn/block)" \
  "pre_write_code_policy" \
  '{"mode": "standard", "edits": [{"path": "test.py", "new_string": "# TODO: fix this"}]}' \
  0

test_enforcement \
  "Complete code (should ALLOW)" \
  "pre_write_code_policy" \
  '{"mode": "standard", "edits": [{"path": "test.py", "new_string": "def hello(): return \"world\""}]}' \
  0

echo ""
echo "--- Command Execution Tests ---"
echo ""

test_enforcement \
  "Direct bash command (execution_only mode, should BLOCK)" \
  "pre_run_command_kill_switch" \
  '{"command": "ls -la"}' \
  2

test_enforcement \
  "Python execution (execution_only mode, should BLOCK)" \
  "pre_run_command_kill_switch" \
  '{"command": "python3 script.py"}' \
  2

echo ""
echo "==============================================="
echo "RESULTS: $PASS passed, $FAIL failed"
echo "==============================================="
echo ""

if [ $FAIL -eq 0 ]; then
  echo "✅ All enforcement tests PASSED"
  echo ""
  echo "ATLAS-GATE-MCP enforcement is fully functional."
  echo "System will block:"
  echo "  • Non-canonical tools"
  echo "  • Protected file writes"
  echo "  • Binary file creation"
  echo "  • Direct command execution"
  exit 0
else
  echo "❌ Some enforcement tests FAILED"
  echo "Review failures above and correct hook implementations"
  exit 1
fi
