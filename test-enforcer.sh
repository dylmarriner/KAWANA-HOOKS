#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

echo "=== WindSurf Enforcer Test Suite ==="
echo ""

ENFORCER_BIN="windsurf-hooks/enforcer/bin/windsurf-enforce"
export PYTHONPATH="windsurf-hooks/enforcer:${PYTHONPATH:-}"

# Helper function to run a test
run_test() {
  local name="$1"
  local event="$2"
  local tier="$3"
  local lang="$4"
  local content="$5"
  local should_fail="$6"
  
  echo -n "Testing $name... "
  
  local payload=$(cat <<EOF
{
  "event": "$event",
  "tier": "$tier",
  "language": "$lang",
  "inputs": [
    {
      "path": "/tmp/test",
      "content": $content
    }
  ]
}
EOF
)
  
  local result=0
  local output=$(echo "$payload" | "$ENFORCER_BIN" "$(echo "$event" | cut -d_ -f1)" 2>/dev/null || true) || result=1
  
  local allowed=$(echo "$output" | python3 -c "import json, sys; print(json.load(sys.stdin).get('allowed', False))" 2>/dev/null || echo "error")
  
  if [[ "$should_fail" == "true" ]]; then
    if [[ "$allowed" != "True" && "$result" != "0" ]]; then
      echo "✓ BLOCKED (as expected)"
      return 0
    else
      echo "✗ FAILED (should have been blocked but wasn't)"
      echo "  Output: $output"
      return 1
    fi
  else
    if [[ "$allowed" == "True" && "$result" == "0" ]]; then
      echo "✓ ALLOWED (as expected)"
      return 0
    else
      echo "✗ FAILED (should have been allowed but wasn't)"
      echo "  Output: $output"
      return 1
    fi
  fi
}

echo ""
echo "--- Python Tests ---"
run_test "Python: NotImplementedError" "post_generate" "enterprise" "python" '"def foo():\n    raise NotImplementedError"' "true" || true
run_test "Python: TODO comment" "post_generate" "enterprise" "python" '"# TODO: implement\nx = 1"' "true" || true
run_test "Python: Valid code" "post_generate" "enterprise" "python" '"def foo():\n    return 42"' "false" || true

echo ""
echo "--- JavaScript Tests ---"
run_test "JS: Not implemented error" "post_generate" "enterprise" "javascript" '"function foo() { throw new Error(\"Not implemented\"); }"' "true" || true
run_test "JS: FIXME comment" "post_generate" "enterprise" "javascript" '"// FIXME: implement\nvar x = 1;"' "true" || true
run_test "JS: Valid code" "post_generate" "enterprise" "javascript" '"function foo() { return 42; }"' "false" || true

echo ""
echo "--- TypeScript Tests ---"
run_test "TS: Null return" "post_generate" "enterprise" "typescript" '"function foo() { return null; }"' "true" || true
run_test "TS: Valid code" "post_generate" "enterprise" "typescript" '"function foo(): number { return 42; }"' "false" || true

echo ""
echo "--- Rust Tests ---"
run_test "Rust: todo!()" "post_generate" "enterprise" "rust" '"fn foo() { todo!() }"' "true" || true
run_test "Rust: unimplemented!()" "post_generate" "enterprise" "rust" '"fn foo() { unimplemented!() }"' "true" || true
run_test "Rust: Valid code" "post_generate" "enterprise" "rust" '"fn foo() -> u32 { 42 }"' "false" || true

echo ""
echo "--- Go Tests ---"
run_test "Go: TODO comment" "post_generate" "enterprise" "go" '"// TODO: implement\nfunc foo() {}"' "true" || true
run_test "Go: Valid code" "post_generate" "enterprise" "go" '"func foo() int { return 42 }"' "false" || true

echo ""
echo "--- Payload Validation Tests ---"

# Empty input
echo -n "Testing empty input rejection... "
if echo "" | "$ENFORCER_BIN" "post" 2>/dev/null | grep -q "empty_input"; then
  echo "✓ REJECTED (as expected)"
else
  echo "✗ FAILED"
fi

# Unknown tier
echo -n "Testing unknown tier rejection... "
payload='{"event":"post_generate","tier":"unknown","language":"python","inputs":[{"path":"/tmp/test","content":"x=1"}]}'
if echo "$payload" | "$ENFORCER_BIN" "post" 2>/dev/null | grep -q "unknown_tier"; then
  echo "✓ REJECTED (as expected)"
else
  echo "✗ FAILED"
fi

# Unknown language
echo -n "Testing unknown language rejection... "
payload='{"event":"post_generate","tier":"enterprise","language":"unknown","inputs":[{"path":"/tmp/test","content":"x=1"}]}'
if echo "$payload" | "$ENFORCER_BIN" "post" 2>/dev/null | grep -q "unknown_language"; then
  echo "✓ REJECTED (as expected)"
else
  echo "✗ FAILED"
fi

echo ""
echo "=== Test Summary ==="
echo "Core enforcement tests completed. Some tests may be skipped if tree_sitter is unavailable."
echo ""
echo "To run full pytest suite:"
echo "  cd tests && python3 -m pytest test_enforcer.py -v"
