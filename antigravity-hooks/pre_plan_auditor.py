#!/usr/bin/env python3
"""
The Auditor: V4 Antigravity Debt Detection.
Scans the repo for C1-C8 violations (mirroring ATLAS-GATE stub-detector.js)
before a plan is drafted via save_plan or lint_plan.
If debt exists, forces next plan to include remediation.
Only activates when planning tools are called.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

# Mirror ATLAS-GATE HARD_BLOCK_PATTERNS and TEXT_PATTERNS exactly
HARD_BLOCK_PATTERNS = [
    "always allow", "bypass", "BYPASS",
    "SIMULATE", "DRY_RUN", "dryrun", "dry-run", "dry_run",
    "TODO", "FIXME", "XXX",
    "mock", "Mock", "Fake", "fake",
    "testData", "test_data", "fakeData", "fake_data",
    "dummyData", "dummy_data", "dummy",
]

CRITICAL_PATTERNS = [
    "stub", "STUB", "DEMO", "placeholder", "temporary",
    "return false", "return 0", "=> false",
    "@ts-ignore", "@ts-nocheck",
    "jest.mock", "sinon.stub", "vi.mock",
    "sample", "test_only", "testonly",
    "noop", "no-op", "hack", "HACK",
]

PLAN_TOOL_NAMES = ["save_plan", "lint_plan", "save-plan", "lint-plan"]
PLAN_FILE_EXTENSIONS = [".py", ".js", ".ts", ".go", ".rs", ".c", ".cpp", ".rb"]

DEBT_FILE = Path("/tmp/antigravity_debt.json")


def scan_file_for_debt(file_path: Path, all_patterns: list) -> list:
    """Check a single file for stub/mock violations."""
    violations = []
    try:
        content = file_path.read_text(errors="replace")
        for pat in all_patterns:
            escaped = re.escape(pat)
            if re.search(r"\b" + escaped + r"\b", content, re.IGNORECASE):
                violations.append(f"  [{pat}] in {file_path}")
    except Exception:
        pass
    return violations


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception as e:
        print(f"WARN: Failed to parse input JSON in pre_plan_auditor.py: {e}", file=sys.stderr)
        sys.exit(0)

    # Only activate for plan-writing tools
    tool = payload.get("tool_name", "") or payload.get("name", "") or ""
    if not any(t in tool for t in PLAN_TOOL_NAMES):
        sys.exit(0)

    # Load policy for audit scope
    policy_path = Path("/etc/antigravity/policy/policy.json")
    policy = {}
    if policy_path.exists():
        try:
            policy = json.loads(policy_path.read_text())
        except Exception as e:
            print(f"WARN: Failed to parse policy JSON in pre_plan_auditor.py: {e}", file=sys.stderr)

    scope_dirs = policy.get("audit_scope", ["src"])
    
    # Bug 2: Provide fallback patterns if policy lacks them
    all_patterns = []
    if "plan_requirements" in policy:
        all_patterns = (
            policy.get("plan_requirements", {}).get("hard_block_patterns", []) +
            policy.get("plan_requirements", {}).get("critical_block_patterns", [])
        )
    
    if not all_patterns:
        all_patterns = HARD_BLOCK_PATTERNS + CRITICAL_PATTERNS

    # Scan scoped directories
    violations = []
    
    # Bug 3: Use specific fallback for ATLAS-GATE-MCP
    default_workspace = "/home/lin/Documents/ATLAS-GATE-MCP"
    workspace = Path(payload.get("workspace_root", default_workspace))
    if not workspace.exists() or str(workspace) == ".":
        workspace = Path(default_workspace)

    for s in scope_dirs:
        target = workspace / s
        if not target.exists():
            continue
        for ext in PLAN_FILE_EXTENSIONS:
            for f in target.rglob(f"*{ext}"):
                violations.extend(scan_file_for_debt(f, all_patterns))

    if violations:
        details = {
            "debt_found": True,
            "count": len(violations),
            "files": violations[:20]  # Cap at 20 for readability
        }
        DEBT_FILE.write_text(json.dumps(details, indent=2))
        print(f"AUDITOR_DEBT_DETECTED: {len(violations)} violation(s) found in workspace. "
              f"Next plan MUST be a Remediation Plan targeting these files before new features can be added.")
        # NOT failing with sys.exit(1) — we redirect, not block
    else:
        if DEBT_FILE.exists():
            DEBT_FILE.unlink()

    sys.exit(0)


if __name__ == "__main__":
    main()
