#!/usr/bin/env python3
"""post_write_verify: post-write structural and quality verification.

Performs lightweight but strict verification after writes. Focuses on:
- Syntax sanity (Python compile check, brace/bracket matching)
- Incomplete-code markers
- Language-specific quality checks
- Mock/stub detection in test files

Performance optimisations:
- Single file read per path (content passed through all checks)
- Deduplicated checks (no double incomplete-marker scan)
- File-size guard to skip vendored/generated files
- Early exit on non-code extensions

Supported languages (15):
  python, javascript, typescript, java, kotlin, csharp,
  go, rust, c, cpp, php, ruby, swift, r, matlab
"""

import json
import sys
import re
from pathlib import Path
from typing import Dict, List, Optional

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------

MAX_FILE_BYTES = 512_000  # Skip files over 500 KB

_SKIP_EXTENSIONS = frozenset((
    ".json", ".md", ".yaml", ".yml", ".toml", ".config",
    ".txt", ".csv", ".xml", ".html", ".css", ".svg",
    ".lock", ".sum", ".gitignore",
))

_EXT_TO_LANG: Dict[str, str] = {
    ".py": "python", ".js": "javascript", ".ts": "typescript",
    ".jsx": "javascript", ".tsx": "typescript", ".java": "java",
    ".c": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
    ".h": "c", ".hpp": "cpp", ".cs": "csharp", ".go": "go",
    ".rs": "rust", ".php": "php", ".rb": "ruby", ".swift": "swift",
    ".kt": "kotlin", ".r": "r", ".m": "matlab",
}

_BRACE_LANGS = frozenset(("java", "cpp", "csharp", "go", "rust", "c", "javascript", "typescript"))

# Pre-compiled patterns
_INCOMPLETE_RE = re.compile(
    r"\b(TODO|FIXME|XXX|HACK|TBD)\b", re.IGNORECASE
)

_MOCK_PATTERNS = [
    (re.compile(r"\bMock\("), "Mock pattern"),
    (re.compile(r"\bStub\("), "Stub pattern"),
    (re.compile(r"\bFake\("), "Fake pattern"),
    (re.compile(r"jest\.mock\("), "Jest mock"),
    (re.compile(r"vitest\.mock\("), "Vitest mock"),
    (re.compile(r"mockito\."), "Mockito"),
    (re.compile(r"@Mock\b"), "Mock annotation"),
    (re.compile(r"sinon\."), "Sinon spy/stub"),
    (re.compile(r"testDouble\."), "TestDouble"),
]


def _detect_language(path: str) -> str:
    return _EXT_TO_LANG.get(Path(path).suffix.lower(), "unknown")


# --------------------------------------------------------------------------
# Edit extraction
# --------------------------------------------------------------------------

def _extract_edits(payload: Dict) -> List[Dict[str, str]]:
    tool_info = payload.get("tool_info") or {}
    edits = tool_info.get("edits", [])
    if isinstance(edits, list) and edits:
        return edits

    maybe_path = tool_info.get("path") or payload.get("path")
    maybe_new = (
        tool_info.get("new_string")
        or tool_info.get("content")
        or payload.get("content")
    )
    if maybe_path and isinstance(maybe_new, str):
        return [{"path": maybe_path, "new_string": maybe_new}]
    return []


# --------------------------------------------------------------------------
# Checks — all operate on already-loaded content strings
# --------------------------------------------------------------------------

def _validate_syntax(path: str, lang: str, content: str) -> List[str]:
    """Validate syntax without executing."""
    errors: List[str] = []

    # Python: compile check
    if lang == "python":
        try:
            compile(content, path, "exec")
        except SyntaxError as exc:
            errors.append(f"Python syntax error in {path}: {exc.msg}")

    # JavaScript / TypeScript: basic structural validation
    if lang in ("javascript", "typescript"):
        if abs(content.count("{") - content.count("}")) > 3:
            errors.append(f"Significant brace mismatch in {path}")

    # Brace-matched languages
    if lang in _BRACE_LANGS:
        diff = content.count("{") - content.count("}")
        if diff != 0:
            errors.append(f"Unmatched braces in {path} (diff: {diff})")

    # Rust-specific
    if lang == "rust":
        if re.search(r"(?:todo|unimplemented)!\s*\(", content):
            errors.append(f"Rust incomplete macro left in {path}")

    # Go-specific
    if lang == "go":
        if re.search(r"if\s+err\s*!=\s*nil\s*\{\s*\}", content):
            errors.append(f"Empty Go error block in {path}")

    return errors


def _check_mocks(path: str, content: str) -> List[str]:
    """Check for mock/stub/fake patterns in test files."""
    low = path.lower()
    if "test" not in low and "spec" not in low:
        return []

    errors: List[str] = []
    for pat, name in _MOCK_PATTERNS:
        if pat.search(content):
            errors.append(f"HARD FAIL: {name} in test file {path} (real tests only)")
    return errors


def _quality_checks(path: str, lang: str, content: str) -> List[str]:
    """Post-write quality enforcement — all 15 languages."""
    e: List[str] = []

    # ── Universal checks ────────────────────────────────────────────────
    if _INCOMPLETE_RE.search(content):
        e.append(f"HARD FAIL: Incomplete marker remains in {path}")

    # ── Python ──────────────────────────────────────────────────────────
    if lang == "python":
        if re.search(r"except\s*:\s*(?:pass|\.\.\.)", content):
            e.append(f"Silent bare except in {path}")
        if re.search(r"def\s+\w+\s*\([^)]*\)\s*:\s*(?:pass|\.\.\.|return\s+None|raise\s+NotImplementedError)", content, re.MULTILINE):
            e.append(f"Stub/skeleton function in {path}")
        if re.search(r"\bprint\s*\(", content) and "def main" not in content and "if __name__" not in content:
            e.append(f"print() debug artifact in {path}")
        if re.search(r"\b(?:breakpoint|pdb\.set_trace)\s*\(", content):
            e.append(f"Debugger artifact in {path}")
        if re.search(r"#\s*type:\s*ignore", content):
            e.append(f"type: ignore suppression in {path}")
        if re.search(r"#\s*noqa", content):
            e.append(f"noqa lint suppression in {path}")
        if re.search(r"\bsys\.exit\s*\(", content):
            e.append(f"Hard sys.exit() in {path}")
        if re.search(r"\beval\s*\(", content):
            e.append(f"eval() code execution in {path}")
        if re.search(r"\bexec\s*\(", content):
            e.append(f"exec() code execution in {path}")
        if re.search(r"\bpickle\.loads?\s*\(", content):
            e.append(f"Unsafe pickle deserialization in {path}")
        if re.search(r"\b(?:os\.system|subprocess\.call)\s*\(", content):
            e.append(f"Shell execution in {path}")
        if re.search(r"shell\s*=\s*True", content):
            e.append(f"subprocess shell=True in {path}")

    # ── JavaScript / TypeScript ─────────────────────────────────────────
    if lang in ("javascript", "typescript"):
        if re.search(r"console\.(log|debug|warn|info)\s*\(", content):
            e.append(f"Console debug artifact in {path}")
        if re.search(r"\.catch\s*\(\s*\(?\s*\w*\s*\)?\s*=>\s*\{\s*\}\s*\)", content):
            e.append(f"Empty promise catch handler in {path}")
        if re.search(r"throw\s+new\s+Error\s*\(\s*['\"](?:todo|not implemented|stub)['\"]\s*\)", content, re.IGNORECASE):
            e.append(f"Unimplemented JS/TS branch in {path}")
        if re.search(r"\bdebugger\b", content):
            e.append(f"Debugger statement in {path}")
        if re.search(r"\balert\s*\(", content):
            e.append(f"alert() artifact in {path}")
        if re.search(r"\beval\s*\(", content):
            e.append(f"eval() code execution in {path}")
        if re.search(r"//\s*@ts-ignore", content):
            e.append(f"@ts-ignore suppression in {path}")
        if re.search(r"//\s*@ts-nocheck", content):
            e.append(f"@ts-nocheck suppression in {path}")
        if re.search(r"//\s*eslint-disable", content):
            e.append(f"eslint-disable suppression in {path}")
        if re.search(r"\bprocess\.exit\s*\(", content):
            e.append(f"Hard process.exit() in {path}")
        if re.search(r"\bdocument\.write\s*\(", content):
            e.append(f"document.write() in {path}")
        if re.search(r"\.innerHTML\s*=", content):
            e.append(f"innerHTML assignment (XSS risk) in {path}")
        if lang == "typescript" and re.search(r":\s*any\b", content):
            e.append(f"TypeScript 'any' type in {path}")
        if re.search(r"\bvar\s+", content):
            e.append(f"var instead of let/const in {path}")
        if re.search(r"(?:function\s+\w+\s*\([^)]*\)|\([^)]*\)\s*=>)\s*\{\s*\}", content):
            e.append(f"Empty function body in {path}")

    # ── Java ────────────────────────────────────────────────────────────
    if lang == "java":
        if re.search(r"(?:public|private|protected)\s+[\w<>,\[\]\s]+\s+\w+\s*\([^)]*\)\s*\{\s*\}", content):
            e.append(f"Empty method body in {path}")
        if re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", content):
            e.append(f"Empty exception handler in {path}")
        if re.search(r"System\.out\.print(?:ln)?\s*\(", content):
            e.append(f"System.out debug artifact in {path}")
        if re.search(r"System\.exit\s*\(", content):
            e.append(f"Hard System.exit() in {path}")
        if re.search(r"@SuppressWarnings\s*\(", content):
            e.append(f"@SuppressWarnings suppression in {path}")
        if re.search(r"e\.printStackTrace\s*\(", content):
            e.append(f"printStackTrace() instead of logging in {path}")
        if re.search(r"Thread\.sleep\s*\(", content):
            e.append(f"Thread.sleep() in production in {path}")
        if re.search(r"//\s*NOSONAR", content):
            e.append(f"NOSONAR suppression in {path}")
        if re.search(r"Runtime\.getRuntime\(\)\.exec\s*\(", content):
            e.append(f"Runtime.exec() shell execution in {path}")

    # ── Kotlin ──────────────────────────────────────────────────────────
    if lang == "kotlin":
        if re.search(r"fun\s+\w+\s*\([^)]*\)\s*(?::\s*\w+)?\s*\{\s*\}", content):
            e.append(f"Empty function body in {path}")
        if re.search(r"(?:TODO|FIXME)\s*\(", content):
            e.append(f"TODO/FIXME call in {path}")
        if re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", content):
            e.append(f"Empty exception handler in {path}")
        if re.search(r"\bprintln\s*\(", content):
            e.append(f"println() debug artifact in {path}")
        if re.search(r"!!", content):
            e.append(f"Non-null assertion (!!) in {path}")
        if re.search(r"@Suppress\s*\(", content):
            e.append(f"@Suppress suppression in {path}")
        if re.search(r"\bexitProcess\s*\(", content):
            e.append(f"Hard exitProcess() in {path}")
        if re.search(r"Thread\.sleep\s*\(", content):
            e.append(f"Thread.sleep() in production in {path}")
        if re.search(r"Runtime\.getRuntime\(\)\.exec\s*\(", content):
            e.append(f"Runtime.exec() shell execution in {path}")

    # ── C# ──────────────────────────────────────────────────────────────
    if lang == "csharp":
        if re.search(r"(?:public|private|protected|internal)\s+[\w<>,\[\]\s]+\s+\w+\s*\([^)]*\)\s*\{\s*\}", content):
            e.append(f"Empty method body in {path}")
        if re.search(r"catch\s*(?:\([^)]*\))?\s*\{\s*\}", content):
            e.append(f"Empty exception handler in {path}")
        if re.search(r"Console\.Write(?:Line)?\s*\(", content):
            e.append(f"Console.Write debug artifact in {path}")
        if re.search(r"Environment\.Exit\s*\(", content):
            e.append(f"Hard Environment.Exit() in {path}")
        if re.search(r"#pragma\s+warning\s+disable", content):
            e.append(f"#pragma warning disable suppression in {path}")
        if re.search(r"\bdynamic\b", content):
            e.append(f"dynamic type usage in {path}")
        if re.search(r"Thread\.Sleep\s*\(", content):
            e.append(f"Thread.Sleep() in production in {path}")
        if re.search(r"GC\.Collect\s*\(", content):
            e.append(f"Forced GC.Collect() in {path}")
        if re.search(r"Process\.Start\s*\(", content):
            e.append(f"Process.Start() shell execution in {path}")

    # ── Go ──────────────────────────────────────────────────────────────
    if lang == "go":
        if re.search(r"_\s*=\s*err\b", content):
            e.append(f"Suppressed error in {path}")
        if re.search(r"if\s+err\s*!=\s*nil\s*\{\s*\}", content):
            e.append(f"Empty error-handling block in {path}")
        if re.search(r"func\s+\w+\s*\([^)]*\)\s*(?:\([^)]*\)\s*)?\{\s*(?:return\s*$|panic\()", content, re.MULTILINE):
            e.append(f"Stub-like function in {path}")
        if re.search(r"fmt\.Print(?:ln|f)?\s*\(", content) and "func main" not in content:
            e.append(f"fmt.Print debug artifact in {path}")
        if re.search(r"os\.Exit\s*\(", content):
            e.append(f"Hard os.Exit() in {path}")
        if re.search(r"log\.(?:Fatal|Panic)(?:f|ln)?\s*\(", content):
            e.append(f"log.Fatal/Panic hard exit in {path}")
        if re.search(r"//\s*nolint", content):
            e.append(f"nolint suppression in {path}")
        if re.search(r"\bunsafe\.Pointer\b", content):
            e.append(f"unsafe.Pointer in {path}")
        if re.search(r"\bgoto\s+\w+", content):
            e.append(f"goto statement in {path}")
        if re.search(r"exec\.Command\s*\(", content):
            e.append(f"exec.Command shell execution in {path}")

    # ── Rust ────────────────────────────────────────────────────────────
    if lang == "rust":
        if re.search(r"\.unwrap\s*\(\s*\)|\.expect\s*\(", content):
            e.append(f"Unchecked unwrap/expect in {path}")
        if re.search(r"(?:unimplemented|todo)!\s*\(", content):
            e.append(f"todo!/unimplemented! macro in {path}")
        if re.search(r"unreachable!\s*\(", content):
            e.append(f"unreachable! macro in {path}")
        if re.search(r"\bdbg!\s*\(", content):
            e.append(f"dbg! debug macro in {path}")
        if re.search(r"\bprintln!\s*\(", content) and "fn main" not in content:
            e.append(f"println! in library code in {path}")
        if re.search(r"\bunsafe\s*\{", content):
            e.append(f"unsafe block in {path}")
        if re.search(r"#\[allow\s*\(", content):
            e.append(f"#[allow(...)] lint suppression in {path}")
        if re.search(r"match\s+\w+\s*\{[^}]*_\s*=>\s*\{?\s*\}?\s*\}", content):
            e.append(f"Over-broad wildcard match arm in {path}")
        if re.search(r"std::process::exit\s*\(", content):
            e.append(f"Hard process exit in {path}")
        if re.search(r"mem::transmute\s*[<(]", content):
            e.append(f"Unsafe mem::transmute in {path}")
        if re.search(r"Box::leak\s*\(", content):
            e.append(f"Intentional memory leak (Box::leak) in {path}")
        if re.search(r"Command::new\s*\(", content):
            e.append(f"Command::new shell execution in {path}")

    # ── C / C++ ─────────────────────────────────────────────────────────
    if lang in ("c", "cpp"):
        if re.search(r"(?:assert\s*\(\s*0\s*\)|abort\s*\(\s*\)\s*;?)", content):
            e.append(f"Emergency-stop code in {path}")
        if re.search(r"\bmalloc\s*\([^;]+;", content) and "free(" not in content:
            e.append(f"Potential unfreed allocation in {path}")
        if re.search(r"\bprintf\s*\(", content) and "int main" not in content:
            e.append(f"printf debug artifact in {path}")
        if re.search(r"#pragma\s+warning\s*\(\s*disable", content):
            e.append(f"#pragma warning disable suppression in {path}")
        if re.search(r"\bgoto\s+\w+", content):
            e.append(f"goto statement in {path}")
        if re.search(r"\bgets\s*\(", content):
            e.append(f"gets() buffer overflow risk in {path}")
        if re.search(r"\b(?:strcpy|strcat|sprintf)\s*\(", content):
            e.append(f"Unsafe string function (use strn* variant) in {path}")
        if re.search(r"\bsystem\s*\(", content):
            e.append(f"system() shell execution in {path}")
        if re.search(r"\bexit\s*\(", content):
            e.append(f"Hard exit() in {path}")
        if re.search(r"\bpopen\s*\(", content):
            e.append(f"popen() shell execution in {path}")
        if lang == "cpp" and re.search(r"reinterpret_cast\s*<", content):
            e.append(f"reinterpret_cast (unsafe cast) in {path}")

    # ── PHP ─────────────────────────────────────────────────────────────
    if lang == "php":
        if re.search(r"throw\s+new\s+\\?(?:Exception|RuntimeException)\s*\(\s*['\"](?:todo|not implemented|stub)['\"]", content, re.IGNORECASE):
            e.append(f"Unimplemented branch in {path}")
        if re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", content):
            e.append(f"Empty exception handler in {path}")
        if re.search(r"\b(?:var_dump|print_r)\s*\(", content):
            e.append(f"Debug output artifact in {path}")
        if re.search(r"\beval\s*\(", content):
            e.append(f"eval() code execution in {path}")
        if re.search(r"\b(?:die|exit)\s*\(", content):
            e.append(f"die()/exit() hard termination in {path}")
        if re.search(r"@\s*\$", content):
            e.append(f"@ error suppression operator in {path}")
        if re.search(r"\bextract\s*\(", content):
            e.append(f"extract() variable injection in {path}")
        if re.search(r"//\s*@phpstan-ignore", content):
            e.append(f"phpstan-ignore suppression in {path}")
        if re.search(r"\bshell_exec\s*\(", content):
            e.append(f"shell_exec() in {path}")
        if re.search(r"\bexec\s*\(", content):
            e.append(f"exec() shell execution in {path}")

    # ── Ruby ────────────────────────────────────────────────────────────
    if lang == "ruby":
        if re.search(r"raise\s+(?:NotImplementedError|['\"](?:todo|not implemented|stub)['\"])", content, re.IGNORECASE):
            e.append(f"Unimplemented branch in {path}")
        if re.search(r"rescue\s*(?:=>?\s*\w+)?\s*\n\s*(?:end|#)", content):
            e.append(f"Empty rescue block in {path}")
        if re.search(r"\b(?:puts|pp?)\s+", content):
            e.append(f"Debug output artifact in {path}")
        if re.search(r"\b(?:binding\.pry|byebug|debugger)\b", content):
            e.append(f"Debugger artifact in {path}")
        if re.search(r"\beval\s*[\(]", content):
            e.append(f"eval() code execution in {path}")
        if re.search(r"\b(?:exit|exit!)\b", content):
            e.append(f"Hard exit in {path}")
        if re.search(r"#\s*rubocop:disable", content):
            e.append(f"rubocop:disable suppression in {path}")
        if re.search(r"\bsystem\s*[\(]", content):
            e.append(f"system() shell execution in {path}")
        if re.search(r"`[^`]+`", content):
            e.append(f"Backtick shell execution in {path}")

    # ── Swift ───────────────────────────────────────────────────────────
    if lang == "swift":
        if re.search(r"fatalError\s*\(\s*['\"](?:todo|not implemented|stub)['\"]\s*\)", content, re.IGNORECASE):
            e.append(f"Unimplemented branch in {path}")
        if re.search(r"func\s+\w+\s*\([^)]*\)\s*(?:->\s*\w+\s*)?\{\s*\}", content):
            e.append(f"Empty function body in {path}")
        if re.search(r"\bprint\s*\(", content) and "@main" not in content:
            e.append(f"print() debug artifact in {path}")
        if re.search(r"\bpreconditionFailure\s*\(", content):
            e.append(f"preconditionFailure() crash in {path}")
        if re.search(r"\bassertionFailure\s*\(", content):
            e.append(f"assertionFailure() crash in {path}")
        if re.search(r"//\s*swiftlint:disable", content):
            e.append(f"swiftlint:disable suppression in {path}")
        if re.search(r"\btry!\s", content):
            e.append(f"Force try (try!) in {path}")
        if re.search(r"\bas!\s", content):
            e.append(f"Force cast (as!) in {path}")
        if re.search(r"\bexit\s*\(", content):
            e.append(f"Hard exit() in {path}")
        if re.search(r"Process\s*\(\s*\)", content):
            e.append(f"Process() shell execution in {path}")

    # ── R ───────────────────────────────────────────────────────────────
    if lang == "r":
        if re.search(r"stop\s*\(\s*['\"](?:todo|not implemented|stub)['\"]", content, re.IGNORECASE):
            e.append(f"Unimplemented function in {path}")
        if re.search(r"function\s*\([^)]*\)\s*\{\s*\}", content):
            e.append(f"Empty function body in {path}")
        if re.search(r"\b(?:cat|print)\s*\(", content):
            e.append(f"Debug output artifact in {path}")
        if re.search(r"\b(?:quit|q)\s*\(", content):
            e.append(f"Hard quit()/q() in {path}")
        if re.search(r"\beval\s*\(\s*parse\s*\(", content):
            e.append(f"eval(parse()) code execution in {path}")
        if re.search(r"#\s*nolint", content):
            e.append(f"nolint suppression in {path}")
        if re.search(r"<<-", content):
            e.append(f"Global assignment (<<-) in {path}")
        if re.search(r"\bsystem\s*\(", content):
            e.append(f"system() shell execution in {path}")

    # ── MATLAB ──────────────────────────────────────────────────────────
    if lang == "matlab":
        if re.search(r"error\s*\(\s*['\"](?:todo|not implemented|stub)['\"]", content, re.IGNORECASE):
            e.append(f"Unimplemented function in {path}")
        if re.search(r"function\s+.*\n\s*end\b", content):
            e.append(f"Empty function body in {path}")
        if re.search(r"\b(?:disp|fprintf)\s*\(", content):
            e.append(f"Debug output artifact in {path}")
        if re.search(r"\b(?:quit|exit)\s*(?:\(|;|$)", content):
            e.append(f"Hard quit/exit in {path}")
        if re.search(r"\b(?:eval|feval)\s*\(", content):
            e.append(f"eval/feval code execution in {path}")
        if re.search(r"%#ok\b", content):
            e.append(f"%#ok lint suppression in {path}")
        if re.search(r"\bglobal\s+\w+", content):
            e.append(f"Global variable declaration in {path}")
        if re.search(r"\bsystem\s*\(", content):
            e.append(f"system() shell execution in {path}")

    # ── Cross-language crash primitives ─────────────────────────────────
    if lang in ("c", "cpp", "go", "rust", "java", "kotlin", "csharp", "swift"):
        if re.search(r"\b(?:panic|fatal|abort)\b", content, re.IGNORECASE):
            e.append(f"Hard crash primitive present in {path}")

    return e


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        print("ERROR: Invalid JSON input", file=sys.stderr)
        sys.exit(1)

    edits = _extract_edits(payload)
    violations: List[str] = []
    files_checked: set = set()

    for e in edits:
        path = e.get("path", "unknown")
        new = e.get("new_string") or ""

        if not new or path in files_checked:
            continue

        # ── Early exits ─────────────────────────────────────────────────
        ext = Path(path).suffix.lower()
        if ext in _SKIP_EXTENSIONS:
            continue

        lang = _detect_language(path)
        if lang == "unknown":
            continue

        files_checked.add(path)

        # ── Single file read ────────────────────────────────────────────
        content: Optional[str] = None
        try:
            p = Path(path)
            if p.exists():
                size = p.stat().st_size
                if size > MAX_FILE_BYTES:
                    continue  # Skip huge files
                content = p.read_text(errors="replace")
        except Exception as exc:
            violations.append(f"Cannot verify written file {path}: {exc}")
            continue

        if content is None:
            # File doesn't exist yet (new file) — use the edit content
            content = new

        # ── Run all checks on the single loaded content ─────────────────
        violations.extend(_validate_syntax(path, lang, content))
        violations.extend(_check_mocks(path, content))
        violations.extend(_quality_checks(path, lang, content))

    if violations:
        # Deduplicate while preserving order
        deduped = list(dict.fromkeys(violations))
        print("BLOCKED: post_write_verify validation failed", file=sys.stderr)
        for v in deduped:
            print(f"  \u2022 {v}", file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == "__main__":
    main()
