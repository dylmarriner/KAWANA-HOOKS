# Security Policy

---

## Supported Versions

| Version | Supported |
|---------|-----------|
| 6.x | ✅ Active |
| 5.x | ✅ Security patches only |
| < 5.0 | ❌ End of life |

---

## Reporting a Vulnerability

**Do NOT** open a public GitHub issue for security vulnerabilities.

Open a [GitHub Security Advisory](https://github.com/dylanmarriner/windsurf-hooker/security/advisories/new) (private, only visible to maintainers).

**Include:**

1. Type of vulnerability (RCE, hook bypass, path traversal, privilege escalation, etc.)
2. Affected component (`deploy.sh`, specific hook script, extension, ATLAS-GATE-MCP, etc.)
3. Affected versions
4. Steps to reproduce
5. Impact assessment — what can an attacker do, who is affected
6. Suggested fix (if you have one)

**Response timeline:**

| Severity | Acknowledgement | Fix Target | Public Disclosure |
|----------|----------------|------------|-------------------|
| Critical | 24h | 48–72h | 30 days after patch |
| High | 48h | 1 week | 30 days after patch |
| Medium | 1 week | 2 weeks | 30 days after patch |
| Low | 2 weeks | 1 month | 30 days after patch |

---

## Security Architecture

### Defense layers

```
Layer 1: VS Code Extension
  → SHA-256 hash detection prevents stale/tampered hooks from deploying

Layer 2: deploy.sh
  → Root-only execution (check_root())
  → All files owned root:root after deployment
  → Timestamped backups before every overwrite
  → Verification after every deployment

Layer 3: Hook scripts (runtime)
  → pre_filesystem_write_enforcement_protection.py
    blocks any write to /usr/local/share/windsurf-hooks or /etc/windsurf
    (AI cannot modify its own enforcement system)
  → pre_write_code_policy.py
    blocks stub/placeholder/incomplete code across 15 languages
  → pre_run_command_kill_switch.py
    blocks dangerous shell commands at the OS level
  → pre_mcp_tool_use_atlas_gate.py
    enforces MCP-only execution boundary

Layer 4: ATLAS-GATE-MCP (protocol layer)
  → Plan-based authorization for all writes
  → Cosign cryptographic signing of audit events
  → Path allowlist enforcement
  → Immutable audit-log.jsonl
```

### Hook bypass threat model

| Attack vector | Mitigation |
|---------------|-----------|
| AI modifies hook scripts directly | `pre_filesystem_write_enforcement_protection.py` — hard blocks writes to enforcement paths |
| AI disables hooks by editing hooks.json | Only root can write `/etc/windsurf/hooks.json`; user-level hooks.json owned by user (extension manages it) |
| AI uses a non-MCP execution path | `pre_mcp_tool_use_atlas_gate.py` + `execution_only` kill switch mode |
| AI wraps dangerous commands | `pre_run_command_kill_switch.py` pattern matching on the full command string |
| AI writes to system paths via MCP | ATLAS-GATE-MCP path allowlist enforcement |
| Tampered ATLAS-GATE audit log | Cryptographic chaining in audit-log.jsonl (Cosign/Sigstore) |
| Plan modification mid-session | SHA-256 plan hash locked at `begin_session`, checked on every tool call |
| Unsigned/self-signed plans | `pre_mcp_tool_antigravity.py` validates `atlas_gate_plan_signature` |

### Known limitations

1. **sudo is required** — `deploy.sh` must run as root. This is intentional and unavoidable for writing to `/etc/` and `/usr/local/share/`. Ensure sudo access is audited (`/var/log/auth.log`).

2. **User-level hooks.json is user-writable** — `~/.codeium/windsurf/hooks.json` is owned by the user. The system-level `/etc/windsurf/hooks.json` is root-owned. Windsurf reads both; user-level takes precedence. This is a Windsurf design constraint, not a windsurf-hooker issue.

3. **Python interpreter trust** — Hook scripts run as the Python3 interpreter binary. If the Python3 binary itself is compromised, hooks can be bypassed. This is outside the threat model.

4. **No Windows/macOS support** — The entire system is Linux-only. Hooks and deploy.sh use Linux-specific paths and permissions.

---

## Security Practices

### In this repository

- All hook scripts are root-owned with `755` permissions after deployment
- Private keys in `.atlas-gate/.cosign-keys/` are git-ignored
- No credentials, API keys, or passwords are stored in the repository
- Branch protection requires PR review before merge to main

### For production deployments

1. **Restrict sudo** — use `/etc/sudoers.d/windsurf-deployer` to limit which users can run `deploy.sh`
2. **Monitor audit log** — watch `audit-log.jsonl` for unexpected entries
3. **Enable kill switch in locked mode** during incident response
4. **File integrity monitoring** — use `aide` or `tripwire` on `/etc/windsurf/` and `/usr/local/share/windsurf-hooks/`
5. **Backup retention** — old backups accumulate in parent directories; add a cron job to remove backups older than 30 days

---

## Dependency Security

| Component | Dependencies | Risk |
|-----------|-------------|------|
| Hook scripts | Python stdlib only (no third-party packages) | Minimal |
| deploy.sh | GNU coreutils, bash 4.0+ | Minimal |
| VS Code extension | @types/vscode, typescript (devDependencies only) | Minimal |
| ATLAS-GATE-MCP | See its own package.json | See ATLAS-GATE-MCP/SECURITY.md |

---

## Security Advisories

No security advisories have been issued for this project.

Subscribe to future advisories by watching this repository (Releases only).
