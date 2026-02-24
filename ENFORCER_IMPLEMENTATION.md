# WindSurf Enforcer Implementation

## Overview

The windsurf-enforcer is a **deterministic, fail-closed policy layer** that prevents incomplete code constructs across all supported languages.

**No tiers. No configuration surface for weakening. Single unconditional enforcement mode.**

---

## Architecture

### System Integration

```
WindSurf Hook System
    ↓
[pre_write_code hooks]
    ↓
[pre_write_enforcer] ← NEW INTEGRATION
    Calls: windsurf-hooks/enforcer/validator.py
    Blocks if: Any incomplete construct detected
    ↓
[pre_filesystem_write hooks]
    ↓
[Code written to disk]
```

### Components

| Component | Path | Purpose |
|-----------|------|---------|
| Hook Bridge | `windsurf-hooks/pre_write_enforcer.py` | Converts windsurf payload to enforcer format |
| Validator | `windsurf-hooks/enforcer/validator.py` | Core validation engine (regex + AST) |
| Config Loader | `windsurf-hooks/enforcer/config_loader.py` | Loads policy and language rules |
| Patterns | `windsurf-hooks/enforcer/patterns.py` | Regex rule compilation and matching |
| AST Engine | `windsurf-hooks/enforcer/ast_engine.py` | Tree-sitter AST analysis |
| Policy | `windsurf-hooks/enforcer/etc/windsurf/enforcer/policy.yaml` | Global enforcement configuration |
| Languages | `windsurf-hooks/enforcer/etc/windsurf/enforcer/languages/*.yaml` | 10 language rule sets |

---

## Enforcement Model

### Single Mode, Always On

```yaml
# windsurf-hooks/enforcer/etc/windsurf/enforcer/policy.yaml
enforcement:
  regex_enabled: true          # Always ON
  ast_enabled: true            # Always ON
  require_parsers: true        # Parser missing = hard failure
  max_violations: 0            # Zero tolerance
```

**Configuration cannot be weakened at runtime.**

### Blocked Patterns

All languages block:

#### 1. Incomplete Markers
- `# TODO`, `// FIXME`, `/* XXX */` (case-insensitive)
- `HACK`, `TEMP` variants

#### 2. Explicit Errors
- Python: `raise NotImplementedError`
- JavaScript/TypeScript: `throw new Error("Not implemented")`
- Go: `panic("Not implemented")`
- Rust: `todo!()`, `unimplemented!()`
- Java: `throw new UnsupportedOperationException`
- C#: `throw new NotImplementedException()`
- C++: `throw std::runtime_error("...")`
- PHP: `throw new Exception`
- Swift: `fatalError("...")`

#### 3. Empty Bodies (AST-validated)
- Empty function bodies: `{ }`
- Empty method bodies: `{ }`

---

## Supported Languages

| Language | Extensions | Rules | Status |
|----------|-----------|-------|--------|
| Python | .py | 4 regex + AST | ✓ Full |
| JavaScript | .js, .mjs, .cjs | 4 regex + AST | ✓ Full |
| TypeScript | .ts, .tsx | 3 regex + AST | ✓ Full |
| Java | .java | 3 regex + AST | ✓ Full |
| C# | .cs | 3 regex + AST | ✓ Full |
| C++ | .cc, .cpp, .h | 3 regex + AST | ✓ Full |
| Go | .go | 3 regex + AST | ✓ Full |
| Rust | .rs | 3 regex + AST | ✓ Full |
| PHP | .php | 3 regex + AST | ✓ Full |
| Swift | .swift | 3 regex + AST | ✓ Full |

---

## Integration with Existing System

### hooks.json

```json
{
  "pre_write_enforcer": [
    {
      "command": "python3 windsurf-hooks/pre_write_enforcer.py",
      "show_output": true,
      "phase": "deterministic_enforcement"
    }
  ]
}
```

**Phase**: Runs after `pre_write_code` policy hooks, before `pre_filesystem_write`.

### policy.json

```json
{
  "enforcer_system": {
    "enabled": true,
    "mode": "deterministic",
    "enforcement_rules": {
      "regex_enabled": true,
      "ast_enabled": true,
      "require_parsers": true,
      "fail_on_any_violation": true
    }
  }
}
```

---

## How It Works

### 1. Code Edit Initiated
User writes code in WindSurf IDE, triggers `pre_write_code` hook phase.

### 2. Enforcer Hook Runs
`windsurf-hooks/pre_write_enforcer.py` is invoked with payload:

```json
{
  "tool_info": {
    "edits": [
      {
        "path": "src/example.py",
        "new_string": "def compute():\n    raise NotImplementedError"
      }
    ]
  }
}
```

### 3. For Each Edit
1. **Infer language** from file extension
2. **Skip unsupported languages** (silently)
3. **Create enforcer payload**:
   ```json
   {
     "event": "post_generate",
     "language": "python",
     "inputs": [{"path": "...", "content": "..."}]
   }
   ```
4. **Call validator.validate_payload()**
5. **Collect violations** (regex + AST)

### 4. Decision
- **No violations**: Code passes, hook exits 0
- **Violations found**: Block and report, hook exits 2

### 5. On Block
Hook prints to stderr:

```
BLOCKED: pre_write_enforcer - Code failed deterministic enforcement
Code failed mandatory completeness enforcement. All code must be fully implemented...
  src/example.py - py.not_implemented: explicit unimplemented exception
    raise NotImplementedError
```

---

## File Structure

```
windsurf-hooks/
├── enforcer/
│   ├── __init__.py
│   ├── config_loader.py          # Load policy.yaml + language YAMLs
│   ├── patterns.py               # Regex rule compilation
│   ├── ast_engine.py             # Tree-sitter AST validation
│   ├── validator.py              # Core validation logic
│   ├── hooks/
│   │   ├── pre_generate.py       # Standalone hook (optional)
│   │   └── post_generate.py      # Standalone hook (optional)
│   ├── bin/
│   │   └── windsurf-enforce      # Standalone CLI (optional)
│   ├── git-hooks/
│   │   └── pre-commit            # Git hook (optional)
│   ├── etc/windsurf/enforcer/
│   │   ├── policy.yaml           # Global policy (single-mode)
│   │   └── languages/
│   │       ├── python.yaml
│   │       ├── javascript.yaml
│   │       ├── typescript.yaml
│   │       ├── java.yaml
│   │       ├── csharp.yaml
│   │       ├── cpp.yaml
│   │       ├── go.yaml
│   │       ├── rust.yaml
│   │       ├── php.yaml
│   │       └── swift.yaml
│   ├── README.md                 # Enforcer docs
│   ├── INSTALL.md                # Installation guide
│   └── INTEGRATION.md            # Integration guide
├── pre_write_enforcer.py         # ← Hook entry point
└── ... (other hooks)
```

---

## Dependencies

### Python Packages

```
pyyaml>=6.0                    # YAML parsing
tree_sitter>=0.20.0           # AST parsing (required)
tree_sitter_languages>=0.4.0  # Language grammars (required)
```

Install:

```bash
pip install pyyaml tree_sitter tree_sitter_languages
```

### System

- Python 3.9+
- bash

---

## Testing

### Test Case 1: Block NotImplementedError (Python)

```bash
cat > /tmp/test.json << 'EOF'
{
  "tool_info": {
    "edits": [
      {
        "path": "src/test.py",
        "new_string": "def compute():\n    raise NotImplementedError\n"
      }
    ]
  }
}
EOF

cat /tmp/test.json | python3 windsurf-hooks/pre_write_enforcer.py
# Exit code: 2 (blocked)
```

### Test Case 2: Block TODO Comment (JavaScript)

```bash
cat > /tmp/test2.json << 'EOF'
{
  "tool_info": {
    "edits": [
      {
        "path": "src/api.js",
        "new_string": "// TODO: implement parsing\nfunction parse() { return null; }\n"
      }
    ]
  }
}
EOF

cat /tmp/test2.json | python3 windsurf-hooks/pre_write_enforcer.py
# Exit code: 2 (blocked on TODO)
```

### Test Case 3: Allow Complete Code (Python)

```bash
cat > /tmp/test3.json << 'EOF'
{
  "tool_info": {
    "edits": [
      {
        "path": "src/math.py",
        "new_string": "def add(a, b):\n    return a + b\n"
      }
    ]
  }
}
EOF

cat /tmp/test3.json | python3 windsurf-hooks/pre_write_enforcer.py
# Exit code: 0 (allowed)
```

---

## Failure Modes (Fail-Closed)

| Condition | Result |
|-----------|--------|
| Missing config file | Block (ConfigError) |
| Unknown language | Block (ConfigError) |
| Unreadable input file | Block (ValidationError) |
| Tree-sitter parser unavailable | Block (AstUnavailable) |
| Invalid YAML in policy | Block (ConfigError) |
| Any violation detected | Block (ValidationError) |

**There is no "soft fail" or "warning" mode.** Missing anything → block.

---

## Performance

- Regex matching: ~1-2ms per file
- AST parsing: ~20-100ms per file (tree-sitter)
- Total per file: ~25-100ms

For a typical 10-file change: ~250-1000ms total.

---

## Extension

### Adding a Language

1. Create `windsurf-hooks/enforcer/etc/windsurf/enforcer/languages/newlang.yaml`:

```yaml
language: newlang
file_extensions: [".nl"]

regex_rules:
  - id: nl.todo_comment
    description: comment markers
    pattern: '(?i)//.*\b(TODO|FIXME)\b'

structural_rules:
  - id: nl.empty_function
    kind: empty_function_body
```

2. Add to policy.yaml language_registry:

```yaml
language_registry:
  newlang: ./languages/newlang.yaml
```

3. No restart required; configuration is read per-invocation.

---

## Design Invariants

✓ **Single mode**: No tiers, no configuration surface for weakening  
✓ **Deterministic**: Same code always produces same result  
✓ **Fail-closed**: Any unknown config or missing parser → block  
✓ **No network**: Pure local validation  
✓ **Auditable**: All violations logged to JSONL  
✓ **Language-aware**: AST validation per language  
✓ **Zero tolerance**: max_violations: 0

---

## Related Documentation

- [Enforcer README](windsurf-hooks/enforcer/README.md) - Feature overview
- [Installation Guide](windsurf-hooks/enforcer/INSTALL.md) - Setup instructions
- [Integration Guide](windsurf-hooks/enforcer/INTEGRATION.md) - System integration
- [Specification](ENFORCEMENT_SPECIFICATION.md) - Original requirements

---

## Status

**Implementation: Complete**

- ✓ Core validator (regex + AST)
- ✓ Config loader (tierless single-mode)
- ✓ 10 language rule sets
- ✓ Hook integration (pre_write_enforcer)
- ✓ Policy documentation (policy.json)
- ✓ Tests (pytest suite in tests/test_enforcer.py)
- ✓ Standalone CLI (windsurf-hooks/enforcer/bin/windsurf-enforce)
- ✓ Git hook (windsurf-hooks/enforcer/git-hooks/pre-commit)
