#!/usr/bin/env python3
"""pre_write_code_policy: strict multi-language write-quality enforcement.

This hook blocks writes that degrade implementation quality by enforcing:
- prohibited placeholders / mock artifacts / deferred-work markers
- language-specific stub and empty-body detection
- logic preservation (no silent executable-code removal)
- risky execution/bypass patterns from policy

It is intentionally fail-closed and returns non-zero on any violation.
"""

import re
import json
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

def resolve_policy_path() -> Path:
    """Resolve policy path (deployed path first, repo-local fallback for testing)."""
    system_path = Path("/etc/windsurf/policy/policy.json")
    local_path = Path(__file__).resolve().parents[1] / "windsurf" / "policy" / "policy.json"
    return system_path if system_path.exists() else local_path


POLICY_PATH = resolve_policy_path()

COMMENT_PREFIXES = ("#", "//", "/*", "*", "--", "<!--", "%")

def is_comment(line: str) -> bool:
    s = line.strip()
    return not s or s.startswith(COMMENT_PREFIXES)

def is_executable(line: str) -> bool:
    s = line.strip()
    if not s or is_comment(s):
        return False
    if re.fullmatch(r"[{}();,\[\]]+", s):
        return False
    return True

def count_exec(code: str) -> int:
    return sum(1 for l in code.splitlines() if is_executable(l))


def compile_patterns(values: Iterable[str], *, word_boundary: bool = False) -> List[Tuple[str, re.Pattern]]:
    """Compile policy patterns with safe fallback.

    Some policy entries are plain words while others are regexes. This helper
    attempts regex compilation first and safely falls back to escaped literals.
    """
    compiled: List[Tuple[str, re.Pattern]] = []
    for value in values:
        if not isinstance(value, str) or not value.strip():
            continue
        raw = value.strip()
        try:
            expr = raw
            if word_boundary and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_\-]*", raw):
                expr = rf"\b{re.escape(raw)}\b"
            compiled.append((raw, re.compile(expr, re.IGNORECASE)))
        except re.error:
            escaped = re.escape(raw)
            if word_boundary:
                escaped = rf"\b{escaped}\b"
            compiled.append((raw, re.compile(escaped, re.IGNORECASE)))
    return compiled

def fail(msg, details=None):
    print("BLOCKED: pre_write_code policy violation", file=sys.stderr)
    print(msg, file=sys.stderr)
    if details:
        for d in details:
            print(f"  • {d}", file=sys.stderr)
    sys.exit(2)


def extract_edits(payload: Dict) -> List[Dict[str, str]]:
    """Normalize edit payloads from tool invocations.

    Supports canonical `tool_info.edits` as well as direct single-write shapes.
    """
    tool_info = payload.get("tool_info", {}) or {}
    edits = tool_info.get("edits", [])
    if isinstance(edits, list) and edits:
        return edits

    # Fallback for single-write shapes.
    maybe_path = tool_info.get("path") or payload.get("path")
    maybe_new = tool_info.get("new_string") or tool_info.get("content") or payload.get("content")
    maybe_old = tool_info.get("old_string") or ""
    if maybe_path and isinstance(maybe_new, str):
        return [{"path": maybe_path, "old_string": maybe_old, "new_string": maybe_new}]

    return []


def line_of_offset(text: str, offset: int) -> int:
    return text[:offset].count("\n") + 1


def first_match(compiled_patterns: List[Tuple[str, re.Pattern]], text: str) -> Tuple[str, int]:
    for raw, pat in compiled_patterns:
        m = pat.search(text)
        if m:
            return raw, line_of_offset(text, m.start())
    return "", 0

def detect_language(path: str) -> str:
    """Detect language from file extension."""
    ext = Path(path).suffix.lower()
    ext_map = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".jsx": "javascript",
        ".tsx": "typescript",
        ".java": "java",
        ".c": "c",
        ".cpp": "cpp",
        ".cc": "cpp",
        ".cxx": "cpp",
        ".h": "c",
        ".hpp": "cpp",
        ".cs": "csharp",
        ".go": "go",
        ".rs": "rust",
        ".php": "php",
        ".rb": "ruby",
        ".swift": "swift",
        ".kt": "kotlin",
        ".r": "r",
        ".m": "matlab",
    }
    return ext_map.get(ext, "unknown")


def check_language_specific_stubs(lang: str, path: str, new: str) -> List[str]:
    violations: List[str] = []

    # Python
    if lang == "python":
        if re.search(r"def\s+\w+\s*\([^)]*\)\s*:\s*(?:pass|\.\.\.|return\s+None|raise\s+NotImplementedError)", new, re.MULTILINE):
            violations.append(f"Stub/skeleton Python function in {path}")
        if re.search(r"except\s*:\s*(?:pass|\.\.\.)", new):
            violations.append(f"Silent exception swallow in {path}")

    # JavaScript / TypeScript
    if lang in ("javascript", "typescript"):
        if re.search(r"(?:function\s+\w+\s*\([^)]*\)|\([^)]*\)\s*=>)\s*\{\s*\}", new):
            violations.append(f"Empty function body in {path}")
        if re.search(r"throw\s+new\s+Error\s*\(\s*['\"](?:todo|not implemented|stub)['\"]\s*\)", new, re.IGNORECASE):
            violations.append(f"Intentional unimplemented JS/TS branch in {path}")

    # JVM / C#
    if lang in ("java", "kotlin", "csharp"):
        if re.search(r"(?:public|private|protected|internal)\s+[\w<>,\[\]\s]+\s+\w+\s*\([^)]*\)\s*\{\s*\}", new):
            violations.append(f"Empty method body in {path}")

    # Go
    if lang == "go":
        if re.search(r"func\s+\w+\s*\([^)]*\)\s*(?:\([^)]*\)\s*)?\{\s*(?:return\s*$|panic\(|TODO|FIXME)", new, re.MULTILINE):
            violations.append(f"Stub-like Go function in {path}")
        if re.search(r"if\s+err\s*!=\s*nil\s*\{\s*\}", new):
            violations.append(f"Empty Go error-handling block in {path}")
        if re.search(r"_\s*=\s*err\b", new):
            violations.append(f"Suppressed Go error in {path}")

    # Rust
    if lang == "rust":
        if re.search(r"(?:unimplemented|todo)!\s*\(", new):
            violations.append(f"Rust todo!/unimplemented! macro in {path}")
        if re.search(r"\.unwrap\s*\(\s*\)|\.expect\s*\(", new):
            violations.append(f"Unchecked Rust unwrap/expect in {path}")
        if re.search(r"match\s+\w+\s*\{\s*_\s*=>\s*\{?\s*\}?\s*\}", new):
            violations.append(f"Over-broad Rust wildcard match arm in {path}")

    # C / C++
    if lang in ("c", "cpp"):
        if re.search(r"(?:TODO|FIXME|assert\s*\(\s*0\s*\)|abort\s*\(\s*\)\s*;?)", new, re.IGNORECASE):
            violations.append(f"Incomplete or emergency-stop C/C++ implementation in {path}")
        if re.search(r"\bmalloc\s*\([^;]+;", new) and "free(" not in new:
            violations.append(f"Potential unmanaged allocation without free() in {path}")

    # PHP / Ruby / Swift
    if lang == "php":
        if re.search(r"throw\s+new\s+\\?(?:Exception|RuntimeException)\s*\(\s*['\"](?:todo|not implemented|stub)['\"]", new, re.IGNORECASE):
            violations.append(f"Unimplemented PHP branch in {path}")
    if lang == "ruby":
        if re.search(r"raise\s+(?:NotImplementedError|['\"](?:todo|not implemented|stub)['\"])", new, re.IGNORECASE):
            violations.append(f"Unimplemented Ruby branch in {path}")
    if lang == "swift":
        if re.search(r"fatalError\s*\(\s*['\"](?:todo|not implemented|stub)['\"]\s*\)", new, re.IGNORECASE):
            violations.append(f"Unimplemented Swift branch in {path}")

    return violations

def main():
    text = POLICY_PATH.read_text().strip() if POLICY_PATH.exists() else ""
    policy = json.loads(text) if text else {}

    # Flatten all prohibited patterns (placeholder + incomplete + mock + deferred)
    prohibited_dict = policy.get("prohibited_patterns", {})
    all_prohibited: List[str] = []
    if isinstance(prohibited_dict, dict):
        all_prohibited = sum(prohibited_dict.values(), [])

    # Include explicit escape/bypass signals from atlas section.
    atlas_patterns = (policy.get("atlas_gate", {}) or {}).get("escape_patterns", [])
    if isinstance(atlas_patterns, list):
        all_prohibited.extend(atlas_patterns)

    prohibited_compiled = compile_patterns(all_prohibited, word_boundary=True)

    payload = json.load(sys.stdin)
    edits = extract_edits(payload)

    violations: List[str] = []

    if not edits:
        fail("No write edits found in payload", ["Hook expects tool_info.edits or equivalent single-write payload"])

    for e in edits:
        old = e.get("old_string", "") or ""
        new = e.get("new_string", "") or ""
        path = e.get("path", "unknown")
        lang = detect_language(path)

        # Skip test/spec and documentation/config files.
        low_path = path.lower()
        if (
            "test" in low_path
            or "spec" in low_path
            or low_path.endswith((".json", ".md", ".yaml", ".yml", ".txt", ".toml", ".ini", ".cfg"))
        ):
            continue

        if not new.strip():
            violations.append(f"HARD FAIL: Code completely removed in {path}")
            continue

        old_exec = count_exec(old)
        new_exec = count_exec(new)

        # Absolute prohibition checks.
        pat, line_num = first_match(prohibited_compiled, new)
        if pat:
            violations.append(f"HARD FAIL: Prohibited pattern '{pat}' in {path}:{line_num}")

        # Language-specific completeness checks.
        violations.extend(check_language_specific_stubs(lang, path, new))

        # No logic removal
        if old_exec > 0 and new_exec < old_exec and new.strip():
            violations.append(
                f"HARD FAIL: Logic removal in {path} ({old_exec} → {new_exec} lines)"
            )

        # Check for missing defensive handling around IO/network in Python.
        if lang == "python":
            funcs = re.finditer(r"def\s+(\w+)\s*\([^)]*\)\s*:", new)
            for func in funcs:
                func_start = func.end()
                next_func = re.search(r"\ndef\s+\w+", new[func_start:])
                func_body_end = func_start + next_func.start() if next_func else len(new)
                func_body = new[func_start:func_body_end]
                if not func_body.strip():
                    continue

                if re.search(r"(?:open|requests\.|urllib\.|json\.load|os\.)", func_body) and \
                   not re.search(r"try:|except", func_body):
                    violations.append(
                        f"Missing error handling in {path} function {func.group(1)}"
                    )

        # Dead/disabled blocks and explicit debug gates in production code.
        if re.search(r"if\s+(?:False|0|None|\"\")\s*:", new):
            violations.append(f"Conditionally disabled code block in {path}")

        if re.search(r"\b(?:DEBUG|TEST|TEMPORARY_BYPASS)\b", new):
            violations.append(f"Debug/test bypass marker leaked into implementation in {path}")

        # Common-language production safety checks.
        if lang in ("javascript", "typescript"):
            if re.search(r"\.catch\s*\(\s*\(?\s*\w*\s*\)?\s*=>\s*\{\s*\}\s*\)", new):
                violations.append(f"Empty promise catch handler in {path}")
            if re.search(r"console\.(log|debug)\s*\(", new):
                violations.append(f"Console debug artifact in {path}")

        if lang in ("java", "kotlin", "csharp"):
            if re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", new):
                violations.append(f"Empty exception handler in {path}")

        if lang in ("c", "cpp", "go", "rust", "java", "kotlin", "csharp"):
            if re.search(r"\b(?:panic|fatal|abort)\b", new, re.IGNORECASE):
                violations.append(f"Hard crash primitive present in {path}")

    # Deduplicate while preserving order for readable output.
    if violations:
        deduped = list(dict.fromkeys(violations))
        fail(
            "HARD FAIL: Code does not meet write policy (must be production-grade and fully implemented)",
            deduped
        )

    sys.exit(0)


if __name__ == "__main__":
    main()
