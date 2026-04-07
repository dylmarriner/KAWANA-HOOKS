# Changelog

All notable changes to windsurf-hooker are documented here.

This project follows [Semantic Versioning](https://semver.org/) and [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [6.0.0] — 2026-04-06

### Added

#### VS Code Extension
- `vscode-extension/` — Full sidebar control panel for VS Code, Windsurf, and Cursor
  - Toggle switches for all 9 hooks (5 Windsurf, 4 Antigravity) without editing JSON
  - Auto-deploy on activation: SHA-256 mtime hash detects changed hook files, runs `deploy.sh` in background
  - Sudo terminal fallback: opens `ATLAS-GATE Deploy` terminal instead of cryptic error messages
  - ATLAS-GATE MCP install button: npm install → deploy → IDE config registration in one click
  - Kill switch mode pill: color-coded cycling (🟢 standard / 🟡 execution_only / 🔴 locked)
  - MCP feature toggles: Plan Enforcement, Audit Logging, Code Quality Policy, Debt Auditor
  - Deploy Hooks button and Refresh button in footer
  - `ATLAS-GATE: Deploy Hooks Now` command palette command
  - Full dark/light mode via VS Code CSS variables

#### GitHub documentation
- `.github/FUNDING.yml` — GitHub Sponsors + Buy Me a Coffee sponsor button
- Completely rewrote `README.md` — accurate, current, reflects full system including extension and ATLAS-GATE-MCP
- Completely rewrote `ARCHITECTURE.md` — full data flow diagrams, deploy sequence, security model
- Completely rewrote `CHANGELOG.md` — this file
- Completely rewrote `CONTRIBUTING.md` — removed placeholder links/emails, accurate instructions
- Completely rewrote `SECURITY.md` — removed placeholder contacts, accurate threat model
- Added `vscode-extension/README.md` — full extension documentation
- Added `vscode-extension/CHANGELOG.md` — extension release history
- Added `vscode-extension/CONTRIBUTING.md` — extension contribution guide

---

## [5.0.0] — 2026-03-05

### Added

#### Antigravity (Google Gemini CLI) integration
- `antigravity-hooks/` — Full Antigravity hook suite
  - `pre_mcp_tool_antigravity.py` — Plan structure validator: enforces 9 required keys, `APPROVED` status, no stub/ambiguous language in objectives
  - `pre_plan_auditor.py` — Technical debt scanner: scans `src/`, `lib/`, `include/` before allowing new plans
  - `pre_write_plan_policy.py` — Plan file enforcer with remediation gate (blocks new feature plans when debt exists)
  - `pre_write_code_policy.py` — Code quality enforcement for Antigravity writes
- `antigravity/` — Full Antigravity configuration tree
  - `hooks.json`, `PLAN_SCAFFOLD.json`, `policy/policy.json`, `rules/`, `skills/`, `memory_template/`

#### V5 plan protocol
- JSON-only plan format with 10 required top-level keys and 8 required fields per phase
- SHA-256 plan hash seeded and locked at session start (`pre_plan_immutability_enforcement.py`)
- Cosign / Sigstore cryptographic plan signatures

#### 15-language enforcement
- `pre_write_code_policy.py` upgraded to enforce across Python, JS, TS, Java, Kotlin, C#, Go, Rust, C, C++, PHP, Ruby, Swift, R, MATLAB
- Per-language unsafe API blocking: `eval`, `innerHTML`, `shell=True`, `mem::transmute`, `gets()`, `unsafe {}`, `panic!`, etc.

#### Enterprise governance hooks
- `pre_session_state_enforcement.py` — session state machine (INIT → ACTIVE → CLOSED)
- `post_session_entropy_check.py` — circular edit pattern detection
- `pre_filesystem_write_enforcement_protection.py` — prevents AI from modifying its own enforcement system
- `pre_no_reasoning_in_executor.py` — blocks "reasoning artifacts" in executor tool calls

#### deploy.sh skill sync
- Imported 300+ third-party skills from `imported-skills/` into both Windsurf and Antigravity registries
- Bidirectional skill sync between `/etc/windsurf/skills/` and `/etc/antigravity/skills/`
- `deploy_gemini_global()` — deploys to `~/.gemini/antigravity/skills/` and assembles `~/.gemini/GEMINI.md`
- `deploy_windsurf_user()` — deploys to `~/.codeium/windsurf/` user-level config
- Unified `MANIFEST.json` merging Windsurf + Antigravity skill surface

### Changed

- **Breaking:** Plans now require valid JSON with `atlas_gate_plan_signature` field
- `deploy.sh` now deploys 8 targets (was 3) — added Antigravity, Gemini global, Windsurf user-level
- `hooks.json` split into `windsurf/hooks.json` and `antigravity/hooks.json`

---

## [2.0.0] — 2025-02-01

### Added

- Automatic git hook installation (`./init` script)
  - Installs `post-checkout` and `post-merge` git hooks
  - Runs initial deployment on setup
- `pre_intent_classification.py` — prompt intent classification with confidence scoring
- `pre_plan_resolution.py` — dynamic PLAN.md discovery and scope extraction
- `pre_write_diff_quality.py` — diff size quality gate
- `post_write_semantic_diff.py` — intent/implementation match checking
- `post_write_observability.py` — logging requirement enforcement
- Comprehensive documentation (ARCHITECTURE.md, CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md)

### Changed

- Major refactor of `deploy.sh` for clarity, better error handling, idempotent design
- Permissions moved to `755` for dirs, `644` for files (was inconsistent)
- Root-relative path detection (works from any directory via `git rev-parse`)

---

## [1.0.0] — 2024-12-15

### Added

- Initial release
- `deploy.sh` — deploys `windsurf-hooks/` and `windsurf/` config to 3 system locations
- `windsurf-hooks/pre_write_code_policy.py` — basic code quality enforcement
- `windsurf-hooks/post_write_verify.py` — post-write verification
- `windsurf/hooks.json` — hook registry
- `windsurf/policy/policy.json` — policy configuration
- Timestamped backup system

---

## Migration Notes

### Upgrading from 5.x to 6.0.0

New in 6.0.0:
- VS Code extension in `vscode-extension/` — install for sidebar UI
- `.github/FUNDING.yml` — GitHub sponsor button enabled

No breaking changes to hook scripts or deployment. All existing hook configs remain valid.

### Upgrading from 2.x to 5.0.0

1. Antigravity hooks now require their own `antigravity/hooks.json` (auto-created by deploy.sh)
2. Plans must use the V5 JSON format with `atlas_gate_plan_signature`
3. `deploy.sh` now requires Antigravity to be configured (`antigravity/` directory must exist)
4. Run `./init` or `sudo ./deploy.sh` to redeploy with new targets

### Upgrading from 1.x to 2.0.0

Run `./init` once to install git hooks. No breaking changes to deployment destinations.
