#!/usr/bin/env python3
"""post_write_verify: post-write structural and quality verification.

Performs lightweight but strict verification after writes, without depending on
external project scripts. It focuses on syntax sanity, obvious incomplete-code
markers, unsafe testing patterns, and common language-specific failure modes.
"""

import json
import sys
import re
from pathlib import Path
from typing import Dict, List, Tuple

LANGUAGE_EXTENSIONS = {
    "python": [".py"],
    "javascript": [".js", ".jsx"],
    "typescript": [".ts", ".tsx"],
    "java": [".java"],
    "c": [".c"],
    "cpp": [".cpp", ".cc", ".cxx"],
    "csharp": [".cs"],
    "go": [".go"],
    "rust": [".rs"],
    "php": [".php"],
    "ruby": [".rb"],
    "swift": [".swift"],
    "kotlin": [".kt"],
    "r": [".r"],
    "matlab": [".m"],
}

LINT_TOOLS = {
    "python": ["flake8", "mypy", "ruff"],
    "javascript": ["eslint"],
    "typescript": ["eslint", "tsc"],
    "java": ["checkstyle"],
    "go": ["go", "golangci-lint"],
    "rust": ["cargo", "clippy"],
}

def detect_language(path: str) -> str:
    """Detect language from file extension."""
    ext = Path(path).suffix.lower()
    for lang, exts in LANGUAGE_EXTENSIONS.items():
        if ext in exts:
            return lang
    return "unknown"


def extract_edits(payload: Dict) -> List[Dict[str, str]]:
    tool_info = payload.get("tool_info", {}) or {}
    edits = tool_info.get("edits", [])
    if isinstance(edits, list) and edits:
        return edits

    maybe_path = tool_info.get("path") or payload.get("path")
    maybe_new = tool_info.get("new_string") or tool_info.get("content") or payload.get("content")
    if maybe_path and isinstance(maybe_new, str):
        return [{"path": maybe_path, "new_string": maybe_new}]

    return []

def validate_syntax(path: str, lang: str) -> List[str]:
    """Validate syntax without executing."""
    errors = []
    
    try:
        content = Path(path).read_text()
    except Exception as e:
        return [f"Cannot read {path}: {e}"]
    
    # Python: compile check
    if lang == "python":
        try:
            compile(content, path, "exec")
        except SyntaxError as e:
            errors.append(f"Python syntax error in {path}: {e.msg}")

    if lang == "rust":
        if content.count("{") != content.count("}"):
            errors.append(f"Rust brace mismatch in {path}")
        if re.search(r"(?:todo|unimplemented)!\s*\(", content):
            errors.append(f"Rust incomplete macro left in {path}")

    if lang == "go":
        if re.search(r"if\s+err\s*!=\s*nil\s*\{\s*\}", content):
            errors.append(f"Empty Go error block in {path}")
    
    # All languages: check for unmatched braces
    brace_count = content.count("{") - content.count("}")
    if brace_count != 0 and lang in ("java", "cpp", "csharp", "go", "rust"):
        errors.append(f"Unmatched braces in {path} (diff: {brace_count})")
    
    bracket_count = content.count("[") - content.count("]")
    if bracket_count != 0:
        errors.append(f"Unmatched brackets in {path}")
    
    paren_count = content.count("(") - content.count(")")
    if paren_count != 0:
        errors.append(f"Unmatched parentheses in {path}")
    
    return errors

def check_mock_patterns(path: str) -> List[str]:
    """Check for mock/stub/fake patterns in test files."""
    if "test" not in path.lower() and "spec" not in path.lower():
        return []
    
    errors = []
    
    try:
        content = Path(path).read_text()
    except Exception:
        return []
    
    mock_patterns = [
        (r"\bMock\(", "Mock pattern"),
        (r"\bStub\(", "Stub pattern"),
        (r"\bFake\(", "Fake pattern"),
        (r"jest\.mock\(", "Jest mock"),
        (r"vitest\.mock\(", "Vitest mock"),
        (r"mockito\.", "Mockito"),
        (r"@Mock\b", "Mock annotation"),
        (r"sinon\.", "Sinon spy/stub"),
        (r"testDouble\.", "TestDouble"),
    ]
    
    for pattern, name in mock_patterns:
        if re.search(pattern, content):
            errors.append(f"HARD FAIL: {name} in test file {path} (real tests only)")
    
    return errors


def post_write_quality_checks(path: str, lang: str, content: str) -> List[str]:
    errors: List[str] = []

    if re.search(r"\b(TODO|FIXME|XXX|HACK|TBD)\b", content, re.IGNORECASE):
        errors.append(f"HARD FAIL: Incomplete marker remains in {path}")

    if lang in ("javascript", "typescript"):
        if re.search(r"console\.(log|debug)\s*\(", content):
            errors.append(f"Console debug artifact in {path}")
        if re.search(r"\.catch\s*\(\s*\(?\s*\w*\s*\)?\s*=>\s*\{\s*\}\s*\)", content):
            errors.append(f"Empty promise catch handler in {path}")

    if lang in ("java", "kotlin", "csharp"):
        if re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", content):
            errors.append(f"Empty exception handler in {path}")

    if lang == "python":
        if re.search(r"except\s*:\s*(?:pass|\.\.\.)", content):
            errors.append(f"Silent bare except in {path}")

    if lang == "rust":
        if re.search(r"\.unwrap\s*\(\s*\)|\.expect\s*\(", content):
            errors.append(f"Unchecked Rust unwrap/expect in {path}")

    if lang == "go":
        if re.search(r"_\s*=\s*err\b", content):
            errors.append(f"Suppressed Go error in {path}")

    return errors

def main():
    payload = json.load(sys.stdin)
    edits = extract_edits(payload)
    
    violations = []
    files_checked = set()
    
    for e in edits:
        path = e.get("path", "unknown")
        new = e.get("new_string", "") or ""
        
        if not new or path in files_checked:
            continue
        
        # Skip certain file types
        if path.endswith((".json", ".md", ".yaml", ".yml", ".toml", ".config")):
            continue
        
        lang = detect_language(path)
        if lang == "unknown":
            continue
        
        files_checked.add(path)
        
        # ============================================================
        # Syntax validation
        # ============================================================
        syntax_errors = validate_syntax(path, lang)
        violations.extend(syntax_errors)
        
        # ============================================================
        # Mock detection in tests
        # ============================================================
        mock_errors = check_mock_patterns(path)
        violations.extend(mock_errors)

        # ============================================================
        # Post-write quality checks on resulting file contents
        # ============================================================
        try:
            content = Path(path).read_text()
        except Exception as exc:
            violations.append(f"Cannot verify written file {path}: {exc}")
            continue
        violations.extend(post_write_quality_checks(path, lang, content))
        
        # ============================================================
        # Check for incomplete/placeholder code
        # ============================================================
        if re.search(
            r"(TODO|FIXME|XXX|HACK|pass\s*$|NotImplementedError|unimplemented|todo!)|\bTEMP\b",
            new,
            re.MULTILINE | re.IGNORECASE
        ):
            violations.append(f"HARD FAIL: Incomplete code marker in {path}")
    
    if violations:
        print("BLOCKED: post_write_verify validation failed", file=sys.stderr)
        for v in violations:
            print(f"  • {v}", file=sys.stderr)
        sys.exit(2)
    
    sys.exit(0)


if __name__ == "__main__":
    main()
