# Contributing to windsurf-hooker

Thank you for considering a contribution. This document explains how to contribute effectively.

---

## Table of Contents

- [Types of Contributions](#types-of-contributions)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Making Changes](#making-changes)
- [Testing](#testing)
- [Submitting a Pull Request](#submitting-a-pull-request)
- [Code Standards](#code-standards)

---

## Types of Contributions

- **Bug fixes** — hook scripts producing false positives/negatives, deploy failures
- **New hooks** — additional enforcement patterns for new languages or threat models
- **Extension improvements** — VS Code extension UI, new toggles, new commands
- **Documentation** — accuracy fixes, examples, missing sections
- **New language support** — adding a language to the 15-language enforcement matrix
- **Policy patterns** — adding dangerous patterns to `policy.json`

---

## Getting Started

1. **Fork** the repository on GitHub
2. **Clone** your fork:
   ```bash
   git clone https://github.com/YOUR_USERNAME/windsurf-hooker.git
   cd windsurf-hooker
   ```
3. **Run init:**
   ```bash
   ./init
   ```
4. **Create a branch:**
   ```bash
   git checkout -b feat/my-improvement
   # or: fix/false-positive-in-java-hook
   ```

---

## Development Setup

### Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Linux | Any | Required for hook scripts and deploy.sh |
| Python | 3.8+ | Hook scripts |
| Node.js | 18+ | VS Code extension + ATLAS-GATE-MCP |
| bash | 4.0+ | deploy.sh |
| sudo access | — | deploy.sh targets system dirs |

### Optional tools

```bash
sudo apt-get install shellcheck   # bash linting
sudo apt-get install shfmt        # bash formatting
pip install pyflakes              # Python linting
```

### Working on the VS Code extension

```bash
cd ATLAS-GATE-EXTENSION
npm install
npm run watch   # or npm run compile for one-shot
# Press F5 in VS Code to launch Extension Development Host
```

---

## Project Structure

```
windsurf-hooker/
├── windsurf-hooks/          # Windsurf IDE Python hook scripts
├── antigravity-hooks/       # Antigravity (Gemini CLI) Python hook scripts
├── windsurf/                # Windsurf IDE configuration tree
│   ├── hooks.json           # Active hook registry
│   ├── policy/              # Policy JSON files
│   ├── rules/               # Global AI rules (Markdown)
│   ├── skills/              # Agent skill packages
│   └── global_workflows/    # Slash command workflows
├── antigravity/             # Antigravity configuration tree
├── imported-skills/         # Third-party skill packages
├── ATLAS-GATE-EXTENSION/        # VS Code/Windsurf/Cursor sidebar extension
├── deploy.sh                # Main deployment orchestrator (requires sudo)
├── init                     # First-time setup script
└── docs/                    # Signed ATLAS-GATE plans, templates
```

---

## Making Changes

### Adding a new hook script

1. Write the Python script in `windsurf-hooks/` (or `antigravity-hooks/`):
   - Read stdin as JSON for context
   - Exit `0` to allow, `1` to block
   - Print blocking reason to stdout (shown to the AI agent)
   - Use stderr for debug logging only

2. Add the hook entry to `windsurf/hooks.json`:
   ```json
   {
     "hooks": {
       "pre_write_code": [
         {
           "command": "python3 /usr/local/share/windsurf-hooks/my_new_hook.py",
           "show_output": true,
           "phase": "my_new_hook"
         }
       ]
     }
   }
   ```

3. Add a `HookDefinition` to `ALL_HOOKS` in `ATLAS-GATE-EXTENSION/src/hooksManager.ts` so it appears in the extension UI.

4. Deploy and test: `sudo ./deploy.sh`

### Hook script standards

```python
#!/usr/bin/env python3
"""
my_new_hook.py — Brief description of what this enforces.

Exits 0 (allow) or 1 (block).
"""
import json
import sys

def main() -> int:
    try:
        context = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError):
        # If no valid JSON on stdin, allow (don't block legitimate operations)
        return 0

    # ... enforcement logic ...

    return 0  # or 1 to block

if __name__ == '__main__':
    sys.exit(main())
```

Rules:
- **Never block silently** — always print the reason before exiting 1
- **Fail open on parse errors** — if context is malformed, return 0 (allow)
- **No network calls** — hooks must work fully offline
- **No side effects on exit 0** — only write state files if blocking/warning
- **Load policy from file, not hardcoded** — read from `/etc/windsurf/policy/policy.json`

### Modifying policy.json

Add new prohibited patterns to `windsurf/policy/policy.json` under the appropriate category. Pattern format is Python `re` regex.

### Bash script standards

```bash
# Good — descriptive names, explicit error handling
deploy_my_feature() {
    local src="$1"
    local dest="$2"

    if [[ ! -d "$src" ]]; then
        log_error "Source not found: $src"
        return 1
    fi

    cp -r "$src" "$dest" || { log_error "Copy failed"; return 1; }
    log_info "Deployed $src to $dest"
}
```

Rules:
- `set -e` at top of scripts
- All variables quoted: `"$var"`
- `local` for function variables
- Log every significant step with `log_info`/`log_error`
- Verify results after operations

---

## Testing

### Hook scripts

```bash
# Create a test context JSON
echo '{"content": "def foo():\n    pass\n", "path": "src/main.py"}' | \
  python3 windsurf-hooks/pre_write_code_policy.py
# Exit 1 = blocked, Exit 0 = allowed
```

### deploy.sh

```bash
# Run in dry-run mode (set destinations to temp dirs)
WINDSURF_HOOKS_DEST1="$(mktemp -d)" \
WINDSURF_DEST="$(mktemp -d)" \
  sudo ./deploy.sh
```

### VS Code extension

See [ATLAS-GATE-EXTENSION/CONTRIBUTING.md](ATLAS-GATE-EXTENSION/CONTRIBUTING.md) for the extension manual test checklist.

### Automated tests

```bash
# Run the CI test suite
bash .github/workflows/tests.yml   # (or via: gh act)
```

---

## Submitting a Pull Request

1. **Update from main:**
   ```bash
   git fetch origin && git rebase origin/main
   ```

2. **Lint your changes:**
   ```bash
   shellcheck deploy.sh init       # bash
   python3 -m pyflakes windsurf-hooks/my_hook.py  # Python
   cd ATLAS-GATE-EXTENSION && npm run compile          # TypeScript
   ```

3. **Push and open a PR:**
   ```bash
   git push origin feat/my-improvement
   ```

4. **PR description should include:**
   - What changed and why
   - How to test it
   - Whether it changes hook behavior (may affect existing users)

---

## Code Standards

### Commit messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: add Ruby support to pre_write_code_policy.py
fix: false positive in Java empty-function detection
docs: update ARCHITECTURE.md with extension data flow
refactor: extract pattern loader into shared utility
```

### No placeholder code

All contributions must be complete implementations. No `TODO`, `FIXME`, `pass`, `raise NotImplementedError`, or stub functions. This is enforced by the hooks themselves.

### No secrets

Never commit API keys, private keys, passwords, or credentials. The `.atlas-gate/.cosign-keys/` directory is git-ignored. Keep it that way.

---

## Questions

Open a [GitHub Issue](https://github.com/dylanmarriner/windsurf-hooker/issues/new) with the `question` label.

For security issues, see [SECURITY.md](SECURITY.md).
