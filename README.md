# windsurf-hooker

<div align="center">

![Version](https://img.shields.io/badge/version-6.0.0-brightgreen?style=for-the-badge)
![License](https://img.shields.io/badge/license-MIT-blue?style=for-the-badge)
![Python](https://img.shields.io/badge/python-3.8+-blue?style=for-the-badge&logo=python)
![Platform](https://img.shields.io/badge/platform-linux-lightgrey?style=for-the-badge)

**Enterprise AI agent governance for Windsurf IDE and Google Gemini CLI (Antigravity).**

[Overview](#overview) · [Quick Start](#-quick-start) · [Hook Reference](#-hook-reference) · [ATLAS-GATE MCP](#-atlas-gate-mcp) · [VS Code Extension](#-vs-code-extension) · [Architecture](#-architecture) · [Deployment](#-deployment) · [Contributing](#-contributing) · [Sponsor](#-sponsor)

</div>

---

## Overview

windsurf-hooker is a governance and enforcement layer that intercepts AI agent actions before they execute. It wraps the **Windsurf IDE** (Codeium Cascade) and **Google Gemini CLI (Antigravity)** with Python hook scripts that enforce:

- **No incomplete code** — stubs, TODOs, empty functions, and placeholder patterns are hard-blocked across 15 languages
- **No dangerous commands** — `rm -rf /`, `mkfs`, `curl | sh`, `eval`, and 20+ more are blocked at the shell level
- **Plan-based authorization** — AI agents must present a cryptographically-signed ATLAS-GATE plan before writing code
- **Technical debt gate** — existing violations must be remediated before new feature plans are approved
- **Cryptographic audit trail** — every MCP tool call logged and signed via ATLAS-GATE-MCP

> **Core philosophy:** *Antigravity decides. Windsurf executes. ATLAS enforces.*

The system ships with a **[VS Code extension](ATLAS-GATE-EXTENSION/)** (also works in Windsurf and Cursor) that gives you a sidebar UI to toggle individual hooks on and off, manage kill switch modes, and install ATLAS-GATE-MCP — all without touching JSON files.

---

## 🚀 Quick Start

### Option 1: VS Code Extension (Recommended)

```bash
# Clone both repos
git clone https://github.com/dylanmarriner/windsurf-hooker.git /home/lin/Documents/windsurf-hooker
git clone https://github.com/dylanmarriner/ATLAS-GATE-MCP.git /home/lin/Documents/ATLAS-GATE-MCP

# Build and install the extension
cd /home/lin/Documents/windsurf-hooker/ATLAS-GATE-EXTENSION
npm install && npm run compile && npx vsce package
# Install the .vsix via Extensions panel → ⋯ → Install from VSIX
```

The extension auto-deploys hooks when it activates. If it needs `sudo`, a terminal opens for your password.

### Option 2: Manual Deployment

```bash
git clone https://github.com/dylanmarriner/windsurf-hooker.git
cd windsurf-hooker
./init           # installs git hooks, runs first deployment
# or
sudo ./deploy.sh # deploy directly
```

### Verify Deployment

```bash
ls /usr/local/share/windsurf-hooks/   # Windsurf hook scripts
ls /usr/local/share/antigravity-hooks/ # Antigravity hook scripts
ls /etc/windsurf/                      # Windsurf config
ls /etc/antigravity/                   # Antigravity config
```

---

## 🪝 Hook Reference

### Windsurf Hooks (`windsurf-hooks/`)

These hooks intercept actions in the **Windsurf IDE** (Codeium Cascade).

#### Active Hooks (deployed by default)

| Hook | Event | What it enforces |
|------|-------|-----------------|
| [`pre_user_prompt_gate.py`](windsurf-hooks/pre_user_prompt_gate.py) | `pre_user_prompt` | Classifies prompt intent (mutation vs read-only). Extracts ATLAS-GATE plan references. Annotates — never blocks. |
| [`pre_write_code_policy.py`](windsurf-hooks/pre_write_code_policy.py) | `pre_write_code` | Blocks stubs, empty functions, logic removal, debug artifacts, and 25+ unsafe patterns across 15 languages. Loads rules from `/etc/windsurf/policy/policy.json`. |
| [`post_write_verify.py`](windsurf-hooks/post_write_verify.py) | `post_write_code` | Validates syntax and quality after every write. Checks brace matching, `TODO`/`FIXME` markers, mock patterns in tests, and unsafe APIs (`eval`, `innerHTML`, `shell=True`, `mem::transmute`, `gets()`, etc.). |
| [`pre_run_command_kill_switch.py`](windsurf-hooks/pre_run_command_kill_switch.py) | `pre_run_command` | Three-mode command gate: `standard` (pattern-based blocking), `execution_only` (MCP-only), `locked` (all commands blocked). Reads mode from `/etc/windsurf/policy/executor_control.json`. |

#### Additional Hooks (available, toggled via extension)

| Hook | Event | What it enforces |
|------|-------|-----------------|
| [`post_refusal_audit.py`](windsurf-hooks/post_refusal_audit.py) | `post_write_code` | Records AI refusal events for audit trail. |
| [`pre_mcp_tool_use_atlas_gate.py`](windsurf-hooks/pre_mcp_tool_use_atlas_gate.py) | `pre_mcp_tool_use` | Primary ATLAS-GATE boundary for all MCP tool calls. |
| [`pre_mcp_tool_use_allowlist.py`](windsurf-hooks/pre_mcp_tool_use_allowlist.py) | `pre_mcp_tool_use` | Allowlist-based MCP filtering fallback. |
| [`pre_run_command_blocklist.py`](windsurf-hooks/pre_run_command_blocklist.py) | `pre_run_command` | Pattern-based command blocklist. |
| [`pre_filesystem_write_atlas_enforcement.py`](windsurf-hooks/pre_filesystem_write_atlas_enforcement.py) | `pre_filesystem_write` | ATLAS-GATE validation for file write operations. |
| [`pre_filesystem_write_enforcement_protection.py`](windsurf-hooks/pre_filesystem_write_enforcement_protection.py) | `pre_filesystem_write` | Blocks direct writes to enforcement system files. |
| [`pre_write_completeness.py`](windsurf-hooks/pre_write_completeness.py) | `pre_write_code` | Total implementation requirement — no TODOs or stubs allowed. |
| [`pre_write_diff_quality.py`](windsurf-hooks/pre_write_diff_quality.py) | `pre_write_code` | Diff size quality gate (max 100 lines/edit in SHIP mode). |
| [`post_write_coverage_enforcement.py`](windsurf-hooks/post_write_coverage_enforcement.py) | `post_write_code` | Hard-fails on missing test coverage or mock usage in test suite. |
| [`post_write_observability.py`](windsurf-hooks/post_write_observability.py) | `post_write_code` | Warns (or blocks in SHIP mode) on missing logging in large changes. |
| [`post_session_entropy_check.py`](windsurf-hooks/post_session_entropy_check.py) | `post_session` | Detects circular edit patterns (session health). |

### Antigravity Hooks (`antigravity-hooks/`)

These hooks intercept actions in **Google Gemini CLI (Antigravity)** — specifically around the ATLAS-GATE plan protocol.

| Hook | Event | What it enforces |
|------|-------|-----------------|
| [`pre_mcp_tool_antigravity.py`](antigravity-hooks/pre_mcp_tool_antigravity.py) | `pre_mcp_tool_use` | Validates plan structure before `save_plan`/`lint_plan` MCP calls. Enforces 9 required keys, `APPROVED` status, no stub/ambiguous language. |
| [`pre_plan_auditor.py`](antigravity-hooks/pre_plan_auditor.py) | `pre_mcp_tool_use` | Scans `src/`, `lib/`, `include/` for technical debt before allowing new plans. Writes `/tmp/antigravity_debt.json`. |
| [`pre_write_plan_policy.py`](antigravity-hooks/pre_write_plan_policy.py) | `pre_mcp_tool_use` | Enforces JSON plan structure for `docs/plans/*.json`. Remediation gate: if debt exists, plan ID must contain `REMEDIATION`, `FIX`, or `REPAIR`. |
| [`pre_write_code_policy.py`](antigravity-hooks/pre_write_code_policy.py) | `pre_write_code` | Code quality enforcement for all Antigravity writes. AST checks (Python), stub/placeholder pattern detection. |

### Kill Switch Modes

The `pre_run_command_kill_switch.py` hook reads its mode from `/etc/windsurf/policy/executor_control.json`:

| Mode | Behavior |
|------|----------|
| `standard` | Blocks known-dangerous patterns (`rm -rf /`, `mkfs`, `dd if=`, `curl \| sh`, `eval`, `chmod -R 777`, shutdown/reboot). Allows safe commands. |
| `execution_only` | Blocks all direct shell execution. Forces agent to use MCP tools only. |
| `locked` | **Emergency mode.** Every shell command blocked. Use during incident response. |

Set via the VS Code extension kill switch pill, or by editing `executor_control.json` directly.

---

## 🔐 ATLAS-GATE MCP

[ATLAS-GATE-MCP](https://github.com/dylanmarriner/ATLAS-GATE-MCP) is the Node.js MCP (Model Context Protocol) server that provides the cryptographic enforcement backend. The Python hooks validate *at the agent layer*; ATLAS-GATE-MCP enforces *at the protocol layer*.

### What ATLAS-GATE-MCP provides

- **`begin_session`** — Start an authenticated session
- **`save_plan` / `lint_plan`** — Submit and validate signed ATLAS-GATE plans
- **`write_file`** — Plan-authorized file writes with path allowlist enforcement
- **`read_audit_log`** — Query the cryptographic audit log
- **`generate_maturity_report`** — Produce a technical debt and quality report
- **`verify_workspace_integrity`** — Check workspace against signed baseline

### Plan structure

Every AI action requires a plan with 10 required keys:

```json
{
  "role": "ANTIGRAVITY",
  "status": "APPROVED",
  "plan_metadata": { "plan_id": "...", "version": "...", "created_at": "...", "author": "...", "description": "..." },
  "scope_and_constraints": {},
  "phase_definitions": [{ "phase_id": "PHASE_1", "objective": "...", ... }],
  "path_allowlist": ["src/", "tests/"],
  "verification_gates": [],
  "forbidden_actions": [],
  "rollback_failure_policy": {},
  "atlas_gate_plan_signature": "..."
}
```

### Installation

```bash
git clone https://github.com/dylanmarriner/ATLAS-GATE-MCP.git /home/lin/Documents/ATLAS-GATE-MCP
cd /home/lin/Documents/ATLAS-GATE-MCP
npm install
```

Then either use the VS Code extension's **Install ATLAS-GATE MCP** button, or manually add to your IDE's MCP config:

```json
{
  "mcpServers": {
    "atlas-gate": {
      "command": "node",
      "args": ["/home/lin/Documents/ATLAS-GATE-MCP/bin/ATLAS-GATE-MCP-windsurf.js"]
    }
  }
}
```

**Windsurf:** `~/.codeium/windsurf/mcp_config.json`  
**Cursor:** `~/.cursor/mcp.json`

---

## 🖥️ VS Code Extension

The [ATLAS-GATE Extension](ATLAS-GATE-EXTENSION/) extension (works in VS Code, Windsurf, and Cursor) provides a sidebar UI with:

- **Hook toggles** — enable/disable any of the 9 hooks without editing JSON
- **Auto-deploy** — runs `deploy.sh` on startup when hook files change (SHA-256 staleness detection)
- **MCP install button** — one-click npm install + deploy + IDE config registration
- **Kill switch mode selector** — color-coded pill: 🟢 standard / 🟡 execution_only / 🔴 locked
- **MCP feature toggles** — Plan Enforcement, Audit Logging, Code Quality Policy, Debt Auditor
- **Sudo terminal fallback** — opens an interactive terminal instead of showing a cryptic error

See [ATLAS-GATE-EXTENSION/README.md](ATLAS-GATE-EXTENSION/README.md) for full documentation.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Developer IDE (Windsurf / Cursor / VS Code)                │
│                                                             │
│  ┌─────────────────┐     ┌─────────────────────────────┐   │
│  │  ATLAS-GATE     │     │  VS Code Extension          │   │
│  │  Control Panel  │────▶│  (sidebar toggle UI)        │   │
│  │  (sidebar)      │     └────────────┬────────────────┘   │
│  └─────────────────┘                  │                     │
└──────────────────────────────────────┼─────────────────────┘
                                        │ reads/writes
                ┌───────────────────────▼───────────────────┐
                │         windsurf-hooker (this repo)        │
                │                                            │
                │  windsurf/hooks.json  ─── active hooks     │
                │  antigravity/hooks.json                    │
                │  windsurf/policy/policy.json               │
                │  deploy.sh ──────────────────────────────  │
                └────────────────────┬───────────────────────┘
                                     │ sudo deploy
                ┌────────────────────▼───────────────────────┐
                │         System Paths (deployed)             │
                │                                             │
                │  /usr/local/share/windsurf-hooks/           │
                │  /usr/local/share/antigravity-hooks/        │
                │  /etc/windsurf/                             │
                │  /etc/antigravity/                          │
                │  ~/.codeium/windsurf/ (user-level)          │
                │  ~/.gemini/ (Antigravity/Gemini)            │
                └────────────────────┬───────────────────────┘
                                     │ hooks fire on AI actions
          ┌──────────────────────────▼──────────────────────────────┐
          │              AI Agent Layer                              │
          │                                                          │
          │  ┌─────────────────┐      ┌──────────────────────────┐  │
          │  │  Windsurf IDE   │      │  Antigravity (Gemini CLI) │  │
          │  │  (Codeium)      │      │                          │  │
          │  │  pre_* hooks ──▶│      │  pre_* hooks ────────────│  │
          │  │  post_* hooks ──│      │  (plan gate, debt audit) │  │
          │  └────────┬────────┘      └────────────┬─────────────┘  │
          └───────────┼─────────────────────────────┼───────────────┘
                      │                             │
                      └──────────────┬──────────────┘
                                     │ MCP protocol
                    ┌────────────────▼──────────────────┐
                    │      ATLAS-GATE-MCP                │
                    │      (Node.js MCP server)          │
                    │                                    │
                    │  save_plan, lint_plan              │
                    │  write_file (plan-authorized)      │
                    │  Cosign cryptographic signing      │
                    │  audit-log.jsonl                   │
                    └────────────────────────────────────┘
```

### Hook execution pipeline

```
User prompt
    │
    ▼
pre_user_prompt    ← classify intent, extract plan reference
    │
    ▼
pre_write_code     ← block stubs, unsafe patterns (pre_write_code_policy.py)
    │
    ▼
[code written]
    │
    ▼
post_write_code    ← verify syntax, quality, no mock/debug (post_write_verify.py)
    │
    ▼
pre_run_command    ← kill switch: block dangerous commands
    │
    ▼
pre_mcp_tool_use   ← ATLAS-GATE plan validation (for MCP actions)
```

### Deploy targets

`deploy.sh` deploys to 8 locations in one run:

| Target | What gets deployed |
|--------|-------------------|
| `/usr/local/share/windsurf-hooks/` | 4 active Windsurf Python hooks |
| `/root/.codeium/hooks/` | Mirror of above |
| `/etc/windsurf/` | Windsurf config: hooks.json, policy/, rules/, skills/, workflows/ |
| `/usr/local/share/antigravity-hooks/` | 4 Antigravity Python hooks |
| `/etc/antigravity/` | Antigravity config: hooks.json, policy/, rules/, skills/ |
| `~/.codeium/windsurf/` | User-level: hooks.json, skills/, workflows/, global_rules.md |
| `~/.gemini/antigravity/skills/` | Gemini global skill packages |
| `~/.gemini/GEMINI.md` | Gemini global rules (assembled from rules/*.md) |

---

## 📦 Deployment

### Prerequisites

| Requirement | Version |
|-------------|---------|
| Linux | Any distribution |
| Python | 3.8+ |
| Node.js | 18+ (for ATLAS-GATE-MCP) |
| sudo access | Required for deploy.sh |

### Method 1: init script (recommended for first-time setup)

```bash
./init
```

This installs git hooks (`post-checkout`, `post-merge`) and runs the first deployment. After this, every `git pull` automatically redeploys.

### Method 2: Direct deploy

```bash
sudo ./deploy.sh
```

Idempotent — safe to run multiple times. Creates timestamped backups before overwriting.

### Method 3: VS Code extension auto-deploy

Install the extension. It runs `deploy.sh` in the background on activation, with SHA-256 change detection to skip unnecessary redeploys.

### Rollback

Each deploy creates a timestamped backup:

```bash
# List backups
ls /etc/windsurf.backup.*

# Restore
sudo cp -r /etc/windsurf.backup.1704067200 /etc/windsurf
```

---

## 🛠️ Configuration

### `windsurf/policy/policy.json`

Controls prohibited patterns, blocked commands, and quality thresholds for Windsurf hooks.

### `windsurf/policy/executor_control.json`

Controls kill switch mode:

```json
{ "mode": "standard" }
```

Values: `standard`, `execution_only`, `locked`.

### `windsurf/hooks.json`

Declares which hooks are active for Windsurf. Edit directly or use the VS Code extension toggle.

### `antigravity/hooks.json`

Declares which hooks are active for Antigravity. Edit directly or use the VS Code extension toggle.

### `ATLAS-GATE-MCP/.atlas-gate/extension-config.json`

Written by the VS Code extension to control MCP feature flags:

```json
{
  "planEnforcement": true,
  "auditLogging": true,
  "killSwitchMode": "standard",
  "codeQualityPolicy": true,
  "debtAuditor": true
}
```

---

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Contributions welcome — hook improvements, new language support, extension features, docs.

```bash
git clone https://github.com/dylanmarriner/windsurf-hooker.git
cd windsurf-hooker
./init
git checkout -b feat/my-improvement
# make changes
# open PR against main
```

---

## 📄 Changelog

See [CHANGELOG.md](CHANGELOG.md).

---

## 💖 Sponsor

[![Sponsor on GitHub](https://img.shields.io/badge/Sponsor-%E2%9D%A4-pink?style=for-the-badge&logo=github-sponsors)](https://github.com/sponsors/dylanmarriner)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-ffdd00?style=for-the-badge&logo=buy-me-a-coffee&logoColor=black)](https://www.buymeacoffee.com/dylanmarriner)

---

## 📜 License

[MIT](LICENSE) © dylanmarriner

---

## 📚 Documentation Index

| Document | Purpose |
|----------|---------|
| [README.md](README.md) | This file — project overview and quick start |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System design, data flow, deploy targets |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Detailed deployment and configuration guide |
| [HOOK_QUICK_REFERENCE.md](HOOK_QUICK_REFERENCE.md) | Hook cheat sheet — what blocks what |
| [CHANGELOG.md](CHANGELOG.md) | Version history |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribution guide |
| [SECURITY.md](SECURITY.md) | Security policy and vulnerability disclosure |
| [ATLAS-GATE-EXTENSION/README.md](ATLAS-GATE-EXTENSION/README.md) | VS Code extension documentation |
| [ATLAS_GATE_INTEGRATION.md](ATLAS_GATE_INTEGRATION.md) | ATLAS-GATE-MCP integration deep-dive |

---

<div align="center">
<sub>Built for developers who want their AI agents to behave.</sub>
</div>
