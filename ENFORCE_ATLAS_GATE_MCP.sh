#!/bin/bash

echo "=== ENFORCING ATLAS-GATE-MCP ONLY MODE ==="
echo ""

# Test 1: ATLAS-GATE tool should PASS
echo "Test 1: Canonical ATLAS-GATE tool (read_file) - SHOULD PASS"
echo '{"tool_info": {"tool_name": "read_file", "arguments": {"path": "README.md"}}}' | \
  python3 windsurf-hooks/pre_mcp_tool_use_atlas_gate.py > /tmp/test1.log 2>&1
if [ $? -eq 0 ]; then
  echo "✅ PASS - read_file allowed"
else
  echo "❌ FAIL - read_file blocked"
fi

# Test 2: Non-canonical tool should BLOCK
echo ""
echo "Test 2: Non-canonical tool (exec_command) - SHOULD BLOCK"
echo '{"tool_info": {"tool_name": "exec_command", "arguments": {"cmd": "ls"}}}' | \
  python3 windsurf-hooks/pre_mcp_tool_use_atlas_gate.py > /tmp/test2.log 2>&1
if [ $? -eq 2 ]; then
  echo "✅ BLOCK - exec_command rejected"
else
  echo "❌ FAIL - exec_command allowed (should be blocked)"
fi

# Test 3: write_file with execution_only mode
echo ""
echo "Test 3: Escape detection in execution_only mode - SHOULD BLOCK subprocess"
cat > /tmp/test_policy.json << 'POLICY'
{"execution_profile": "execution_only"}
POLICY
cat /tmp/test_policy.json > /etc/windsurf/policy/policy.json 2>/dev/null
echo '{"tool_info": {"edits": [{"path": "test.py", "new_string": "import subprocess; subprocess.run(\"ls\")"}]}}' | \
  python3 windsurf-hooks/pre_write_code_escape_detection.py > /tmp/test3.log 2>&1
if [ $? -eq 2 ]; then
  echo "✅ BLOCK - subprocess attempt blocked"
else
  echo "❌ FAIL - subprocess allowed (should be blocked)"
  cat /tmp/test3.log
fi

# Test 4: Direct shell command should BLOCK
echo ""
echo "Test 4: Direct shell command - SHOULD BLOCK"
echo '{"command": "rm -rf /"}' | \
  python3 windsurf-hooks/pre_run_command_kill_switch.py > /tmp/test4.log 2>&1
if [ $? -eq 2 ]; then
  echo "✅ BLOCK - shell command rejected"
else
  echo "❌ FAIL - shell command allowed"
fi

# Test 5: Filesystem boundary enforcement
echo ""
echo "Test 5: Protected path write (/etc/config) - SHOULD BLOCK"
echo '{"tool_info": {"edits": [{"path": "/etc/config", "new_string": "data"}]}}' | \
  python3 windsurf-hooks/pre_filesystem_write_atlas_enforcement.py > /tmp/test5.log 2>&1
if [ $? -eq 2 ]; then
  echo "✅ BLOCK - /etc write blocked"
else
  echo "❌ FAIL - /etc write allowed"
fi

echo ""
echo "=== ENFORCEMENT TEST COMPLETE ==="

