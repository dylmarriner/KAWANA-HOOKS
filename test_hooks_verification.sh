#!/bin/bash

echo "=== WINDSURF HOOKS VERIFICATION ==="
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

PASS_COUNT=0
FAIL_COUNT=0

test_hook() {
  local hook_name=$1
  local hook_path="windsurf-hooks/$hook_name.py"
  local input=$2
  local expect_exit=$3
  
  if [ ! -f "$hook_path" ]; then
    echo -e "${RED}✗${NC} $hook_name - FILE NOT FOUND"
    ((FAIL_COUNT++))
    return
  fi
  
  # Run hook
  echo "$input" | python3 "$hook_path" > /tmp/hook_out.txt 2>&1
  local exit_code=$?
  
  if [ $exit_code -eq $expect_exit ]; then
    echo -e "${GREEN}✓${NC} $hook_name - Exit code $exit_code (expected)"
    ((PASS_COUNT++))
  else
    echo -e "${RED}✗${NC} $hook_name - Exit code $exit_code (expected $expect_exit)"
    echo "  Output: $(head -1 /tmp/hook_out.txt)"
    ((FAIL_COUNT++))
  fi
}

# Test ATLAS-GATE Primary Gate (should allow canonical tools)
echo "--- ATLAS-GATE Primary Gate ---"
test_hook "pre_mcp_tool_use_atlas_gate" \
  '{"tool_info": {"tool_name": "read_file", "arguments": {"path": "README.md"}}}' \
  0

# Test escape detection (should block subprocess)
echo "--- Escape Detection ---"
test_hook "pre_write_code_escape_detection" \
  '{"edits": [{"path": "test.py", "new_string": "import subprocess"}]}' \
  2

# Test kill switch (should allow in standard mode)
echo "--- Command Kill Switch ---"
test_hook "pre_run_command_kill_switch" \
  '{"command": "echo test"}' \
  0

# Test plan resolution (should handle empty gracefully)
echo "--- Plan Resolution ---"
test_hook "pre_plan_resolution" \
  '{"context": {}}' \
  0

# Test intent classification
echo "--- Intent Classification ---"
test_hook "pre_intent_classification" \
  '{"prompt": "write a function to read files"}' \
  0

# Test policy enforcement
echo "--- Code Policy ---"
test_hook "pre_write_code_policy" \
  '{"mode": "standard", "edits": []}' \
  0

# Test observability check
echo "--- Observability ---"
test_hook "post_write_observability" \
  '{"edits": [{"path": "test.py", "new_string": "print(123)"}]}' \
  0

# Test filesystem enforcement
echo "--- Filesystem Enforcement ---"
test_hook "pre_filesystem_write_atlas_enforcement" \
  '{"edits": [{"path": "test.py", "new_string": "data"}]}' \
  0

echo ""
echo "=== SUMMARY ==="
echo -e "${GREEN}Passed: $PASS_COUNT${NC}"
echo -e "${RED}Failed: $FAIL_COUNT${NC}"

if [ $FAIL_COUNT -eq 0 ]; then
  echo -e "\n${GREEN}All hooks functioning correctly!${NC}"
  exit 0
else
  echo -e "\n${RED}Some hooks failed verification${NC}"
  exit 1
fi
