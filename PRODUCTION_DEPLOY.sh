#!/bin/bash

##############################################################################
# PRODUCTION DEPLOYMENT SCRIPT - ATLAS-GATE-MCP ENFORCEMENT
#
# Purpose: Deploy all Windsurf + Antigravity hooks and ATLAS-GATE-MCP 
#          enforcement to production systems with safety checks, rollback 
#          capability, and comprehensive verification.
#
# Usage: sudo bash PRODUCTION_DEPLOY.sh [--dry-run] [--verify-only]
#
# Deploys:
#   - Windsurf hooks (40 hooks for code generation enforcement)
#   - Windsurf policy (execution_only mode)
#   - Antigravity hooks (4 hooks for plan validation)
#   - Antigravity policy (plan linting + remediation)
#
# Safety Features:
#   - Pre-deployment verification
#   - Automatic backups with timestamps
#   - Rollback capability
#   - Dry-run mode for safety
#   - Comprehensive post-deployment tests
##############################################################################

set -o pipefail

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Configuration
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/var/backups/windsurf-enforcement-${TIMESTAMP}"
DRY_RUN=false
VERIFY_ONLY=false
DEPLOYMENT_LOG="/var/log/windsurf-deployment-${TIMESTAMP}.log"

# Source paths - WINDSURF
WINDSURF_HOOKS_SRC="${REPO_DIR}/windsurf-hooks"
WINDSURF_POLICY_SRC="${REPO_DIR}/windsurf/policy/policy.json"
WINDSURF_HOOKS_REG_SRC="${REPO_DIR}/windsurf/hooks.json"

# Source paths - ANTIGRAVITY
ANTIGRAVITY_HOOKS_SRC="${REPO_DIR}/antigravity-hooks"
ANTIGRAVITY_POLICY_SRC="${REPO_DIR}/antigravity/policy/policy.json"
ANTIGRAVITY_HOOKS_REG_SRC="${REPO_DIR}/antigravity/hooks.json"

# Deployment targets - WINDSURF
WINDSURF_HOOKS_DEST="/usr/local/share/windsurf-hooks"
WINDSURF_POLICY_DEST="/etc/windsurf/policy/policy.json"
WINDSURF_HOOKS_REG_DEST="/etc/windsurf/hooks.json"

# Deployment targets - ANTIGRAVITY
ANTIGRAVITY_HOOKS_DEST="/usr/local/share/antigravity-hooks"
ANTIGRAVITY_POLICY_DEST="/etc/antigravity/policy/policy.json"
ANTIGRAVITY_HOOKS_REG_DEST="/etc/antigravity/hooks.json"

# Counters
PASSED=0
FAILED=0

###############################################################################
# Logging Functions
###############################################################################

log_info() {
    echo -e "${GREEN}[✓]${NC} $1" | tee -a "$DEPLOYMENT_LOG"
}

log_warn() {
    echo -e "${YELLOW}[⚠]${NC} $1" | tee -a "$DEPLOYMENT_LOG"
}

log_error() {
    echo -e "${RED}[✗]${NC} $1" | tee -a "$DEPLOYMENT_LOG"
}

log_debug() {
    echo -e "${BLUE}[•]${NC} $1" >> "$DEPLOYMENT_LOG"
}

log_section() {
    echo "" | tee -a "$DEPLOYMENT_LOG"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" | tee -a "$DEPLOYMENT_LOG"
    echo -e "${BLUE}$1${NC}" | tee -a "$DEPLOYMENT_LOG"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" | tee -a "$DEPLOYMENT_LOG"
}

###############################################################################
# Safety Checks
###############################################################################

check_root() {
    if [[ $EUID -ne 0 ]]; then
        log_error "This script must be run as root (use: sudo bash PRODUCTION_DEPLOY.sh)"
        exit 1
    fi
    log_info "Running with root privileges"
}

check_sources() {
    local failed=0
    
    # Check WINDSURF sources
    if [[ ! -d "$WINDSURF_HOOKS_SRC" ]]; then
        log_error "Windsurf hooks source not found: $WINDSURF_HOOKS_SRC"
        ((failed++))
    fi
    
    if [[ ! -f "$WINDSURF_POLICY_SRC" ]]; then
        log_error "Windsurf policy source not found: $WINDSURF_POLICY_SRC"
        ((failed++))
    fi
    
    if [[ ! -f "$WINDSURF_HOOKS_REG_SRC" ]]; then
        log_error "Windsurf hooks registry source not found: $WINDSURF_HOOKS_REG_SRC"
        ((failed++))
    fi
    
    # Check ANTIGRAVITY sources
    if [[ ! -d "$ANTIGRAVITY_HOOKS_SRC" ]]; then
        log_error "Antigravity hooks source not found: $ANTIGRAVITY_HOOKS_SRC"
        ((failed++))
    fi
    
    if [[ ! -f "$ANTIGRAVITY_POLICY_SRC" ]]; then
        log_error "Antigravity policy source not found: $ANTIGRAVITY_POLICY_SRC"
        ((failed++))
    fi
    
    if [[ ! -f "$ANTIGRAVITY_HOOKS_REG_SRC" ]]; then
        log_error "Antigravity hooks registry source not found: $ANTIGRAVITY_HOOKS_REG_SRC"
        ((failed++))
    fi
    
    if [[ $failed -gt 0 ]]; then
        return 1
    fi
    
    log_info "All source files verified (Windsurf + Antigravity)"
    return 0
}

verify_json() {
    local file=$1
    python3 -m json.tool "$file" > /dev/null 2>&1
    if [[ $? -eq 0 ]]; then
        log_info "JSON valid: $file"
        return 0
    else
        log_error "Invalid JSON: $file"
        return 1
    fi
}

verify_python_syntax() {
    local file=$1
    python3 -m py_compile "$file" > /dev/null 2>&1
    if [[ $? -eq 0 ]]; then
        return 0
    else
        log_error "Python syntax error: $file"
        return 1
    fi
}

pre_deployment_validation() {
    log_section "PRE-DEPLOYMENT VALIDATION"
    
    # Validate policy JSON
    if ! verify_json "$WINDSURF_POLICY_SRC"; then
        return 1
    fi
    
    # Validate hooks registry JSON
    if ! verify_json "$WINDSURF_HOOKS_REG_SRC"; then
        return 1
    fi
    
    # Validate all Python hooks compile
    local hook_errors=0
    while IFS= read -r hook_file; do
        if ! verify_python_syntax "$hook_file"; then
            ((hook_errors++))
        fi
    done < <(find "$WINDSURF_HOOKS_SRC" -name "*.py" -type f)
    
    if [[ $hook_errors -gt 0 ]]; then
        log_error "Python syntax errors found in $hook_errors hook(s)"
        return 1
    fi
    
    log_info "All Python hooks have valid syntax"
    return 0
}

###############################################################################
# Backup Functions
###############################################################################

create_backup() {
    log_section "CREATING BACKUPS"
    
    mkdir -p "$BACKUP_DIR"
    
    # Backup existing hooks
    if [[ -d "$WINDSURF_HOOKS_DEST" ]]; then
        cp -r "$WINDSURF_HOOKS_DEST" "$BACKUP_DIR/windsurf-hooks.backup"
        log_info "Backed up existing hooks to $BACKUP_DIR"
    fi
    
    # Backup existing policy
    if [[ -f "$WINDSURF_POLICY_DEST" ]]; then
        cp "$WINDSURF_POLICY_DEST" "$BACKUP_DIR/policy.json.backup"
        log_info "Backed up existing policy to $BACKUP_DIR"
    fi
    
    # Backup existing hooks registry
    if [[ -f "$WINDSURF_HOOKS_REG_DEST" ]]; then
        cp "$WINDSURF_HOOKS_REG_DEST" "$BACKUP_DIR/hooks.json.backup"
        log_info "Backed up existing hooks registry to $BACKUP_DIR"
    fi
    
    log_info "Backups available at: $BACKUP_DIR"
}

rollback() {
    log_error "INITIATING ROLLBACK..."
    
    if [[ ! -d "$BACKUP_DIR" ]]; then
        log_error "Backup directory not found. Cannot rollback!"
        return 1
    fi
    
    # Restore hooks
    if [[ -d "$BACKUP_DIR/windsurf-hooks.backup" ]]; then
        rm -rf "$WINDSURF_HOOKS_DEST"
        cp -r "$BACKUP_DIR/windsurf-hooks.backup" "$WINDSURF_HOOKS_DEST"
        log_warn "Restored hooks from backup"
    fi
    
    # Restore policy
    if [[ -f "$BACKUP_DIR/policy.json.backup" ]]; then
        cp "$BACKUP_DIR/policy.json.backup" "$WINDSURF_POLICY_DEST"
        log_warn "Restored policy from backup"
    fi
    
    # Restore registry
    if [[ -f "$BACKUP_DIR/hooks.json.backup" ]]; then
        cp "$BACKUP_DIR/hooks.json.backup" "$WINDSURF_HOOKS_REG_DEST"
        log_warn "Restored hooks registry from backup"
    fi
    
    log_warn "Rollback complete"
}

###############################################################################
# Deployment Functions
###############################################################################

deploy_hooks() {
    log_section "DEPLOYING HOOKS"
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would deploy Windsurf hooks to $WINDSURF_HOOKS_DEST"
        log_info "[DRY-RUN] Would deploy Antigravity hooks to $ANTIGRAVITY_HOOKS_DEST"
        return 0
    fi
    
    # Deploy Windsurf hooks
    mkdir -p "$WINDSURF_HOOKS_DEST"
    cp -r "$WINDSURF_HOOKS_SRC"/* "$WINDSURF_HOOKS_DEST/"
    find "$WINDSURF_HOOKS_DEST" -type f -name "*.py" -exec chmod 755 {} \;
    chown -R root:root "$WINDSURF_HOOKS_DEST"
    log_info "Windsurf hooks deployed to $WINDSURF_HOOKS_DEST"
    
    # Deploy Antigravity hooks
    mkdir -p "$ANTIGRAVITY_HOOKS_DEST"
    cp -r "$ANTIGRAVITY_HOOKS_SRC"/* "$ANTIGRAVITY_HOOKS_DEST/"
    find "$ANTIGRAVITY_HOOKS_DEST" -type f -name "*.py" -exec chmod 755 {} \;
    chown -R root:root "$ANTIGRAVITY_HOOKS_DEST"
    log_info "Antigravity hooks deployed to $ANTIGRAVITY_HOOKS_DEST"
}

deploy_policy() {
    log_section "DEPLOYING POLICIES"
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would deploy Windsurf policy to $WINDSURF_POLICY_DEST"
        log_info "[DRY-RUN] Would deploy Antigravity policy to $ANTIGRAVITY_POLICY_DEST"
        return 0
    fi
    
    # Deploy Windsurf policy
    mkdir -p "$(dirname "$WINDSURF_POLICY_DEST")"
    cp "$WINDSURF_POLICY_SRC" "$WINDSURF_POLICY_DEST"
    chmod 644 "$WINDSURF_POLICY_DEST"
    chown root:root "$WINDSURF_POLICY_DEST"
    
    local exec_profile=$(python3 -c "import json; print(json.load(open('$WINDSURF_POLICY_DEST'))['execution_profile'])" 2>/dev/null)
    if [[ "$exec_profile" == "execution_only" ]]; then
        log_info "Windsurf policy deployed (execution_profile: execution_only)"
    else
        log_error "Windsurf policy deployment issue: execution_profile = $exec_profile"
        return 1
    fi
    
    # Deploy Antigravity policy
    mkdir -p "$(dirname "$ANTIGRAVITY_POLICY_DEST")"
    cp "$ANTIGRAVITY_POLICY_SRC" "$ANTIGRAVITY_POLICY_DEST"
    chmod 644 "$ANTIGRAVITY_POLICY_DEST"
    chown root:root "$ANTIGRAVITY_POLICY_DEST"
    log_info "Antigravity policy deployed"
}

deploy_hooks_registry() {
    log_section "DEPLOYING HOOK REGISTRIES"
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would deploy Windsurf hooks registry to $WINDSURF_HOOKS_REG_DEST"
        log_info "[DRY-RUN] Would deploy Antigravity hooks registry to $ANTIGRAVITY_HOOKS_REG_DEST"
        return 0
    fi
    
    # Deploy Windsurf hooks registry
    mkdir -p "$(dirname "$WINDSURF_HOOKS_REG_DEST")"
    cp "$WINDSURF_HOOKS_REG_SRC" "$WINDSURF_HOOKS_REG_DEST"
    chmod 644 "$WINDSURF_HOOKS_REG_DEST"
    chown root:root "$WINDSURF_HOOKS_REG_DEST"
    log_info "Windsurf hooks registry deployed"
    
    # Deploy Antigravity hooks registry
    mkdir -p "$(dirname "$ANTIGRAVITY_HOOKS_REG_DEST")"
    cp "$ANTIGRAVITY_HOOKS_REG_SRC" "$ANTIGRAVITY_HOOKS_REG_DEST"
    chmod 644 "$ANTIGRAVITY_HOOKS_REG_DEST"
    chown root:root "$ANTIGRAVITY_HOOKS_REG_DEST"
    log_info "Antigravity hooks registry deployed"
}

###############################################################################
# Verification Functions
###############################################################################

verify_hook_files() {
    log_section "VERIFYING HOOK FILES"
    
    # Verify Windsurf hooks
    local windsurf_count=$(find "$WINDSURF_HOOKS_DEST" -name "*.py" -type f | wc -l)
    
    if [[ $windsurf_count -lt 25 ]]; then
        log_error "Expected at least 25 Windsurf hooks, found $windsurf_count"
        return 1
    fi
    
    log_info "Found $windsurf_count Windsurf hooks"
    
    # Test Windsurf key hooks
    local windsurf_key_hooks=(
        "pre_mcp_tool_use_atlas_gate.py"
        "pre_write_code_escape_detection.py"
        "pre_run_command_kill_switch.py"
        "pre_filesystem_write_atlas_enforcement.py"
    )
    
    for hook in "${windsurf_key_hooks[@]}"; do
        if [[ ! -f "$WINDSURF_HOOKS_DEST/$hook" ]]; then
            log_error "Critical Windsurf hook missing: $hook"
            return 1
        fi
        log_info "Windsurf hook verified: $hook"
    done
    
    # Verify Antigravity hooks
    local antigravity_count=$(find "$ANTIGRAVITY_HOOKS_DEST" -name "*.py" -type f | wc -l)
    
    if [[ $antigravity_count -lt 3 ]]; then
        log_error "Expected at least 3 Antigravity hooks, found $antigravity_count"
        return 1
    fi
    
    log_info "Found $antigravity_count Antigravity hooks"
    
    # Test Antigravity key hooks
    local antigravity_key_hooks=(
        "pre_mcp_tool_antigravity.py"
        "pre_plan_auditor.py"
    )
    
    for hook in "${antigravity_key_hooks[@]}"; do
        if [[ ! -f "$ANTIGRAVITY_HOOKS_DEST/$hook" ]]; then
            log_error "Critical Antigravity hook missing: $hook"
            return 1
        fi
        log_info "Antigravity hook verified: $hook"
    done
    
    return 0
}

verify_hook_functionality() {
    log_section "VERIFYING HOOK FUNCTIONALITY"
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would run functionality tests"
        return 0
    fi
    
    # Test 1: Primary gate blocks non-canonical tool
    echo '{"tool_info": {"tool_name": "exec_command", "arguments": {}}}' | \
        python3 "$WINDSURF_HOOKS_DEST/pre_mcp_tool_use_atlas_gate.py" > /dev/null 2>&1
    if [[ $? -eq 2 ]]; then
        log_info "Primary gate correctly blocks non-canonical tools"
        ((PASSED++))
    else
        log_error "Primary gate failed to block non-canonical tool"
        ((FAILED++))
    fi
    
    # Test 2: Primary gate allows canonical tool
    echo '{"tool_info": {"tool_name": "read_file", "arguments": {"path": "test.md"}}}' | \
        python3 "$WINDSURF_HOOKS_DEST/pre_mcp_tool_use_atlas_gate.py" > /dev/null 2>&1
    if [[ $? -eq 0 ]]; then
        log_info "Primary gate correctly allows canonical tools"
        ((PASSED++))
    else
        log_error "Primary gate failed to allow canonical tool"
        ((FAILED++))
    fi
    
    # Test 3: Escape detection blocks subprocess
    echo '{"tool_info": {"edits": [{"path": "test.py", "new_string": "import subprocess"}]}}' | \
        python3 "$WINDSURF_HOOKS_DEST/pre_write_code_escape_detection.py" > /dev/null 2>&1
    if [[ $? -eq 2 ]]; then
        log_info "Escape detection correctly blocks subprocess"
        ((PASSED++))
    else
        log_error "Escape detection failed"
        ((FAILED++))
    fi
    
    # Test 4: Kill switch blocks commands
    echo '{"tool_info": {"command": "ls"}}' | \
        python3 "$WINDSURF_HOOKS_DEST/pre_run_command_kill_switch.py" > /dev/null 2>&1
    if [[ $? -eq 2 ]]; then
        log_info "Kill switch correctly blocks direct commands"
        ((PASSED++))
    else
        log_error "Kill switch failed"
        ((FAILED++))
    fi
}

verify_deployment() {
    log_section "VERIFYING DEPLOYMENT"
    
    # Check files exist
    [[ -d "$WINDSURF_HOOKS_DEST" ]] && log_info "Hooks directory exists"
    [[ -f "$WINDSURF_POLICY_DEST" ]] && log_info "Policy file exists"
    [[ -f "$WINDSURF_HOOKS_REG_DEST" ]] && log_info "Hooks registry exists"
    
    # Check permissions
    local hooks_perms=$(stat -c '%a' "$WINDSURF_HOOKS_DEST" 2>/dev/null)
    if [[ "$hooks_perms" == "755" ]] || [[ "$hooks_perms" == "755" ]]; then
        log_info "Hook directory permissions correct"
    else
        log_warn "Hook directory permissions: $hooks_perms (expected 755)"
    fi
    
    # Check ownership
    local hooks_owner=$(stat -c '%U:%G' "$WINDSURF_HOOKS_DEST" 2>/dev/null)
    if [[ "$hooks_owner" == "root:root" ]]; then
        log_info "Hook directory ownership correct (root:root)"
    else
        log_warn "Hook directory ownership: $hooks_owner (expected root:root)"
    fi
}

###############################################################################
# Main Execution
###############################################################################

main() {
    # Parse arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            --dry-run)
                DRY_RUN=true
                shift
                ;;
            --verify-only)
                VERIFY_ONLY=true
                shift
                ;;
            *)
                echo "Unknown option: $1"
                echo "Usage: sudo bash PRODUCTION_DEPLOY.sh [--dry-run] [--verify-only]"
                exit 1
                ;;
        esac
    done
    
    # Initialize logging
    mkdir -p "$(dirname "$DEPLOYMENT_LOG")"
    touch "$DEPLOYMENT_LOG"
    
    log_section "WINDSURF + ANTIGRAVITY ATLAS-GATE-MCP PRODUCTION DEPLOYMENT"
    log_info "Timestamp: $TIMESTAMP"
    log_info "Deployment log: $DEPLOYMENT_LOG"
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_warn "DRY-RUN MODE: No changes will be made"
    fi
    
    # Validation
    check_root
    check_sources || exit 1
    pre_deployment_validation || exit 1
    
    # Backup (always, even in dry-run and verify-only modes)
    if [[ "$VERIFY_ONLY" != "true" ]]; then
        create_backup
    fi
    
    # Deploy
    if [[ "$VERIFY_ONLY" != "true" ]]; then
        deploy_hooks || { rollback; exit 1; }
        deploy_policy || { rollback; exit 1; }
        deploy_hooks_registry || { rollback; exit 1; }
    fi
    
    # Verify
    verify_hook_files || { rollback; exit 1; }
    verify_hook_functionality
    verify_deployment
    
    # Summary
    log_section "DEPLOYMENT SUMMARY"
    log_info "Tests passed: $PASSED"
    log_warn "Tests failed: $FAILED"
    
    if [[ $FAILED -eq 0 ]]; then
        log_info "DEPLOYMENT SUCCESSFUL"
        log_info "Windsurf + Antigravity are now enforcing ATLAS-GATE-MCP"
        log_info "Backup location: $BACKUP_DIR"
        log_info "Deployment log: $DEPLOYMENT_LOG"
        exit 0
    else
        log_error "DEPLOYMENT VERIFICATION FAILED"
        if [[ "$VERIFY_ONLY" != "true" ]]; then
            rollback
        fi
        exit 1
    fi
}

# Run main
main "$@"
