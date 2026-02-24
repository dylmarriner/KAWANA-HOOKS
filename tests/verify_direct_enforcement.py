#!/usr/bin/env python3
"""
Verification script for Direct Enforced Mode.
Tests that hooks still block invalid code even when direct writes are enabled.
"""
import json
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
POLICY_PATH = BASE_DIR / "windsurf" / "policy" / "policy.json"
# We use pre_write_code_policy.py for verification because it is regex-based 
# and more reliable in environments where tree-sitter languages might be missing.
ENFORCER_HOOK = BASE_DIR / "windsurf-hooks" / "pre_write_code_policy.py"

def run_hook(payload):
    result = subprocess.run(
        [sys.executable, str(ENFORCER_HOOK)],
        input=json.dumps(payload).encode(),
        capture_output=True
    )
    return result

def test_invalid_code():
    print("Testing invalid code (TODO)...")
    payload = {
        "tool_info": {
            "edits": [
                {
                    "path": "src/module/logic.py",
                    "new_string": "def critical_feature():\n    # TODO: implement\n    pass\n",
                    "old_string": ""
                }
            ]
        }
    }
    result = run_hook(payload)
    if result.returncode != 0:
        print("✅ Correctly BLOCKED invalid code.")
        print(f"Error output: {result.stderr.decode().strip()}")
        return True
    else:
        print("❌ FAILED to block invalid code.")
        return False

def test_valid_code():
    print("\nTesting valid code...")
    payload = {
        "tool_info": {
            "edits": [
                {
                    "path": "test_file.py",
                    "new_string": "def main():\n    print('Hello World')\n",
                    "old_string": ""
                }
            ]
        }
    }
    result = run_hook(payload)
    if result.returncode == 0:
        print("✅ Correctly ALLOWED valid code.")
        return True
    else:
        print("❌ FAILED to allow valid code.")
        print(f"Error output: {result.stderr.decode().strip()}")
        return False

if __name__ == "__main__":
    success = True
    if not test_invalid_code():
        success = False
    if not test_valid_code():
        success = False
    
    if success:
        print("\n✨ All tests passed!")
        sys.exit(0)
    else:
        print("\n💥 Some tests failed.")
        sys.exit(1)
