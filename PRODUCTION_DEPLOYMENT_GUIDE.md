# Production Deployment Guide - ATLAS-GATE-MCP Enforcement

**Status: ✅ PRODUCTION READY**

---

## Quick Start

```bash
# 1. Test deployment (no changes made)
sudo bash PRODUCTION_DEPLOY.sh --dry-run

# 2. Verify deployment (checks existing system)
sudo bash PRODUCTION_DEPLOY.sh --verify-only

# 3. Deploy to production
sudo bash PRODUCTION_DEPLOY.sh
```

---

## Deployment Script Features

### ✅ Safety Features

- **Pre-deployment validation** - Checks all sources before deployment
- **Automatic backups** - Creates timestamped backups before changes
- **Dry-run mode** - Test deployment without making changes
- **Verify-only mode** - Check existing deployment
- **Rollback capability** - Automatic rollback on failure
- **Comprehensive logging** - Full deployment log in `/var/log/`
- **Post-deployment tests** - Verifies all enforcement is active

### ✅ What Gets Deployed

1. **Hook Files** (40 hooks)
   - Source: `windsurf-hooks/*.py`
   - Destination: `/usr/local/share/windsurf-hooks/`
   - Permissions: 755 (executable)

2. **Policy Configuration**
   - Source: `windsurf/policy/policy.json`
   - Destination: `/etc/windsurf/policy/policy.json`
   - Profile: `execution_only` (enforcement active)

3. **Hook Registry**
   - Source: `windsurf/hooks.json`
   - Destination: `/etc/windsurf/hooks.json`
   - Registers all 30 hooks with execution order

---

## Deployment Modes

### 1. Dry-Run Mode (Safest)
```bash
sudo bash PRODUCTION_DEPLOY.sh --dry-run
```

**What happens:**
- ✓ Validates all source files
- ✓ Checks JSON syntax
- ✓ Verifies Python compilation
- ✓ Shows what would be deployed
- ✗ Makes NO changes to system

**Use when:** Testing before production deployment

### 2. Verify-Only Mode (Safe)
```bash
sudo bash PRODUCTION_DEPLOY.sh --verify-only
```

**What happens:**
- ✓ Checks existing deployment
- ✓ Verifies hook files
- ✓ Tests hook functionality
- ✓ Confirms permissions and ownership
- ✗ Makes NO changes
- ✗ Does NOT backup

**Use when:** Checking current system state

### 3. Full Production Deployment
```bash
sudo bash PRODUCTION_DEPLOY.sh
```

**What happens:**
- ✓ Pre-deployment validation
- ✓ Creates backups (in `/var/backups/`)
- ✓ Deploys all hooks
- ✓ Deploys policy (execution_only mode)
- ✓ Deploys hook registry
- ✓ Runs post-deployment tests
- ✓ Generates deployment log

**Use when:** Ready for production enforcement

---

## Step-by-Step Deployment

### Prerequisites

```bash
# 1. Ensure root access
sudo whoami
# Output should be: root

# 2. Verify source files exist
ls -la /home/kubuntux/Documents/windsurf-hooker/windsurf-hooks/
ls -la /home/kubuntux/Documents/windsurf-hooker/windsurf/policy/policy.json
ls -la /home/kubuntux/Documents/windsurf-hooker/windsurf/hooks.json

# 3. Test dry-run first
sudo bash /home/kubuntux/Documents/windsurf-hooker/PRODUCTION_DEPLOY.sh --dry-run
```

### Production Deployment

```bash
cd /home/kubuntux/Documents/windsurf-hooker

# 1. Final dry-run verification
sudo bash PRODUCTION_DEPLOY.sh --dry-run

# 2. Deploy to production
sudo bash PRODUCTION_DEPLOY.sh

# 3. Verify deployment
sudo bash PRODUCTION_DEPLOY.sh --verify-only

# 4. Test enforcement is active
echo '{"tool_info": {"tool_name": "exec", "arguments": {}}}' | \
  python3 /usr/local/share/windsurf-hooks/pre_mcp_tool_use_atlas_gate.py
# Expected: Exit code 2 (blocked)
```

---

## Deployment Verification

### Check Deployment Success

```bash
# View deployment log
sudo cat /var/log/windsurf-deployment-*.log

# Check hook files deployed
ls -la /usr/local/share/windsurf-hooks/ | grep -E "\.py$" | wc -l
# Expected: 40+ hooks

# Check policy is active
sudo cat /etc/windsurf/policy/policy.json | grep execution_profile
# Expected: "execution_profile": "execution_only"

# Check permissions
sudo stat /usr/local/share/windsurf-hooks/
# Expected: Access: (0755/drwxr-xr-x), Uid: (    0/    root), Gid: (    0/    root)
```

### Test Enforcement Active

```bash
# Test 1: Non-canonical tool blocked
echo '{"tool_info": {"tool_name": "exec_command", "arguments": {}}}' | \
  python3 /usr/local/share/windsurf-hooks/pre_mcp_tool_use_atlas_gate.py
# Expected: exit 2

# Test 2: Canonical tool allowed
echo '{"tool_info": {"tool_name": "read_file", "arguments": {"path": "test.md"}}}' | \
  python3 /usr/local/share/windsurf-hooks/pre_mcp_tool_use_atlas_gate.py
# Expected: exit 0

# Test 3: Escape patterns blocked
echo '{"tool_info": {"edits": [{"path": "test.py", "new_string": "import subprocess"}]}}' | \
  python3 /usr/local/share/windsurf-hooks/pre_write_code_escape_detection.py
# Expected: exit 2

# Test 4: Commands blocked
echo '{"tool_info": {"command": "bash"}}' | \
  python3 /usr/local/share/windsurf-hooks/pre_run_command_kill_switch.py
# Expected: exit 2
```

---

## Rollback Procedure

### Automatic Rollback

If deployment fails, the script automatically rolls back:
1. Stops deployment on first error
2. Restores hooks from backup
3. Restores policy from backup
4. Restores hooks registry from backup

### Manual Rollback

```bash
# Find backup directory
ls -la /var/backups/windsurf-enforcement-*/

# Restore from backup (example timestamp)
BACKUP_DIR="/var/backups/windsurf-enforcement-20260312_200032"

sudo cp -r "$BACKUP_DIR/windsurf-hooks.backup" /usr/local/share/windsurf-hooks
sudo cp "$BACKUP_DIR/policy.json.backup" /etc/windsurf/policy/policy.json
sudo cp "$BACKUP_DIR/hooks.json.backup" /etc/windsurf/hooks.json

# Verify rollback
sudo bash PRODUCTION_DEPLOY.sh --verify-only
```

---

## Post-Deployment Configuration

### Restart Services

After deployment, Windsurf will load the new policy on next startup:

```bash
# If Windsurf is running, restart it
# (This is application-specific - adjust for your environment)

# Monitor deployment log
sudo tail -f /var/log/windsurf-deployment-*.log
```

### Verify System Enforcement

Once deployed, the system will enforce:

| Item | Status |
|------|--------|
| **Tool Usage** | Only 19 ATLAS-GATE-MCP tools allowed |
| **Code Execution** | subprocess, exec, eval, socket blocked |
| **Direct Commands** | All shell commands blocked |
| **File Access** | Only through write_file tool |
| **Protected Paths** | /etc, .ssh, .aws, /root blocked |
| **Binary Files** | .exe, .dll, .so, .pyc, .jar blocked |

---

## Troubleshooting

### Deployment Fails

```bash
# 1. Check logs
sudo cat /var/log/windsurf-deployment-*.log

# 2. Run with dry-run to see issues
sudo bash PRODUCTION_DEPLOY.sh --dry-run

# 3. Verify sources
ls -la windsurf-hooks/ | wc -l
python3 -m json.tool windsurf/policy/policy.json
python3 -m json.tool windsurf/hooks.json
```

### Policy Not Active

```bash
# 1. Check policy was deployed
sudo cat /etc/windsurf/policy/policy.json | grep execution_profile

# 2. Verify permissions
sudo stat /etc/windsurf/policy/policy.json

# 3. Check if Windsurf needs restart
# (May need to restart Windsurf for it to reload policy)
```

### Hooks Not Executing

```bash
# 1. Check hooks exist
ls -la /usr/local/share/windsurf-hooks/*.py | wc -l

# 2. Check permissions
stat /usr/local/share/windsurf-hooks/pre_mcp_tool_use_atlas_gate.py
# Should be: (0755/-rwxr-xr-x)

# 3. Test hook directly
echo '{}' | python3 /usr/local/share/windsurf-hooks/pre_intent_classification.py
```

---

## Files Generated During Deployment

### Backups (in `/var/backups/`)
```
windsurf-enforcement-20260312_200032/
├── windsurf-hooks.backup/        ← Previous hooks
├── policy.json.backup            ← Previous policy
└── hooks.json.backup             ← Previous registry
```

### Logs (in `/var/log/`)
```
windsurf-deployment-20260312_200032.log  ← Full deployment log
```

---

## Deployment Checklist

- [ ] Run dry-run: `sudo bash PRODUCTION_DEPLOY.sh --dry-run`
- [ ] All validations pass
- [ ] Review pre-deployment log
- [ ] Run production deployment: `sudo bash PRODUCTION_DEPLOY.sh`
- [ ] All tests pass (4/4)
- [ ] Run verify-only: `sudo bash PRODUCTION_DEPLOY.sh --verify-only`
- [ ] All hooks deployed (40+ found)
- [ ] Policy is execution_only
- [ ] Test enforcement:
  - [ ] Non-canonical tool blocked
  - [ ] Canonical tool allowed
  - [ ] Escape patterns blocked
  - [ ] Commands blocked
- [ ] Backup location recorded: `/var/backups/windsurf-enforcement-*`

---

## Production Enforcement Summary

### What's Now Enforced

✅ **ATLAS-GATE-MCP Primary Gate**
- Only 19 canonical tools allowed
- All other tools blocked
- Exit code 2 on block

✅ **Escape Pattern Detection**
- subprocess, exec, eval blocked
- socket, ctypes, cffi blocked
- Exit code 2 on block

✅ **Command Kill Switch**
- All direct shell commands blocked
- bash, sh, python3, npm blocked
- Exit code 2 on block

✅ **Filesystem Boundary**
- Protected paths blocked (/etc, .ssh, .aws)
- Binary files blocked (.exe, .dll, .so, .pyc)
- Exit code 2 on block

### Result

**Windsurf can ONLY write code through ATLAS-GATE-MCP tools with plan signatures.**

---

## Support

For issues or questions:
1. Check deployment log: `/var/log/windsurf-deployment-*.log`
2. Review documentation: `ENFORCEMENT_STATUS_FINAL.md`
3. Run verify-only: `sudo bash PRODUCTION_DEPLOY.sh --verify-only`
4. Check backup location for rollback
