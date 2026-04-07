#!/usr/bin/env python3
import sys
import json
import re
import ast
from pathlib import Path

def fail(msg, details=None):
    print("BLOCKED: Antigravity Code Policy Violation", file=sys.stderr)
    print(msg, file=sys.stderr)
    if details:
        for d in details:
            print(f"  • {d}", file=sys.stderr)
    sys.exit(2)

def check_python_ast(code, path):
    violations = []
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            # Empty functions
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if len(node.body) == 1 and isinstance(node.body[0], (ast.Pass, ast.Expr)) and \
                   (isinstance(node.body[0], ast.Pass) or (isinstance(node.body[0].value, ast.Constant) and node.body[0].value.value == ...)):
                    violations.append(f"Empty function '{node.name}' at line {node.lineno}")
            
            # Swallowed exceptions
            if isinstance(node, ast.Try):
                for handler in node.handlers:
                    if len(handler.body) == 0 or (len(handler.body) == 1 and isinstance(handler.body[0], ast.Pass)):
                        violations.append(f"Empty catch/except block at line {handler.lineno}")
            
            # Bullshit returns (only None counts as stub, False/0 are valid)
            if isinstance(node, ast.Return):
                if isinstance(node.value, ast.Constant):
                    if node.value.value is None:
                        violations.append(f"Literal return ({node.value.value}) at line {node.lineno} (stub indicator)")
                elif isinstance(node.value, ast.Name) and node.value.id == "undefined":
                    violations.append(f"Return undefined at line {node.lineno}")

    except SyntaxError:
        pass # Let the compiler catch syntax errors
    return violations

def main():
    try:
        payload = json.load(sys.stdin)
    except Exception as e:
        print(f"WARN: Failed to parse input JSON in pre_write_code_policy.py: {e}", file=sys.stderr)
        sys.exit(1)

    edits = payload.get("tool_info", {}).get("edits", [])
    policy = {}
    policy_path = Path("/etc/antigravity/policy.json")
    if not policy_path.exists():
        policy_path = Path("/tmp/antigravity-staging/policy/policy.json")

    if policy_path.exists():
        try:
            policy = json.loads(policy_path.read_text())
        except Exception as e:
            print(f"WARN: Failed to parse policy JSON in pre_write_code_policy.py: {e}", file=sys.stderr)

    prohibited = policy.get("prohibited_patterns", {})

    for e in edits:
        path = e.get("path", "")
        content = e.get("new_string", "")
        
        # Regex checks (C1-C8)
        violations = []
        for cat, patterns in prohibited.items():
            for pat in patterns:
                if re.search(f"\\b{re.escape(pat)}\\b", content, re.IGNORECASE):
                    violations.append(f"Pattern '{pat}' ({cat})")

        # Python AST checks
        if path.endswith(".py"):
            ast_violations = check_python_ast(content, path)
            violations.extend(ast_violations)

        if violations:
            fail(f"Code at {path} violates Antigravity Governance:", violations)

    sys.exit(0)

if __name__ == "__main__":
    main()
