# Architecture

**windsurf-hooker system design, data flow, and component reference**

---

## Philosophy

> *Antigravity decides. Windsurf executes. ATLAS enforces.*

The system separates three concerns:

1. **Antigravity (Google Gemini CLI)** — the reasoning agent that creates signed plans, makes decisions, and calls ATLAS-GATE-MCP tools
2. **Windsurf (Codeium Cascade)** — the execution agent that writes code, runs commands, and modifies files
3. **ATLAS-GATE** — the enforcement layer that intercepts every action at the hook boundary, validates it against policy, and either allows or blocks it

No agent is trusted by default. Every consequential action requires authorization.

---

## System Components

### 1. windsurf-hooks/ — Windsurf enforcement scripts

Python scripts that fire as lifecycle hooks inside the Windsurf IDE. Each script reads from stdin (the hook context JSON), applies policy, and exits 0 (allow) or 1 (block).

```
windsurf-hooks/
├── pre_user_prompt_gate.py          # Intent classification, plan extraction
├── pre_write_code_policy.py         # Code quality gate — 15 languages
├── pre_run_command_kill_switch.py   # Command execution gate (3 modes)
├── post_write_verify.py             # Post-write syntax + quality verification
├── post_refusal_audit.py            # Refusal event audit trail
├── pre_mcp_tool_use_atlas_gate.py   # MCP primary security boundary
├── pre_mcp_tool_use_allowlist.py    # MCP tool allowlist fallback
├── pre_run_command_blocklist.py     # Pattern-based command blocklist
├── pre_filesystem_write*.py         # File write safety + ATLAS validation
├── pre_write_completeness.py        # No TODOs/stubs in any write
├── pre_write_diff_quality.py        # Diff size quality gate
├── pre_write_code_escape_detection.py # Code escape/injection detection
├── post_write_coverage_enforcement.py # Test coverage hard-fail
├── post_write_observability.py      # Logging requirement enforcement
├── post_write_semantic_diff.py      # Intent/implementation match check
├── post_session_entropy_check.py    # Circular edit pattern detection
└── enforcer/                        # Standalone AST enforcement sub-package
    ├── ast_engine.py
    ├── semantic_engine.py
    ├── flow_engine.py
    └── patterns.py
```

### 2. antigravity-hooks/ — Antigravity enforcement scripts

Python scripts that fire as lifecycle hooks inside Google Gemini CLI. These specifically guard the ATLAS-GATE plan protocol — ensuring Antigravity can only create well-formed, complete, approved plans.

```
antigravity-hooks/
├── pre_mcp_tool_antigravity.py   # Plan structure validator (9 required keys)
├── pre_plan_auditor.py           # Technical debt scanner
├── pre_write_plan_policy.py      # Plan file JSON enforcement + remediation gate
└── pre_write_code_policy.py      # Code quality for Antigravity writes
```

### 3. windsurf/ — Windsurf IDE configuration

```
windsurf/
├── hooks.json                # Active hook registry
├── policy/
│   ├── policy.json           # Prohibited patterns, blocked commands, thresholds
│   ├── executor_control.json # Kill switch mode: standard/execution_only/locked
│   └── tool_whitelist.conf   # MCP tool allowlist
├── rules/                    # Global AI rules (assembled into global_rules.md)
│   ├── 00-kaiza-global-rules.md
│   ├── 00-production-or-nothing.md
│   ├── 05-defects-block-work.md
│   └── ...
├── skills/                   # Agent skill packages
│   ├── MANIFEST.json
│   ├── no-placeholders-production-code/
│   ├── test-engineering-suite/
│   ├── secure-by-default/
│   └── ...
├── global_workflows/         # Slash command workflow definitions
│   ├── implement-feature.md
│   ├── fix-bug.md
│   ├── release-candidate.md
│   └── ...
└── operator-discipline/      # Anti-patterns and failure mode docs
```

### 4. antigravity/ — Antigravity configuration

```
antigravity/
├── hooks.json               # Active Antigravity hook registry
├── PLAN_SCAFFOLD.json       # Template for all ATLAS-GATE plans (10 keys, 8 phase fields)
├── policy/
│   └── policy.json          # V4 policy: hard-block patterns, plan schema, maturity threshold
├── rules/                   # Antigravity global rules
├── skills/                  # Agent skill packages (synced with Windsurf)
│   ├── ai-persona-os-1.6.2/
│   ├── cognitive-memory-1.0.8/
│   └── ...
├── memory_template/         # Agent memory file templates
│   ├── AGENTS.md
│   ├── MEMORY.md
│   ├── SESSION-STATE.md
│   └── ...
└── global_workflows/        # Antigravity workflow definitions
```

### 5. ATLAS-GATE-MCP — Cryptographic enforcement server

A separate Node.js MCP server ([github.com/dylanmarriner/ATLAS-GATE-MCP](https://github.com/dylanmarriner/ATLAS-GATE-MCP)) that agents communicate with via the Model Context Protocol. Provides:

- `begin_session` — authenticate and start a session
- `save_plan` / `lint_plan` — submit and validate signed plans
- `write_file` — plan-authorized writes with path allowlist enforcement
- `read_audit_log` — query the cryptographic audit log (JSONL)
- `generate_maturity_report` — technical debt and quality assessment
- `verify_workspace_integrity` — workspace baseline verification
- Cosign / Sigstore cryptographic signing of all audit events

### 6. ATLAS-GATE-EXTENSION/ — Control panel UI

A VS Code extension (also works in Windsurf and Cursor) providing a sidebar panel to toggle hooks, manage kill switch mode, install ATLAS-GATE-MCP, and deploy the hook system. See [ATLAS-GATE-EXTENSION/README.md](ATLAS-GATE-EXTENSION/README.md).

### 7. imported-skills/ — Third-party skill packages

300+ third-party SKILL.md skill packages that `deploy.sh` integrates into both the Windsurf and Antigravity skill registries.

---

## Data Flow

### Windsurf IDE request lifecycle

```
User types a prompt
        │
        ▼
pre_user_prompt_gate.py
  • Detects mutation intent (regex keyword match)
  • Extracts plan reference (hash, alias, or path)
  • Emits ATLAS_PLAN_REQUESTED or ATLAS_MUTATION_NO_PLAN
  • Never blocks — annotation only
        │
        ▼ (if code write)
pre_write_code_policy.py
  • Loads prohibited_patterns from policy.json
  • Per-language stub detection (15 languages)
  • Logic removal guard (line count comparison)
  • Python AST: empty functions, swallowed exceptions
  • BLOCKS on violation (exit 1)
        │
        ▼ (code is written)
post_write_verify.py
  • Python syntax check via compile()
  • Brace/bracket balance check
  • Incomplete markers (TODO, FIXME, XXX, HACK)
  • Mock/stub patterns in test files → hard fail
  • Per-language unsafe API checks
  • BLOCKS on violation (exit 1)
        │
        ▼ (if shell command)
pre_run_command_kill_switch.py
  • Reads mode from executor_control.json
  • locked → block ALL commands
  • execution_only → block ALL direct commands
  • standard → pattern-based blocking
  • BLOCKS on violation (exit 1)
        │
        ▼ (if MCP tool call)
pre_mcp_tool_use_atlas_gate.py
  • Validates tool against ATLAS_GATE_OPS allowlist
  • Enforces MCP-only execution boundary
  • BLOCKS non-ATLAS tools (exit 1)
```

### Antigravity plan creation lifecycle

```
Antigravity calls save_plan or lint_plan
        │
        ▼
pre_plan_auditor.py
  • Scans src/, lib/, include/ for debt patterns
  • Writes /tmp/antigravity_debt.json if debt found
  • Does NOT block — redirects
        │
        ▼
pre_mcp_tool_antigravity.py
  • Validates 9 required plan keys
  • Enforces role == "ANTIGRAVITY", status == "APPROVED"
  • Checks all phase fields (8 required per phase)
  • Blocks stub/placeholder/ambiguous language in objectives
  • BLOCKS on violation (exit 1)
        │
        ▼ (if writing docs/plans/*.json)
pre_write_plan_policy.py
  • Full plan JSON structure validation
  • Remediation gate: if debt file exists, plan_id must contain
    REMEDIATION, FIX, or REPAIR
  • BLOCKS new feature plans when debt is outstanding
```

---

## deploy.sh — Deployment orchestration

The deployment script is the central orchestrator. It runs as root (via sudo) and deploys everything in one pass.

### Execution sequence

```
1. deploy_selected_windsurf_hooks
   → /usr/local/share/windsurf-hooks/ (4 active hooks)
   → /root/.codeium/hooks/ (mirror)

2. deploy_directory antigravity-hooks
   → /usr/local/share/antigravity-hooks/ (all 4 hooks)

3. deploy_directory windsurf
   → /etc/windsurf/ (full config tree)

4. deploy_directory antigravity
   → /etc/antigravity/ (full config tree)

5. integrate_skill_source_into_target (imported-skills → windsurf)
   → /etc/windsurf/skills/ (300+ third-party skills)

6. integrate_skill_source_into_target (imported-skills → antigravity)
   → /etc/antigravity/skills/

7. setup_user_environment
   → ~/.antigravity_memory/ (memory templates)
   → ~/self-improving/ (self-improvement templates)

8. integrate_antigravity_skills_into_windsurf
   → Copy unique Antigravity skills into Windsurf registry

9. integrate_windsurf_skills_into_antigravity
   → Mirror full Windsurf skill surface into Antigravity

10. deploy_gemini_global
    → ~/.gemini/antigravity/skills/ (Gemini-native skill path)
    → ~/.gemini/GEMINI.md (assembled from antigravity/rules/*.md)

11. deploy_windsurf_user
    → ~/.codeium/windsurf/hooks.json
    → ~/.codeium/windsurf/skills/ (user-level skills)
    → ~/.codeium/windsurf/windsurf/workflows/
    → ~/.codeium/windsurf/memories/global_rules.md (assembled from windsurf/rules/*.md)

12. merge_windsurf_manifest_with_antigravity
    → /etc/windsurf/skills/MANIFEST.json (unified skill index)

13. verify_deployment (all 7 targets)
14. verify_skill_counts (windsurf == antigravity)
15. verify_windsurf_manifest_paths (all entries resolve)
```

### Safety properties

- **Idempotent** — safe to run multiple times, same result
- **Atomic per destination** — clean wipe + fresh copy (no stale files)
- **Backed up** — each target backed up before overwrite
- **Verified** — each target verified after deploy
- **Root-only** — all system paths require root; user paths use `$SUDO_USER`

---

## Permission model

| Path | Permissions | Owner | Why |
|------|------------|-------|-----|
| System dirs | `755` | root:root | World-readable, root-writable |
| Config files | `644` | root:root | World-readable (Windsurf reads as varied users) |
| Python hooks | `755` | root:root | Executable by all, modifiable by root only |
| User dirs | `755` | $USER | User-owned for user-level config |
| Memory files | `644` | $USER | User-readable/writable |

---

## VS Code Extension architecture

```
ATLAS-GATE-EXTENSION/src/
├── extension.ts       # Activation: registers commands, fires auto-deploy
├── deployer.ts        # deploy.sh runner, SHA-256 staleness, sudo terminal fallback
├── hooksManager.ts    # ALL_HOOKS canonical list, hooks.json read/write
├── mcpManager.ts      # extension-config.json I/O, MCP install orchestration
└── panelProvider.ts   # Sidebar webview — all HTML/CSS/JS inline
```

### Auto-deploy on activation

```
activate()
  └─ setImmediate → deployHooks(force=false)
        ├─ SHA-256 hash of .py file mtimes (windsurf-hooks/ + antigravity-hooks/)
        ├─ compare with ExtensionContext.globalState hash
        ├─ if unchanged AND < 24h → skip (silent)
        └─ else → sudo deploy.sh
              ├─ success    → update globalState, show notification
              ├─ sudo error → open ATLAS-GATE Deploy terminal (pre-filled command)
              └─ other err  → log to output channel (silent, no popup)
```

---

## Security model

| Threat | Mitigation |
|--------|-----------|
| AI writes stubs/incomplete code | `pre_write_code_policy.py` — hard block |
| AI executes dangerous shell commands | `pre_run_command_kill_switch.py` — mode-based gate |
| AI modifies enforcement files | `pre_filesystem_write_enforcement_protection.py` — hard block |
| AI creates new feature plans while debt exists | `pre_write_plan_policy.py` remediation gate |
| Unauthenticated MCP tool calls | `pre_mcp_tool_use_atlas_gate.py` — allowlist-only |
| Unsigned plans | ATLAS-GATE-MCP Cosign verification |
| Tampered audit log | Cryptographic chaining in audit-log.jsonl |
| Plan modification during execution | SHA-256 plan hash locked at session start |
| Non-root hook modification | All system hooks owned root:root, perms 755 |

---

## Related documents

| Document | Content |
|----------|---------|
| [README.md](README.md) | Project overview and quick start |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Step-by-step deployment guide |
| [HOOK_QUICK_REFERENCE.md](HOOK_QUICK_REFERENCE.md) | Hook cheat sheet |
| [ATLAS_GATE_INTEGRATION.md](ATLAS_GATE_INTEGRATION.md) | ATLAS-GATE-MCP deep-dive |
| [SECURITY.md](SECURITY.md) | Security policy |
| [ATLAS-GATE-EXTENSION/README.md](ATLAS-GATE-EXTENSION/README.md) | Extension documentation |
