# Deployment Guide

Detailed instructions for deploying and configuring windsurf-hooker.

---

## Overview

`deploy.sh` is the central orchestrator. It deploys hook scripts and configuration to 8 system paths in a single run. It requires `sudo` because several targets are in `/etc/` and `/usr/local/share/`.

For most users, the VS Code extension handles deployment automatically on activation. This guide covers the manual path for operators and CI/CD environments.

---

## Prerequisites

| Requirement | Details |
|-------------|---------|
| OS | Linux (any distribution) |
| Python | 3.8+ at `/usr/bin/python3` |
| bash | 4.0+ |
| sudo | Root access required |
| Node.js | 18+ (only for ATLAS-GATE-MCP) |
| Disk space | ~500MB (including skill packages and backups) |

---

## Method 1: init script (first-time setup, recommended)

```bash
git clone https://github.com/dylanmarriner/windsurf-hooker.git
cd windsurf-hooker
./init
```

`init` does three things:
1. Installs `post-checkout` and `post-merge` git hooks in `.git/hooks/`
2. Runs `sudo ./deploy.sh`
3. Verifies the deployment

After this, every `git pull` automatically redeploys by triggering the `post-merge` hook.

---

## Method 2: Direct deployment

```bash
sudo ./deploy.sh
```

Safe to run multiple times — idempotent, creates timestamped backups before overwriting.

### What gets deployed

| Source | Target | Contents |
|--------|--------|---------|
| `windsurf-hooks/` (4 active) | `/usr/local/share/windsurf-hooks/` | Active Windsurf Python hooks |
| `windsurf-hooks/` (4 active) | `/root/.codeium/hooks/` | Mirror |
| `antigravity-hooks/` | `/usr/local/share/antigravity-hooks/` | All Antigravity Python hooks |
| `windsurf/` | `/etc/windsurf/` | Windsurf config tree |
| `antigravity/` | `/etc/antigravity/` | Antigravity config tree |
| `imported-skills/` + both config trees | `/etc/windsurf/skills/` | 300+ skill packages |
| `imported-skills/` + both config trees | `/etc/antigravity/skills/` | Same skill packages |
| `antigravity/rules/*.md` → assembled | `~/.gemini/GEMINI.md` | Gemini global rules |
| `/etc/antigravity/skills/` | `~/.gemini/antigravity/skills/` | Gemini global skills |
| `/etc/windsurf/hooks.json` | `~/.codeium/windsurf/hooks.json` | Windsurf user hooks |
| `windsurf/rules/*.md` → assembled | `~/.codeium/windsurf/memories/global_rules.md` | Windsurf user rules |
| `/etc/windsurf/skills/` | `~/.codeium/windsurf/skills/` | Windsurf user skills |

### Active Windsurf hooks (deployed by default)

Only these 4 hooks are deployed by default. All others exist in the repo but are not active until you toggle them on via the VS Code extension or manually edit `windsurf/hooks.json`.

1. `pre_user_prompt_gate.py`
2. `pre_write_code_policy.py`
3. `pre_run_command_kill_switch.py`
4. `post_write_verify.py`

---

## Method 3: VS Code extension auto-deploy

Install the ATLAS-GATE Extension extension. On activation it:

1. Computes a SHA-256 hash of all `.py` file modification times in `windsurf-hooks/` and `antigravity-hooks/`
2. Compares against the stored hash in `ExtensionContext.globalState`
3. If changed (or > 24h since last deploy): runs `sudo deploy.sh`
4. If `sudo` needs a password: opens a named terminal (`ATLAS-GATE Deploy`) with the command pre-filled

---

## Verification

```bash
# Check Windsurf system hooks
ls -la /usr/local/share/windsurf-hooks/
ls -la /root/.codeium/hooks/

# Check Windsurf config
ls -la /etc/windsurf/
cat /etc/windsurf/hooks.json

# Check Antigravity hooks
ls -la /usr/local/share/antigravity-hooks/
ls -la /etc/antigravity/

# Check user-level Windsurf config
ls -la ~/.codeium/windsurf/

# Check Gemini global paths
ls -la ~/.gemini/
cat ~/.gemini/GEMINI.md | head -20
```

---

## Configuration

### hooks.json (active hook registry)

`windsurf/hooks.json` declares which Python scripts run for each lifecycle event. Edit directly or use the VS Code extension toggle.

```json
{
  "hooks": {
    "pre_user_prompt": [
      { "command": "python3 /usr/local/share/windsurf-hooks/pre_user_prompt_gate.py", "show_output": true, "phase": "prompt_gate" }
    ],
    "pre_write_code": [
      { "command": "python3 /usr/local/share/windsurf-hooks/pre_write_code_policy.py", "show_output": true, "phase": "write_policy" }
    ],
    "post_write_code": [
      { "command": "python3 /usr/local/share/windsurf-hooks/post_write_verify.py", "show_output": true, "phase": "post_write_verification" }
    ],
    "pre_run_command": [
      { "command": "python3 /usr/local/share/windsurf-hooks/pre_run_command_kill_switch.py", "show_output": true, "phase": "kill_switch" }
    ]
  }
}
```

After editing `windsurf/hooks.json`, redeploy to push the change to `/etc/windsurf/hooks.json` and `~/.codeium/windsurf/hooks.json`.

### Kill switch mode

Edit `/etc/windsurf/policy/executor_control.json` (or use the VS Code extension):

```json
{ "mode": "standard" }
```

Valid values: `standard`, `execution_only`, `locked`

No redeploy needed — the hook reads this file at runtime.

### Policy patterns

Edit `windsurf/policy/policy.json` to add prohibited patterns, blocked commands, or adjust thresholds. Redeploy to activate.

---

## Rollback

Each deployment creates a timestamped backup of the previous version:

```bash
# List available backups
ls /etc/windsurf.backup.*
ls /usr/local/share/windsurf-hooks.backup.*

# Restore a specific backup
sudo cp -r /etc/windsurf.backup.1704067200 /etc/windsurf
```

Backups accumulate indefinitely. Clean up with:

```bash
# Remove backups older than 30 days
find /etc -maxdepth 1 -name 'windsurf.backup.*' -mtime +30 -exec rm -rf {} \;
find /usr/local/share -maxdepth 1 -name 'windsurf-hooks.backup.*' -mtime +30 -exec rm -rf {} \;
```

---

## Customizing deployment paths

Edit the path variables at the top of `deploy.sh`:

```bash
WINDSURF_HOOKS_DEST1="/usr/local/share/windsurf-hooks"
WINDSURF_HOOKS_DEST2="/root/.codeium/hooks"
WINDSURF_DEST="/etc/windsurf"
ANTIGRAVITY_HOOKS_DEST="/usr/local/share/antigravity-hooks"
ANTIGRAVITY_DEST="/etc/antigravity"
```

Also update the `command` paths in `windsurf/hooks.json` and `antigravity/hooks.json` to match.

---

## CI/CD integration

Example GitHub Actions step:

```yaml
- name: Deploy windsurf-hooker
  run: sudo ./deploy.sh
  working-directory: /home/runner/work/windsurf-hooker
```

For non-interactive sudo in CI, configure passwordless sudo for the deploy user:

```
# /etc/sudoers.d/ci-windsurf
ci-user ALL=(ALL) NOPASSWD: /path/to/windsurf-hooker/deploy.sh
```

---

## Troubleshooting

### "This script must be run as root"

```bash
sudo ./deploy.sh   # not just ./deploy.sh
```

### "Source directory not found"

```bash
git status         # verify repo is complete
git submodule update --init --recursive
```

### Hooks not firing in Windsurf

1. Verify `/etc/windsurf/hooks.json` exists and has the hooks registered
2. Verify `~/.codeium/windsurf/hooks.json` matches
3. Restart Windsurf IDE
4. Check hook file is executable: `ls -la /usr/local/share/windsurf-hooks/`

### Skills not appearing in Windsurf

1. Check `~/.codeium/windsurf/skills/` is populated
2. Check `/etc/windsurf/skills/MANIFEST.json` lists the skill
3. Restart Windsurf — skill discovery happens at startup
