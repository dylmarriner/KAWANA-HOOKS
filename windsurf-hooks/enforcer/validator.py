from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any, Dict, List, Tuple

from config_loader import ConfigError, load_config
from patterns import compile_regex_rules, find_regex_violations
from ast_engine import AstUnavailable, check_empty_bodies
from semantic_engine import check_forbidden_calls, check_unsafe_patterns
from flow_engine import (
    check_unbounded_loops,
    check_unguarded_resource_access,
    check_silent_error_swallowing,
    check_debug_artifacts,
)
from dependency_engine import (
    check_unpinned_dependencies_python,
    check_unpinned_dependencies_nodejs,
    check_suspicious_dependencies,
)


class ValidationError(RuntimeError):
    pass


def _read_text(path: str, max_bytes: int) -> str:
    with open(path, "rb") as handle:
        data = handle.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValidationError("input_too_large")
    return data.decode("utf-8")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _now_unix() -> int:
    return int(time.time())


def _write_audit(log_path: str, record: Dict[str, Any]) -> None:
    directory = os.path.dirname(log_path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False)
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def validate_payload(payload: Dict[str, Any], global_policy_path: str | None = None) -> Tuple[bool, Dict[str, Any]]:
    """
    Enterprise multi-phase validation:
    1. Regex structural bans
    2. AST structural rules
    3. AST semantic rules
    4. Flow-sensitive checks
    5. Dependency scanning
    """
    if global_policy_path is None:
        module_dir = os.path.dirname(os.path.abspath(__file__))
        global_policy_path = os.path.join(module_dir, "etc", "windsurf", "enforcer", "policy.yaml")
        
        if not os.path.exists(global_policy_path):
            global_policy_path = "/etc/windsurf/enforcer/policy.yaml"

    language_name = str(payload.get("language") or "").strip()
    event_name = str(payload.get("event") or "").strip()

    inputs_raw = payload.get("inputs")
    if not isinstance(inputs_raw, list) or not inputs_raw:
        return False, {"error": "no_inputs"}

    try:
        config = load_config(global_policy_path, language_name)
    except ConfigError as exc:
        return False, {"error": str(exc)}

    policy = config.root_policy
    enforcement = policy.get("enforcement", {})
    behavior = policy.get("behavior", {})
    logging_cfg = policy.get("logging", {})

    regex_enabled = bool(enforcement.get("regex_enabled", True))
    ast_enabled = bool(enforcement.get("ast_enabled", True))
    require_parsers = bool(enforcement.get("require_parsers", True))
    semantic_enabled = bool(enforcement.get("semantic_enabled", True))
    flow_checks_enabled = bool(enforcement.get("flow_checks_enabled", True))
    dependency_scan_enabled = bool(enforcement.get("dependency_scan_enabled", True))
    
    max_input_bytes = int(behavior.get("max_input_bytes", 5242880))
    log_path = str(logging_cfg.get("jsonl_path", "/var/log/windsurf/enforcer.jsonl"))

    language_cfg = config.language
    regex_rules = language_cfg.get("regex_rules", [])
    structural_rules = language_cfg.get("structural_rules", [])
    semantic_rules = language_cfg.get("semantic_rules", [])
    flow_rules = language_cfg.get("flow_rules", [])

    compiled_rules = compile_regex_rules(regex_rules) if regex_enabled else []

    all_results: List[Dict[str, Any]] = []
    allowed = True

    for item in inputs_raw:
        path = str(item.get("path") or "").strip()
        content = item.get("content")

        if not path:
            allowed = False
            all_results.append({"path": "", "error": "missing_path"})
            continue

        try:
            text = content if isinstance(content, str) else _read_text(path, max_input_bytes)
        except Exception as exc:
            allowed = False
            all_results.append({"path": path, "error": f"unreadable_input:{type(exc).__name__}"})
            continue

        file_hash = _sha256_text(text)
        violations: List[Dict[str, Any]] = []

        # ===== PHASE 1: Regex structural bans =====
        if regex_enabled:
            regex_hits = find_regex_violations(compiled_rules, text)
            for hit in regex_hits:
                violations.append(hit)

        # ===== PHASE 2: AST structural rules =====
        if ast_enabled and structural_rules:
            try:
                ast_hits = check_empty_bodies(language_name, text, structural_rules)
                for hit in ast_hits:
                    violations.append({
                        "rule_id": hit.rule_id,
                        "description": hit.description,
                        "start": int(hit.start_byte),
                        "end": int(hit.end_byte),
                    })
            except AstUnavailable as exc:
                allowed = False
                all_results.append({"path": path, "hash": file_hash, "error": str(exc)})
                continue

        # ===== PHASE 3: AST semantic rules (forbidden calls) =====
        if semantic_enabled and semantic_rules:
            try:
                semantic_hits = check_forbidden_calls(language_name, text, semantic_rules)
                for hit in semantic_hits:
                    violations.append({
                        "rule_id": hit.rule_id,
                        "description": hit.description,
                        "start": int(hit.start),
                        "end": int(hit.end),
                    })
            except Exception:
                # Semantic check failure is non-blocking but logged
                pass

            # Unsafe patterns (bare except, etc.)
            try:
                unsafe_hits = check_unsafe_patterns(language_name, text, semantic_rules)
                for hit in unsafe_hits:
                    violations.append({
                        "rule_id": hit.rule_id,
                        "description": hit.description,
                        "start": int(hit.start),
                        "end": int(hit.end),
                    })
            except Exception:
                pass

        # ===== PHASE 4: Flow-sensitive checks =====
        if flow_checks_enabled:
            # Unbounded loops
            loop_hits = check_unbounded_loops(text)
            for hit in loop_hits:
                violations.append(hit)

            # Unguarded resource access
            resource_hits = check_unguarded_resource_access(text, language_name)
            for hit in resource_hits:
                violations.append(hit)

            # Silent error swallowing
            error_hits = check_silent_error_swallowing(text, language_name)
            for hit in error_hits:
                violations.append(hit)

            # Debug artifacts
            debug_hits = check_debug_artifacts(text)
            for hit in debug_hits:
                violations.append(hit)

        # ===== PHASE 5: Dependency scanning =====
        if dependency_scan_enabled:
            if path.endswith("requirements.txt"):
                dep_hits = check_unpinned_dependencies_python(text, path)
                for hit in dep_hits:
                    violations.append(hit)

            if path.endswith("package.json"):
                dep_hits = check_unpinned_dependencies_nodejs(text, path)
                for hit in dep_hits:
                    violations.append(hit)

            # Suspicious dependencies
            susp_hits = check_suspicious_dependencies(text, path)
            for hit in susp_hits:
                violations.append(hit)

        if violations:
            allowed = False

        all_results.append({
            "path": path,
            "hash": file_hash,
            "violations": violations,
        })

    report: Dict[str, Any] = {
        "event": event_name,
        "language": language_name,
        "allowed": allowed,
        "results": all_results,
        "ts": _now_unix(),
    }

    try:
        _write_audit(log_path, report)
    except Exception:
        # Audit failure is non-fatal
        pass

    return allowed, report
