#!/bin/bash

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
# Works from any directory by finding the repo root
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Fallback if called from git hooks or other locations
if [[ ! -d "${REPO_DIR}/windsurf-hooks" ]]; then
    REPO_DIR="$(git rev-parse --show-toplevel 2>/dev/null)" || REPO_DIR="$(pwd)"
fi

WINDSURF_HOOKS_SRC="${REPO_DIR}/windsurf-hooks"
ANTIGRAVITY_HOOKS_SRC="${REPO_DIR}/antigravity-hooks"
WINDSURF_SRC="${REPO_DIR}/windsurf"
ANTIGRAVITY_SRC="${REPO_DIR}/antigravity"
IMPORTED_SKILLS_SRC="${REPO_DIR}/imported-skills"

# Only the actively configured Windsurf hooks should be deployed.
# This avoids shipping every experimental or legacy hook in the repo.
ACTIVE_WINDSURF_HOOKS=(
    "pre_user_prompt_gate.py"
    "pre_write_code_policy.py"
    "pre_run_command_kill_switch.py"
    "post_write_verify.py"
)

WINDSURF_HOOKS_DEST1="/usr/local/share/windsurf-hooks"
WINDSURF_HOOKS_DEST2="/root/.codeium/hooks"
WINDSURF_DEST="/etc/windsurf"
ANTIGRAVITY_HOOKS_DEST="/usr/local/share/antigravity-hooks"
ANTIGRAVITY_DEST="/etc/antigravity"

# User/Group for permissions (adjust if needed)
OWNER="root:root"
DIR_PERMS="755"
FILE_PERMS="644"
HOOK_PERMS="755"  # Hooks need to be executable

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        log_error "This script must be run as root"
        exit 1
    fi
}

backup_existing() {
    local dest="$1"
    if [[ -e "$dest" ]]; then
        local backup="${dest}.backup.$(date +%s)"
        log_warn "Backing up existing $dest to $backup"
        mv "$dest" "$backup"
    fi
}

reset_destination() {
    local dest="$1"

    if [[ -e "$dest" ]]; then
        log_warn "Cleaning existing destination: $dest"
        rm -rf "$dest"
    fi

    mkdir -p "$(dirname "$dest")"
}

deploy_directory() {
    local src="$1"
    local dest="$2"
    
    if [[ ! -d "$src" ]]; then
        log_error "Source directory not found: $src"
        return 1
    fi
    
    log_info "Deploying $src to $dest"

    # Clean destination before deploying to avoid stale files
    reset_destination "$dest"

    # Copy files
    cp -r "$src" "$dest"
    
    # Set permissions for directories
    find "$dest" -type d -exec chmod "$DIR_PERMS" {} \;
    
    # Set permissions for files
    find "$dest" -type f -exec chmod "$FILE_PERMS" {} \;
    
    # Make Python hooks executable
    find "$dest" -type f -name "*.py" -exec chmod "$HOOK_PERMS" {} \;
    
    # Change ownership
    chown -R "$OWNER" "$dest"
    
    log_info "Deployed to $dest with permissions set"
}

deploy_selected_windsurf_hooks() {
    local src="$1"
    local dest="$2"

    if [[ ! -d "$src" ]]; then
        log_error "Windsurf hooks source directory not found: $src"
        return 1
    fi

    log_info "Deploying active Windsurf hooks to $dest"
    reset_destination "$dest"
    mkdir -p "$dest"

    local hook_name
    for hook_name in "${ACTIVE_WINDSURF_HOOKS[@]}"; do
        if [[ ! -f "${src}/${hook_name}" ]]; then
            log_error "Active Windsurf hook missing from source: ${src}/${hook_name}"
            return 1
        fi
        cp "${src}/${hook_name}" "$dest/"
    done

    find "$dest" -type d -exec chmod "$DIR_PERMS" {} \;
    find "$dest" -type f -exec chmod "$FILE_PERMS" {} \;
    find "$dest" -type f -name "*.py" -exec chmod "$HOOK_PERMS" {} \;
    chown -R "$OWNER" "$dest"

    log_info "Active Windsurf hooks deployed to $dest (${#ACTIVE_WINDSURF_HOOKS[@]} hooks)"
}

verify_deployment() {
    local dest="$1"
    
    if [[ ! -d "$dest" ]]; then
        log_error "Verification failed: $dest does not exist"
        return 1
    fi
    
    # Only enforce root:root ownership on system paths; user-home paths
    # are expected to be owned by their respective user, not root.
    if [[ "$dest" != /home/* && "$dest" != /root/* ]]; then
        local owner_check=$(stat -c '%U:%G' "$dest")
        if [[ "$owner_check" != "$OWNER" ]]; then
            log_warn "Ownership may not be set correctly: $owner_check"
        fi
    fi

    log_info "Verification passed for $dest"
}

count_skill_dirs() {
    local skills_dir="$1"
    if [[ ! -d "$skills_dir" ]]; then
        echo 0
        return 0
    fi

    find "$skills_dir" -mindepth 1 -maxdepth 1 -type d | while read -r skill_dir; do
        [[ -f "$skill_dir/SKILL.md" ]] || continue
        echo "$skill_dir"
    done | wc -l
}

integrate_skill_source_into_target() {
    local source_skills_dir="$1"
    local target_skills_dir="$2"
    local source_label="$3"

    if [[ ! -d "$source_skills_dir" ]]; then
        log_warn "Skill source not found, skipping ${source_label}: $source_skills_dir"
        return 0
    fi

    if [[ ! -d "$target_skills_dir" ]]; then
        log_error "Skill target not found: $target_skills_dir"
        return 1
    fi

    log_info "Integrating ${source_label} skills into ${target_skills_dir}"

    local copied=0
    local updated=0
    local skill_dir
    for skill_dir in "$source_skills_dir"/*; do
        [[ -d "$skill_dir" ]] || continue

        local skill_name
        skill_name="$(basename "$skill_dir")"
        case "$skill_name" in dist|src|node_modules|__pycache__) continue ;; esac
        [[ -f "$skill_dir/SKILL.md" ]] || continue

        local dest_dir="${target_skills_dir}/${skill_name}"
        if [[ -d "$dest_dir" ]]; then
            cp -r "$skill_dir/." "$dest_dir/"
            updated=$((updated + 1))
        else
            cp -r "$skill_dir" "$dest_dir"
            copied=$((copied + 1))
        fi
    done

    find "$target_skills_dir" -type d -exec chmod "$DIR_PERMS" {} \;
    find "$target_skills_dir" -type f -exec chmod "$FILE_PERMS" {} \;
    find "$target_skills_dir" -type f -name "*.py" -exec chmod "$HOOK_PERMS" {} \;
    chown -R "$OWNER" "$target_skills_dir"

    log_info "${source_label} skill integration complete (new: $copied, updated: $updated)"
}

integrate_antigravity_skills_into_windsurf() {
    local antigravity_skills_src="${ANTIGRAVITY_SRC}/skills"
    local windsurf_skills_dest="${WINDSURF_DEST}/skills"

    if [[ ! -d "$antigravity_skills_src" ]]; then
        log_error "Antigravity skills source not found: $antigravity_skills_src"
        return 1
    fi

    if [[ ! -d "$windsurf_skills_dest" ]]; then
        log_error "Windsurf skills destination not found: $windsurf_skills_dest"
        return 1
    fi

    log_info "Integrating Antigravity skills into Windsurf skill registry..."

    local copied=0
    local skipped=0
    local skill_dir
    for skill_dir in "$antigravity_skills_src"/*; do
        if [[ ! -d "$skill_dir" ]]; then
            continue
        fi

        local skill_name
        skill_name="$(basename "$skill_dir")"
        local dest_dir="${windsurf_skills_dest}/${skill_name}"

        if [[ -e "$dest_dir" ]]; then
            skipped=$((skipped + 1))
            continue
        fi

        cp -r "$skill_dir" "$dest_dir"
        copied=$((copied + 1))
    done

    # Normalize permissions/ownership for integrated directories
    find "$windsurf_skills_dest" -type d -exec chmod "$DIR_PERMS" {} \;
    find "$windsurf_skills_dest" -type f -exec chmod "$FILE_PERMS" {} \;
    find "$windsurf_skills_dest" -type f -name "*.py" -exec chmod "$HOOK_PERMS" {} \;
    chown -R "$OWNER" "$windsurf_skills_dest"

    log_info "Antigravity skill integration complete (copied: $copied, skipped existing: $skipped)"
}

integrate_windsurf_skills_into_antigravity() {
    local windsurf_skills_src="${WINDSURF_DEST}/skills"
    local antigravity_skills_dest="${ANTIGRAVITY_DEST}/skills"

    if [[ ! -d "$windsurf_skills_src" ]]; then
        log_error "Windsurf skills source not found: $windsurf_skills_src"
        return 1
    fi

    if [[ ! -d "$antigravity_skills_dest" ]]; then
        log_error "Antigravity skills destination not found: $antigravity_skills_dest"
        return 1
    fi

    integrate_skill_source_into_target "$windsurf_skills_src" "$antigravity_skills_dest" "Windsurf"
}

verify_skill_counts() {
    local antigravity_count
    local windsurf_system_count
    local imported_repo_count

    antigravity_count=$(count_skill_dirs "${ANTIGRAVITY_DEST}/skills")
    windsurf_system_count=$(count_skill_dirs "${WINDSURF_DEST}/skills")
    imported_repo_count=$(count_skill_dirs "${IMPORTED_SKILLS_SRC}")

    log_info "Skill counts => imported repo: ${imported_repo_count}, windsurf system: ${windsurf_system_count}, antigravity system: ${antigravity_count}"

    if [[ "$windsurf_system_count" -ne "$antigravity_count" ]]; then
        log_warn "Skill count mismatch between Windsurf and Antigravity. windsurf=${windsurf_system_count}, antigravity=${antigravity_count}"
        return 1
    fi

    log_info "Unified skill count verified (${windsurf_system_count})"
}

merge_windsurf_manifest_with_antigravity() {
    local manifest_path="${WINDSURF_DEST}/skills/MANIFEST.json"
    local antigravity_skills_dir="${ANTIGRAVITY_DEST}/skills"

    if [[ ! -f "$manifest_path" ]]; then
        log_error "Windsurf manifest not found: $manifest_path"
        return 1
    fi

    if [[ ! -d "$antigravity_skills_dir" ]]; then
        log_error "Antigravity skills directory not found: $antigravity_skills_dir"
        return 1
    fi

    log_info "Merging Windsurf manifest with Antigravity skills..."

    python3 - "$manifest_path" "$antigravity_skills_dir" << 'PY'
import json
import sys
from pathlib import Path

manifest_path = Path(sys.argv[1])
antigravity_skills_dir = Path(sys.argv[2])

data = json.loads(manifest_path.read_text())
skills = data.get("skills", [])

by_name = {entry.get("name"): entry for entry in skills if entry.get("name")}

# Normalize existing Windsurf entries to deployed system path
for name, entry in by_name.items():
    entry["path"] = f"/etc/windsurf/skills/{name}"
    entry.setdefault("enabled", True)


def extract_description(skill_dir: Path, skill_name: str) -> str:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return f"Imported Antigravity skill: {skill_name}"

    text = skill_md.read_text(encoding="utf-8", errors="ignore")
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    for line in lines:
        if line.startswith("#"):
            continue
        if line.lower().startswith(("purpose:", "**purpose:**")):
            return line.replace("**", "").replace("Purpose:", "").replace("purpose:", "").strip()
        return line[:220]

    return f"Imported Antigravity skill: {skill_name}"


for skill_dir in sorted([p for p in antigravity_skills_dir.iterdir() if p.is_dir()]):
    name = skill_dir.name
    if name in by_name:
        continue

    by_name[name] = {
        "name": name,
        "description": extract_description(skill_dir, name),
        "path": f"/etc/windsurf/skills/{name}",
        "enabled": True,
    }

merged = {
    "version": data.get("version", "1.0"),
    "skills": sorted(by_name.values(), key=lambda x: x.get("name", "")),
}

manifest_path.write_text(json.dumps(merged, indent=2) + "\n")
print(f"merged_manifest_entries={len(merged['skills'])}")
PY
}

verify_windsurf_manifest_paths() {
    local manifest_path="${WINDSURF_DEST}/skills/MANIFEST.json"
    if [[ ! -f "$manifest_path" ]]; then
        log_error "Manifest not found for path verification: $manifest_path"
        return 1
    fi

    local bad_paths
    bad_paths=$(python3 - "$manifest_path" << 'PY'
import json
import sys
from pathlib import Path

manifest_path = Path(sys.argv[1])
data = json.loads(manifest_path.read_text())
bad = [entry.get("name", "<unknown>") for entry in data.get("skills", []) if not Path(entry.get("path", "")).exists()]
print(len(bad))
if bad:
    print("\n".join(bad))
PY
)

    local bad_count
    bad_count=$(echo "$bad_paths" | head -n1)
    if [[ "$bad_count" != "0" ]]; then
        log_error "Windsurf manifest contains unresolved paths ($bad_count)"
        echo "$bad_paths" | tail -n +2 | sed 's/^/  - /'
        return 1
    fi

    log_info "Windsurf manifest path verification passed"
}

setup_user_environment() {
    log_info "Setting up Antigravity user environment..."
    
    local TARGET_USER="${SUDO_USER:-$USER}"
    if [[ "$TARGET_USER" == "root" ]]; then
        log_warn "Running as root without SUDO_USER. Environment setup will apply to /root."
    fi
    
    local USER_HOME
    USER_HOME=$(eval echo "~$TARGET_USER")
    
    local MEMORY_DEST="${USER_HOME}/.antigravity_memory"
    local SELF_IMPROVING_DEST="${USER_HOME}/self-improving"
    local BASHRC="${USER_HOME}/.bashrc"

    log_warn "Resetting managed user data at $MEMORY_DEST"
    rm -rf "$MEMORY_DEST"
    mkdir -p "$MEMORY_DEST"
    if [[ -d "${ANTIGRAVITY_SRC}/memory_template" ]]; then
        cp -r "${ANTIGRAVITY_SRC}/memory_template/"* "$MEMORY_DEST/" 2>/dev/null || true
    fi
    chown -R "$TARGET_USER:$TARGET_USER" "$MEMORY_DEST"
    find "$MEMORY_DEST" -type d -exec chmod 755 {} \;
    find "$MEMORY_DEST" -type f -exec chmod 644 {} \;

    log_warn "Resetting managed user data at $SELF_IMPROVING_DEST"
    rm -rf "$SELF_IMPROVING_DEST"
    mkdir -p "$SELF_IMPROVING_DEST"
    if [[ -d "${ANTIGRAVITY_SRC}/self_improving_template" ]]; then
        cp -r "${ANTIGRAVITY_SRC}/self_improving_template/"* "$SELF_IMPROVING_DEST/" 2>/dev/null || true
    fi
    chown -R "$TARGET_USER:$TARGET_USER" "$SELF_IMPROVING_DEST"
    find "$SELF_IMPROVING_DEST" -type d -exec chmod 755 {} \;
    find "$SELF_IMPROVING_DEST" -type f -exec chmod 644 {} \;
    
    if [[ -f "$BASHRC" ]]; then
        sed -i '/export OBSIDIAN_VAULT=/d' "$BASHRC"
        sed -i '/export ANTIGRAVITY_MEMORY_DIR=/d' "$BASHRC"
        echo "export OBSIDIAN_VAULT=${USER_HOME}/founder-vault" >> "$BASHRC"
        echo 'export ANTIGRAVITY_MEMORY_DIR=~/.antigravity_memory' >> "$BASHRC"
        log_info "Refreshed managed Antigravity environment variables in $BASHRC"
    fi
}



# ---------------------------------------------------------------------------
# deploy_windsurf_user
# Populates the Windsurf user-level config dir (~/.codeium/windsurf/) with
# content that Windsurf reads at the user scope:
#   ~/.codeium/windsurf/memories/global_rules.md   <- concatenated rules
#   ~/.codeium/windsurf/skills/                    <- all skills (repo + AG)
#   ~/.codeium/windsurf/windsurf/workflows/        <- user-scoped workflows
#   ~/.codeium/windsurf/hooks.json                 <- re-synced from repo
# ---------------------------------------------------------------------------
deploy_windsurf_user() {
    local TARGET_USER="${SUDO_USER:-$USER}"
    if [[ "$TARGET_USER" == "root" ]]; then
        log_warn "Running as root without SUDO_USER; deploying Windsurf user config to /root."
    fi
    local USER_HOME
    USER_HOME=$(eval echo "~$TARGET_USER")

    local CODEIUM_WS="${USER_HOME}/.codeium/windsurf"
    local MEMORIES_DIR="${CODEIUM_WS}/memories"
    local GLOBAL_RULES_MD="${MEMORIES_DIR}/global_rules.md"
    local USER_SKILLS_DEST="${CODEIUM_WS}/skills"
    local USER_WORKFLOWS_DEST="${CODEIUM_WS}/windsurf/workflows"
    local USER_HOOKS_JSON="${CODEIUM_WS}/hooks.json"

    # Reset the managed Windsurf user config subdirectories so nothing stale lingers.
    rm -rf "$MEMORIES_DIR" "$USER_SKILLS_DEST" "$USER_WORKFLOWS_DEST" "$USER_HOOKS_JSON"
    mkdir -p "$MEMORIES_DIR" "$USER_SKILLS_DEST" "$USER_WORKFLOWS_DEST"

    # 1. Assemble global_rules.md from windsurf/rules/*.md
    log_info "Assembling ${GLOBAL_RULES_MD} from ${WINDSURF_SRC}/rules/"
    local rules_count=0
    {
        echo "# Windsurf Global Rules"
        echo "# Auto-generated by deploy.sh — do not edit directly."
        echo "# Source: ${WINDSURF_SRC}/rules/"
        echo ""
        for rule_file in "${WINDSURF_SRC}/rules"/*.md; do
            [[ ! -f "$rule_file" ]] && continue
            echo "---"
            cat "$rule_file"
            echo ""
            rules_count=$((rules_count + 1))
        done
    } > "$GLOBAL_RULES_MD"
    chown "${TARGET_USER}:${TARGET_USER}" "$GLOBAL_RULES_MD"
    chmod 644 "$GLOBAL_RULES_MD"
    log_info "global_rules.md assembled from ${rules_count} rule file(s)"

    # 2. Sync all skills from /etc/windsurf/skills/ into user skills dir
    #    Windsurf already reads /etc/windsurf/skills/ at system level, but the
    #    user-level ~/.codeium/windsurf/skills/ takes precedence and is where
    #    Windsurf surfaces skills in the UI.
    log_info "Syncing skills to ${USER_SKILLS_DEST}"
    local skills_copied=0 skills_updated=0
    for skill_dir in "${WINDSURF_DEST}/skills"/*/; do
        [[ ! -d "$skill_dir" ]] && continue
        local skill_name
        skill_name="$(basename "$skill_dir")"
        case "$skill_name" in dist|src|node_modules|__pycache__) continue ;; esac
        [[ ! -f "${skill_dir}SKILL.md" ]] && continue

        local dest_skill="${USER_SKILLS_DEST}/${skill_name}"
        if [[ -d "$dest_skill" ]]; then
            cp -r "${skill_dir}." "${dest_skill}/"
            skills_updated=$((skills_updated + 1))
        else
            cp -r "$skill_dir" "$dest_skill"
            skills_copied=$((skills_copied + 1))
        fi
    done
    chown -R "${TARGET_USER}:${TARGET_USER}" "$USER_SKILLS_DEST"
    find "$USER_SKILLS_DEST" -type d -exec chmod 755 {} \;
    find "$USER_SKILLS_DEST" -type f -exec chmod 644 {} \;
    log_info "Windsurf user skills deployed (new: ${skills_copied}, updated: ${skills_updated})"

    # 3. Sync workflows from windsurf/workflows/ into user workflows dir
    log_info "Syncing workflows to ${USER_WORKFLOWS_DEST}"
    local wf_copied=0 wf_updated=0
    for wf_file in "${WINDSURF_SRC}/workflows"/*.md; do
        [[ ! -f "$wf_file" ]] && continue
        local wf_name
        wf_name="$(basename "$wf_file")"
        local dest_wf="${USER_WORKFLOWS_DEST}/${wf_name}"
        if [[ -f "$dest_wf" ]]; then
            cp "$wf_file" "$dest_wf"
            wf_updated=$((wf_updated + 1))
        else
            cp "$wf_file" "$dest_wf"
            wf_copied=$((wf_copied + 1))
        fi
    done
    chown -R "${TARGET_USER}:${TARGET_USER}" "$USER_WORKFLOWS_DEST"
    find "$USER_WORKFLOWS_DEST" -type f -exec chmod 644 {} \;
    log_info "Windsurf user workflows deployed (new: ${wf_copied}, updated: ${wf_updated})"

    # 4. Re-sync hooks.json from the deployed /etc/windsurf/ source
    log_info "Syncing hooks.json to ${USER_HOOKS_JSON}"
    cp "${WINDSURF_DEST}/hooks.json" "$USER_HOOKS_JSON"
    chown "${TARGET_USER}:${TARGET_USER}" "$USER_HOOKS_JSON"
    chmod 644 "$USER_HOOKS_JSON"
    log_info "hooks.json synced to user-level Windsurf config"
}

# ---------------------------------------------------------------------------
# deploy_gemini_global
# Syncs Antigravity skills and rules into the Gemini-native global config
# paths that Antigravity actually reads at runtime:
#   ~/.gemini/antigravity/skills/   <- global skill packages
#   ~/.gemini/GEMINI.md             <- global rules (concatenated from rules/)
# ---------------------------------------------------------------------------
deploy_gemini_global() {
    local TARGET_USER="${SUDO_USER:-$USER}"
    if [[ "$TARGET_USER" == "root" ]]; then
        log_warn "Running as root without SUDO_USER; deploying Gemini config to /root."
    fi
    local USER_HOME
    USER_HOME=$(eval echo "~$TARGET_USER")

    local GEMINI_DIR="${USER_HOME}/.gemini"
    local GEMINI_SKILLS_DEST="${GEMINI_DIR}/antigravity/skills"
    local GEMINI_MD="${GEMINI_DIR}/GEMINI.md"
    local RULES_SRC="${ANTIGRAVITY_SRC}/rules"

    log_info "Deploying Antigravity skills to Gemini global path: ${GEMINI_SKILLS_DEST}"

    # Reset the managed Gemini Antigravity config subdirectories so nothing stale lingers
    rm -rf "${GEMINI_SKILLS_DEST}"
    rm -f "${GEMINI_MD}"
    mkdir -p "${GEMINI_SKILLS_DEST}"

    # Sync each skill directory from the deployed /etc/antigravity/skills/
    # Skip non-skill build artifact dirs (dist, src, node_modules, __pycache__)
    local copied=0
    local updated=0
    for skill_dir in "${ANTIGRAVITY_DEST}/skills"/*/; do
        [[ ! -d "$skill_dir" ]] && continue
        local skill_name
        skill_name="$(basename "$skill_dir")"
        # Skip known non-skill build artefact directories
        case "$skill_name" in dist|src|node_modules|__pycache__) continue ;; esac
        [[ ! -f "${skill_dir}SKILL.md" ]] && continue

        local dest_skill="${GEMINI_SKILLS_DEST}/${skill_name}"
        if [[ -d "$dest_skill" ]]; then
            cp -r "${skill_dir}." "${dest_skill}/"
            updated=$((updated + 1))
        else
            cp -r "$skill_dir" "$dest_skill"
            copied=$((copied + 1))
        fi
    done

    chown -R "${TARGET_USER}:${TARGET_USER}" "${GEMINI_SKILLS_DEST}"
    find "${GEMINI_SKILLS_DEST}" -type d -exec chmod 755 {} \;
    find "${GEMINI_SKILLS_DEST}" -type f -exec chmod 644 {} \;
    log_info "Gemini skills deployed (new: ${copied}, updated: ${updated})"

    # Build GEMINI.md by concatenating all rule files from antigravity/rules/
    log_info "Assembling ${GEMINI_MD} from rules in ${RULES_SRC}"
    local has_rules=false
    {
        echo "# Antigravity Global Rules"
        echo "# Auto-generated by deploy.sh — do not edit directly."
        echo "# Source: ${RULES_SRC}/"
        echo ""
        if [[ -d "$RULES_SRC" ]]; then
            for rule_file in "${RULES_SRC}"/*.md; do
                [[ ! -f "$rule_file" ]] && continue
                has_rules=true
                echo "---"
                cat "$rule_file"
                echo ""
            done
        fi
    } > "${GEMINI_MD}"
    chown "${TARGET_USER}:${TARGET_USER}" "${GEMINI_MD}"
    chmod 644 "${GEMINI_MD}"

    if [[ "$has_rules" == "true" ]]; then
        log_info "GEMINI.md assembled from $(ls "${RULES_SRC}"/*.md 2>/dev/null | wc -l) rule file(s)"
    else
        log_warn "No rule files found in ${RULES_SRC} — GEMINI.md written with header only"
    fi
}

main() {
    log_info "Starting windsurf deployment..."
    
    check_root
    
    # Deploy only the active Windsurf hooks to both locations
    deploy_selected_windsurf_hooks "$WINDSURF_HOOKS_SRC" "$WINDSURF_HOOKS_DEST1"
    deploy_selected_windsurf_hooks "$WINDSURF_HOOKS_SRC" "$WINDSURF_HOOKS_DEST2"
    
    # Deploy antigravity-hooks
    deploy_directory "$ANTIGRAVITY_HOOKS_SRC" "$ANTIGRAVITY_HOOKS_DEST"
    
    # Deploy windsurf
    deploy_directory "$WINDSURF_SRC" "$WINDSURF_DEST"
    
    # Deploy antigravity
    deploy_directory "$ANTIGRAVITY_SRC" "$ANTIGRAVITY_DEST"

    # Integrate harvested/imported third-party skills into both system trees first
    integrate_skill_source_into_target "$IMPORTED_SKILLS_SRC" "${WINDSURF_DEST}/skills" "Imported external"
    integrate_skill_source_into_target "$IMPORTED_SKILLS_SRC" "${ANTIGRAVITY_DEST}/skills" "Imported external"

    # Setup user environment templates
    setup_user_environment

    # Integrate Antigravity skills into Windsurf skill namespace
    integrate_antigravity_skills_into_windsurf

    # Mirror the full Windsurf skill surface back into Antigravity so both trees contain every skill
    integrate_windsurf_skills_into_antigravity

    # Deploy Antigravity skills + rules to Gemini-native global config paths
    deploy_gemini_global

    # Deploy user-level config (skills, workflows, rules) for Windsurf natively
    deploy_windsurf_user

    # Merge manifest for combined Windsurf + Antigravity skill surface
    merge_windsurf_manifest_with_antigravity
    
    # Verify deployments
    verify_deployment "$WINDSURF_HOOKS_DEST1"
    verify_deployment "$WINDSURF_HOOKS_DEST2"
    verify_deployment "$WINDSURF_DEST"
    verify_deployment "$ANTIGRAVITY_HOOKS_DEST"
    verify_deployment "$ANTIGRAVITY_DEST"
    verify_skill_counts
    verify_windsurf_manifest_paths

    # Verify Gemini global paths
    local TARGET_USER="${SUDO_USER:-$USER}"
    local USER_HOME
    USER_HOME=$(eval echo "~$TARGET_USER")
    verify_deployment "${USER_HOME}/.gemini/antigravity/skills"
    if [[ -f "${USER_HOME}/.gemini/GEMINI.md" ]]; then
        log_info "Verification passed for ${USER_HOME}/.gemini/GEMINI.md"
    else
        log_error "Verification failed: ${USER_HOME}/.gemini/GEMINI.md not found"
    fi
    
    log_info "Deployment complete!"
    echo ""
    echo "Deployed to:"
    echo "  - $WINDSURF_HOOKS_DEST1"
    echo "  - $WINDSURF_HOOKS_DEST2"
    echo "  - $WINDSURF_DEST"
    echo "  - $ANTIGRAVITY_HOOKS_DEST"
    echo "  - $ANTIGRAVITY_DEST"
    echo "  - ${USER_HOME}/.gemini/antigravity/skills (Gemini global skills)"
    echo "  - ${USER_HOME}/.gemini/GEMINI.md (Gemini global rules)"
    echo "  - ${USER_HOME}/.codeium/windsurf (Windsurf user-level config)"
}

main "$@"
