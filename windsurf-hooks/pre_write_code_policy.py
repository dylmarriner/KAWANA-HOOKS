#!/usr/bin/env python3
"""pre_write_code_policy: strict multi-language write-quality enforcement.

Blocks writes that degrade code quality by enforcing:
- Prohibited placeholders / mock artifacts / deferred-work markers
- Language-specific stub and empty-body detection
- Logic preservation (no silent executable-code removal)
- Risky execution/bypass patterns from policy

Performance optimisations vs prior version:
- Patterns compiled once at module level and cached
- Early exit for non-code / config / test files
- File-size guard to skip enormous vendored files
- Categorised violations (HARD FAIL vs WARN)

Supported languages (15):
  python, javascript, typescript, java, kotlin, csharp,
  go, rust, c, cpp, php, ruby, swift, r, matlab
"""

import re
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

# --------------------------------------------------------------------------
# Policy resolution and caching
# --------------------------------------------------------------------------

def _resolve_policy_path() -> Path:
    system = Path("/etc/windsurf/policy/policy.json")
    local = Path(__file__).resolve().parents[1] / "windsurf" / "policy" / "policy.json"
    return system if system.exists() else local


_POLICY_PATH = _resolve_policy_path()
_policy_cache: Optional[Dict[str, Any]] = None
_compiled_prohibited: Optional[List[Tuple[str, "re.Pattern[str]"]]] = None

MAX_CONTENT_BYTES = 512_000  # Skip edits larger than 500 KB (vendored / generated)

COMMENT_PREFIXES = ("#", "//", "/*", "*", "--", "<!--", "%")

_SKIP_EXTENSIONS = frozenset((
    ".json", ".md", ".yaml", ".yml", ".txt", ".toml", ".ini", ".cfg",
    ".csv", ".xml", ".html", ".css", ".svg", ".lock", ".sum",
    ".gitignore", ".editorconfig", ".prettierrc",
))

_EXT_TO_LANG: Dict[str, str] = {
    ".py": "python", ".js": "javascript", ".ts": "typescript",
    ".jsx": "javascript", ".tsx": "typescript", ".java": "java",
    ".c": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
    ".h": "c", ".hpp": "cpp", ".cs": "csharp", ".go": "go",
    ".rs": "rust", ".php": "php", ".rb": "ruby", ".swift": "swift",
    ".kt": "kotlin", ".r": "r", ".m": "matlab",
}


def _load_policy() -> Dict[str, Any]:
    global _policy_cache
    if _policy_cache is not None:
        return _policy_cache
    try:
        _policy_cache = json.loads(_POLICY_PATH.read_text())
    except Exception:
        _policy_cache = {}
    return _policy_cache


def _compile_patterns(
    values: Iterable[str], *, word_boundary: bool = False
) -> List[Tuple[str, "re.Pattern[str]"]]:
    compiled: List[Tuple[str, "re.Pattern[str]"]] = []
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


def _get_prohibited() -> List[Tuple[str, "re.Pattern[str]"]]:
    global _compiled_prohibited
    if _compiled_prohibited is not None:
        return _compiled_prohibited

    policy = _load_policy()
    prohibited_dict = policy.get("prohibited_patterns", {})
    all_prohibited: List[str] = []
    if isinstance(prohibited_dict, dict):
        all_prohibited = sum(prohibited_dict.values(), [])

    atlas_patterns = (policy.get("atlas_gate") or {}).get("escape_patterns", [])
    if isinstance(atlas_patterns, list):
        all_prohibited.extend(atlas_patterns)

    _compiled_prohibited = _compile_patterns(all_prohibited, word_boundary=True)
    return _compiled_prohibited


# --------------------------------------------------------------------------
# Utilities
# --------------------------------------------------------------------------

def _is_comment(line: str) -> bool:
    s = line.strip()
    return not s or s.startswith(COMMENT_PREFIXES)


def _is_executable(line: str) -> bool:
    s = line.strip()
    if not s or _is_comment(s):
        return False
    if re.fullmatch(r"[{}();,\[\]]+", s):
        return False
    return True


def _count_exec(code: str) -> int:
    return sum(1 for line in code.splitlines() if _is_executable(line))


def _detect_language(path: str) -> str:
    return _EXT_TO_LANG.get(Path(path).suffix.lower(), "unknown")


def _first_match(
    patterns: List[Tuple[str, "re.Pattern[str]"]], text: str
) -> Tuple[str, int]:
    for raw, pat in patterns:
        m = pat.search(text)
        if m:
            line_num = text[: m.start()].count("\n") + 1
            return raw, line_num
    return "", 0


def _fail(msg: str, details: Optional[List[str]] = None):
    print("BLOCKED: pre_write_code policy violation", file=sys.stderr)
    print(msg, file=sys.stderr)
    if details:
        for d in details:
            print(f"  \u2022 {d}", file=sys.stderr)
    sys.exit(2)


# --------------------------------------------------------------------------
# Edit extraction
# --------------------------------------------------------------------------

def _extract_edits(payload: Dict[str, Any]) -> List[Dict[str, str]]:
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
    maybe_old = tool_info.get("old_string") or ""
    if maybe_path and isinstance(maybe_new, str):
        return [{"path": maybe_path, "old_string": maybe_old, "new_string": maybe_new}]

    return []


# --------------------------------------------------------------------------
# Language-specific stub / safety checks — all 15 languages
# --------------------------------------------------------------------------

def _check_stubs(lang: str, path: str, new: str) -> List[str]:
    v: List[str] = []

    # ── Python ──────────────────────────────────────────────────────────
    if lang == "python":
        if re.search(r"def\s+\w+\s*\([^)]*\)\s*:\s*(?:pass|\.\.\.|return\s+None|raise\s+NotImplementedError)", new, re.MULTILINE):
            v.append(f"Stub/skeleton Python function in {path}")
        if re.search(r"except\s*:\s*(?:pass|\.\.\.)", new):
            v.append(f"Silent exception swallow in {path}")
        if re.search(r"\bprint\s*\(", new) and "def main" not in new and "if __name__" not in new:
            v.append(f"print() debug artifact in {path}")
        if re.search(r"\b(?:breakpoint|pdb\.set_trace)\s*\(", new):
            v.append(f"Debugger artifact in {path}")
        if re.search(r"#\s*type:\s*ignore", new):
            v.append(f"type: ignore suppression in {path}")
        if re.search(r"#\s*noqa", new):
            v.append(f"noqa lint suppression in {path}")
        if re.search(r"\bsys\.exit\s*\(", new):
            v.append(f"Hard sys.exit() in {path}")
        if re.search(r"\beval\s*\(", new):
            v.append(f"eval() code execution in {path}")
        if re.search(r"\bexec\s*\(", new):
            v.append(f"exec() code execution in {path}")
        if re.search(r"\bpickle\.loads?\s*\(", new):
            v.append(f"Unsafe pickle deserialization in {path}")
        if re.search(r"\b(?:os\.system|subprocess\.call)\s*\(", new):
            v.append(f"Shell execution in {path}")
        if re.search(r"shell\s*=\s*True", new):
            v.append(f"subprocess shell=True in {path}")

    # ── JavaScript / TypeScript ─────────────────────────────────────────
    elif lang in ("javascript", "typescript"):
        if re.search(r"(?:function\s+\w+\s*\([^)]*\)|\([^)]*\)\s*=>)\s*\{\s*\}", new):
            v.append(f"Empty function body in {path}")
        if re.search(r"throw\s+new\s+Error\s*\(\s*['\"](?:todo|not implemented|stub)['\"]\s*\)", new, re.IGNORECASE):
            v.append(f"Unimplemented JS/TS branch in {path}")
        if re.search(r"console\.(log|debug|warn|info)\s*\(", new):
            v.append(f"Console debug artifact in {path}")
        if re.search(r"\bdebugger\b", new):
            v.append(f"Debugger statement in {path}")
        if re.search(r"\balert\s*\(", new):
            v.append(f"alert() artifact in {path}")
        if re.search(r"\beval\s*\(", new):
            v.append(f"eval() code execution in {path}")
        if re.search(r"//\s*@ts-ignore", new):
            v.append(f"@ts-ignore suppression in {path}")
        if re.search(r"//\s*@ts-nocheck", new):
            v.append(f"@ts-nocheck suppression in {path}")
        if re.search(r"//\s*eslint-disable", new):
            v.append(f"eslint-disable suppression in {path}")
        if re.search(r"\bprocess\.exit\s*\(", new):
            v.append(f"Hard process.exit() in {path}")
        if re.search(r"\.catch\s*\(\s*\(?\s*\w*\s*\)?\s*=>\s*\{\s*\}\s*\)", new):
            v.append(f"Empty promise catch handler in {path}")
        if re.search(r"\bdocument\.write\s*\(", new):
            v.append(f"document.write() in {path}")
        if re.search(r"\.innerHTML\s*=", new):
            v.append(f"innerHTML assignment (XSS risk) in {path}")
        if lang == "typescript" and re.search(r":\s*any\b", new):
            v.append(f"TypeScript 'any' type in {path}")
        if re.search(r"\bvar\s+", new):
            v.append(f"var instead of let/const in {path}")

    # ── Java ────────────────────────────────────────────────────────────
    elif lang == "java":
        if re.search(r"(?:public|private|protected)\s+[\w<>,\[\]\s]+\s+\w+\s*\([^)]*\)\s*\{\s*\}", new):
            v.append(f"Empty method body in {path}")
        if re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", new):
            v.append(f"Empty exception handler in {path}")
        if re.search(r"System\.out\.print(?:ln)?\s*\(", new):
            v.append(f"System.out debug artifact in {path}")
        if re.search(r"System\.exit\s*\(", new):
            v.append(f"Hard System.exit() in {path}")
        if re.search(r"@SuppressWarnings\s*\(", new):
            v.append(f"@SuppressWarnings lint suppression in {path}")
        if re.search(r"e\.printStackTrace\s*\(", new):
            v.append(f"printStackTrace() instead of logging in {path}")
        if re.search(r"Thread\.sleep\s*\(", new):
            v.append(f"Thread.sleep() in production in {path}")
        if re.search(r"//\s*NOSONAR", new):
            v.append(f"NOSONAR suppression in {path}")
        if re.search(r"Runtime\.getRuntime\(\)\.exec\s*\(", new):
            v.append(f"Runtime.exec() shell execution in {path}")

    # ── Kotlin ──────────────────────────────────────────────────────────
    elif lang == "kotlin":
        if re.search(r"fun\s+\w+\s*\([^)]*\)\s*(?::\s*\w+)?\s*\{\s*\}", new):
            v.append(f"Empty function body in {path}")
        if re.search(r"(?:TODO|FIXME)\s*\(", new):
            v.append(f"TODO/FIXME call in {path}")
        if re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", new):
            v.append(f"Empty exception handler in {path}")
        if re.search(r"\bprintln\s*\(", new):
            v.append(f"println() debug artifact in {path}")
        if re.search(r"!!", new):
            v.append(f"Non-null assertion (!!) in {path}")
        if re.search(r"@Suppress\s*\(", new):
            v.append(f"@Suppress lint suppression in {path}")
        if re.search(r"\bexitProcess\s*\(", new):
            v.append(f"Hard exitProcess() in {path}")
        if re.search(r"Thread\.sleep\s*\(", new):
            v.append(f"Thread.sleep() in production in {path}")
        if re.search(r"Runtime\.getRuntime\(\)\.exec\s*\(", new):
            v.append(f"Runtime.exec() shell execution in {path}")

    # ── C# ──────────────────────────────────────────────────────────────
    elif lang == "csharp":
        if re.search(r"(?:public|private|protected|internal)\s+[\w<>,\[\]\s]+\s+\w+\s*\([^)]*\)\s*\{\s*\}", new):
            v.append(f"Empty method body in {path}")
        if re.search(r"catch\s*(?:\([^)]*\))?\s*\{\s*\}", new):
            v.append(f"Empty exception handler in {path}")
        if re.search(r"Console\.Write(?:Line)?\s*\(", new):
            v.append(f"Console.Write debug artifact in {path}")
        if re.search(r"Environment\.Exit\s*\(", new):
            v.append(f"Hard Environment.Exit() in {path}")
        if re.search(r"#pragma\s+warning\s+disable", new):
            v.append(f"#pragma warning disable suppression in {path}")
        if re.search(r"\bdynamic\b", new):
            v.append(f"dynamic type usage in {path}")
        if re.search(r"Thread\.Sleep\s*\(", new):
            v.append(f"Thread.Sleep() in production in {path}")
        if re.search(r"GC\.Collect\s*\(", new):
            v.append(f"Forced GC.Collect() in {path}")
        if re.search(r"Process\.Start\s*\(", new):
            v.append(f"Process.Start() shell execution in {path}")

    # ── Go ──────────────────────────────────────────────────────────────
    elif lang == "go":
        if re.search(r"func\s+\w+\s*\([^)]*\)\s*(?:\([^)]*\)\s*)?\{\s*(?:return\s*$|panic\(|TODO|FIXME)", new, re.MULTILINE):
            v.append(f"Stub-like function in {path}")
        if re.search(r"if\s+err\s*!=\s*nil\s*\{\s*\}", new):
            v.append(f"Empty error-handling block in {path}")
        if re.search(r"_\s*=\s*err\b", new):
            v.append(f"Suppressed error in {path}")
        if re.search(r"fmt\.Print(?:ln|f)?\s*\(", new) and "func main" not in new:
            v.append(f"fmt.Print debug artifact in {path}")
        if re.search(r"os\.Exit\s*\(", new):
            v.append(f"Hard os.Exit() in {path}")
        if re.search(r"log\.(?:Fatal|Panic)(?:f|ln)?\s*\(", new):
            v.append(f"log.Fatal/Panic hard exit in {path}")
        if re.search(r"//\s*nolint", new):
            v.append(f"nolint suppression in {path}")
        if re.search(r"\bunsafe\.Pointer\b", new):
            v.append(f"unsafe.Pointer in {path}")
        if re.search(r"\bgoto\s+\w+", new):
            v.append(f"goto statement in {path}")
        if re.search(r"exec\.Command\s*\(", new):
            v.append(f"exec.Command shell execution in {path}")

    # ── Rust ────────────────────────────────────────────────────────────
    elif lang == "rust":
        if re.search(r"(?:unimplemented|todo)!\s*\(", new):
            v.append(f"todo!/unimplemented! macro in {path}")
        if re.search(r"\.unwrap\s*\(\s*\)|\.expect\s*\(", new):
            v.append(f"Unchecked unwrap/expect in {path}")
        if re.search(r"unreachable!\s*\(", new):
            v.append(f"unreachable! macro in {path}")
        if re.search(r"\bdbg!\s*\(", new):
            v.append(f"dbg! debug macro in {path}")
        if re.search(r"\bprintln!\s*\(", new) and "fn main" not in new:
            v.append(f"println! in library code in {path}")
        if re.search(r"\bunsafe\s*\{", new):
            v.append(f"unsafe block in {path}")
        if re.search(r"#\[allow\s*\(", new):
            v.append(f"#[allow(...)] lint suppression in {path}")
        if re.search(r"match\s+\w+\s*\{[^}]*_\s*=>\s*\{?\s*\}?\s*\}", new):
            v.append(f"Over-broad wildcard match arm in {path}")
        if re.search(r"std::process::exit\s*\(", new):
            v.append(f"Hard process exit in {path}")
        if re.search(r"mem::transmute\s*[<(]", new):
            v.append(f"Unsafe mem::transmute in {path}")
        if re.search(r"Box::leak\s*\(", new):
            v.append(f"Intentional memory leak (Box::leak) in {path}")
        if re.search(r"Command::new\s*\(", new):
            v.append(f"Command::new shell execution in {path}")

    # ── C / C++ ─────────────────────────────────────────────────────────
    elif lang in ("c", "cpp"):
        if re.search(r"(?:assert\s*\(\s*0\s*\)|abort\s*\(\s*\)\s*;?)", new, re.IGNORECASE):
            v.append(f"Emergency-stop code in {path}")
        if re.search(r"\bmalloc\s*\([^;]+;", new) and "free(" not in new:
            v.append(f"Potential unfreed allocation in {path}")
        if re.search(r"\bprintf\s*\(", new) and "int main" not in new:
            v.append(f"printf debug artifact in {path}")
        if re.search(r"#pragma\s+warning\s*\(\s*disable", new):
            v.append(f"#pragma warning disable suppression in {path}")
        if re.search(r"\bgoto\s+\w+", new):
            v.append(f"goto statement in {path}")
        if re.search(r"\bgets\s*\(", new):
            v.append(f"gets() buffer overflow risk in {path}")
        if re.search(r"\b(?:strcpy|strcat|sprintf)\s*\(", new):
            v.append(f"Unsafe string function (use strn* variant) in {path}")
        if re.search(r"\bsystem\s*\(", new):
            v.append(f"system() shell execution in {path}")
        if re.search(r"\bexit\s*\(", new):
            v.append(f"Hard exit() in {path}")
        if re.search(r"\bpopen\s*\(", new):
            v.append(f"popen() shell execution in {path}")
        if lang == "cpp" and re.search(r"reinterpret_cast\s*<", new):
            v.append(f"reinterpret_cast (unsafe cast) in {path}")

    # ── PHP ─────────────────────────────────────────────────────────────
    if lang == "php":
        if re.search(r"throw\s+new\s+\\?(?:Exception|RuntimeException)\s*\(\s*['\"](?:todo|not implemented|stub)['\"]", new, re.IGNORECASE):
            v.append(f"Unimplemented branch in {path}")
        if re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", new):
            v.append(f"Empty exception handler in {path}")
        if re.search(r"\b(?:var_dump|print_r)\s*\(", new):
            v.append(f"Debug output artifact in {path}")
        if re.search(r"\beval\s*\(", new):
            v.append(f"eval() code execution in {path}")
        if re.search(r"\b(?:die|exit)\s*\(", new):
            v.append(f"die()/exit() hard termination in {path}")
        if re.search(r"@\s*\$", new):
            v.append(f"@ error suppression operator in {path}")
        if re.search(r"\bextract\s*\(", new):
            v.append(f"extract() variable injection in {path}")
        if re.search(r"//\s*@phpstan-ignore", new):
            v.append(f"phpstan-ignore suppression in {path}")
        if re.search(r"\bshell_exec\s*\(", new):
            v.append(f"shell_exec() in {path}")
        if re.search(r"\bexec\s*\(", new):
            v.append(f"exec() shell execution in {path}")

    # ── Ruby ────────────────────────────────────────────────────────────
    if lang == "ruby":
        if re.search(r"raise\s+(?:NotImplementedError|['\"](?:todo|not implemented|stub)['\"])", new, re.IGNORECASE):
            v.append(f"Unimplemented branch in {path}")
        if re.search(r"rescue\s*(?:=>?\s*\w+)?\s*\n\s*(?:end|#)", new):
            v.append(f"Empty rescue block in {path}")
        if re.search(r"\b(?:puts|pp?)\s+", new):
            v.append(f"Debug output artifact in {path}")
        if re.search(r"\b(?:binding\.pry|byebug|debugger)\b", new):
            v.append(f"Debugger artifact in {path}")
        if re.search(r"\beval\s*[\(]", new):
            v.append(f"eval() code execution in {path}")
        if re.search(r"\b(?:exit|exit!)\b", new):
            v.append(f"Hard exit in {path}")
        if re.search(r"#\s*rubocop:disable", new):
            v.append(f"rubocop:disable suppression in {path}")
        if re.search(r"\bsystem\s*[\(]", new):
            v.append(f"system() shell execution in {path}")
        if re.search(r"`[^`]+`", new):
            v.append(f"Backtick shell execution in {path}")

    # ── Swift ───────────────────────────────────────────────────────────
    if lang == "swift":
        if re.search(r"fatalError\s*\(\s*['\"](?:todo|not implemented|stub)['\"]\s*\)", new, re.IGNORECASE):
            v.append(f"Unimplemented branch in {path}")
        if re.search(r"func\s+\w+\s*\([^)]*\)\s*(?:->\s*\w+\s*)?\{\s*\}", new):
            v.append(f"Empty function body in {path}")
        if re.search(r"\bprint\s*\(", new) and "@main" not in new:
            v.append(f"print() debug artifact in {path}")
        if re.search(r"\bpreconditionFailure\s*\(", new):
            v.append(f"preconditionFailure() crash in {path}")
        if re.search(r"\bassertionFailure\s*\(", new):
            v.append(f"assertionFailure() crash in {path}")
        if re.search(r"//\s*swiftlint:disable", new):
            v.append(f"swiftlint:disable suppression in {path}")
        if re.search(r"\btry!\s", new):
            v.append(f"Force try (try!) in {path}")
        if re.search(r"\bas!\s", new):
            v.append(f"Force cast (as!) in {path}")
        if re.search(r"\bexit\s*\(", new):
            v.append(f"Hard exit() in {path}")
        if re.search(r"Process\s*\(\s*\)", new):
            v.append(f"Process() shell execution in {path}")

    # ── R ───────────────────────────────────────────────────────────────
    if lang == "r":
        if re.search(r"stop\s*\(\s*['\"](?:todo|not implemented|stub)['\"]", new, re.IGNORECASE):
            v.append(f"Unimplemented function in {path}")
        if re.search(r"function\s*\([^)]*\)\s*\{\s*\}", new):
            v.append(f"Empty function body in {path}")
        if re.search(r"#\s*(?:TODO|FIXME|XXX|HACK)\b", new, re.IGNORECASE):
            v.append(f"Incomplete marker in {path}")
        if re.search(r"\b(?:cat|print)\s*\(", new):
            v.append(f"Debug output artifact in {path}")
        if re.search(r"\b(?:quit|q)\s*\(", new):
            v.append(f"Hard quit()/q() in {path}")
        if re.search(r"\beval\s*\(\s*parse\s*\(", new):
            v.append(f"eval(parse()) code execution in {path}")
        if re.search(r"#\s*nolint", new):
            v.append(f"nolint suppression in {path}")
        if re.search(r"<<-", new):
            v.append(f"Global assignment (<<-) in {path}")
        if re.search(r"\bsystem\s*\(", new):
            v.append(f"system() shell execution in {path}")

    # ── MATLAB ──────────────────────────────────────────────────────────
    if lang == "matlab":
        if re.search(r"error\s*\(\s*['\"](?:todo|not implemented|stub)['\"]", new, re.IGNORECASE):
            v.append(f"Unimplemented function in {path}")
        if re.search(r"function\s+.*\n\s*end\b", new):
            v.append(f"Empty function body in {path}")
        if re.search(r"%\s*(?:TODO|FIXME|XXX|HACK)\b", new, re.IGNORECASE):
            v.append(f"Incomplete marker in {path}")
        if re.search(r"\b(?:disp|fprintf)\s*\(", new):
            v.append(f"Debug output artifact in {path}")
        if re.search(r"\b(?:quit|exit)\s*(?:\(|;|$)", new):
            v.append(f"Hard quit/exit in {path}")
        if re.search(r"\b(?:eval|feval)\s*\(", new):
            v.append(f"eval/feval code execution in {path}")
        if re.search(r"%#ok\b", new):
            v.append(f"%#ok lint suppression in {path}")
        if re.search(r"\bglobal\s+\w+", new):
            v.append(f"Global variable declaration in {path}")
        if re.search(r"\bsystem\s*\(", new):
            v.append(f"system() shell execution in {path}")

    return v


# --------------------------------------------------------------------------
# Production safety checks (cross-language)
# --------------------------------------------------------------------------

def _check_production_safety(lang: str, path: str, new: str) -> List[str]:
    v: List[str] = []

    if re.search(r"if\s+(?:False|0|None|\"\")\s*:", new):
        v.append(f"Conditionally disabled code block in {path}")

    if re.search(r"\b(?:DEBUG|TEST|TEMPORARY_BYPASS)\b", new):
        v.append(f"Debug/test bypass marker in {path}")

    if lang in ("c", "cpp", "go", "rust", "java", "kotlin", "csharp", "swift"):
        if re.search(r"\b(?:panic|fatal|abort)\b", new, re.IGNORECASE):
            v.append(f"Hard crash primitive present in {path}")

    return v


# --------------------------------------------------------------------------
# Python IO error handling check
# --------------------------------------------------------------------------

def _check_python_io_handling(path: str, new: str) -> List[str]:
    violations: List[str] = []
    for func in re.finditer(r"def\s+(\w+)\s*\([^)]*\)\s*:", new):
        func_start = func.end()
        next_func = re.search(r"\ndef\s+\w+", new[func_start:])
        func_end = func_start + next_func.start() if next_func else len(new)
        body = new[func_start:func_end]
        if not body.strip():
            continue
        if re.search(r"(?:open\s*\(|requests\.|urllib\.|json\.load|os\.)", body):
            if not re.search(r"try:|except", body):
                violations.append(
                    f"Missing error handling in {path} function {func.group(1)}"
                )
    return violations


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    prohibited = _get_prohibited()

    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        _fail("Invalid JSON input")

    edits = _extract_edits(payload)
    if not edits:
        _fail(
            "No write edits found in payload",
            ["Hook expects tool_info.edits or equivalent single-write payload"],
        )

    violations: List[str] = []

    for e in edits:
        old = e.get("old_string") or ""
        new = e.get("new_string") or ""
        path = e.get("path", "unknown")

        # ── Early exits ─────────────────────────────────────────────────
        low_path = path.lower()
        ext = Path(path).suffix.lower()

        # Skip config / docs / non-code
        if ext in _SKIP_EXTENSIONS:
            continue

        # Skip test / spec files
        if "test" in low_path or "spec" in low_path:
            continue

        # Skip enormous files (vendored / generated)
        if len(new) > MAX_CONTENT_BYTES:
            continue

        if not new.strip():
            violations.append(f"HARD FAIL: Code completely removed in {path}")
            continue

        lang = _detect_language(path)

        # ── Prohibited pattern check ────────────────────────────────────
        pat, line_num = _first_match(prohibited, new)
        if pat:
            violations.append(
                f"HARD FAIL: Prohibited pattern '{pat}' in {path}:{line_num}"
            )

        # ── Language-specific stub checks ───────────────────────────────
        violations.extend(_check_stubs(lang, path, new))

        # ── Logic removal guard ─────────────────────────────────────────
        old_exec = _count_exec(old)
        new_exec = _count_exec(new)
        if old_exec > 0 and new_exec < old_exec and new.strip():
            violations.append(
                f"HARD FAIL: Logic removal in {path} ({old_exec} \u2192 {new_exec} lines)"
            )

        # ── Production safety ───────────────────────────────────────────
        violations.extend(_check_production_safety(lang, path, new))

        # ── Python IO handling ──────────────────────────────────────────
        if lang == "python":
            violations.extend(_check_python_io_handling(path, new))

    if violations:
        deduped = list(dict.fromkeys(violations))
        _fail(
            "HARD FAIL: Code does not meet write policy "
            "(must be production-grade and fully implemented)",
            deduped,
        )

    sys.exit(0)


if __name__ == "__main__":
    main()
