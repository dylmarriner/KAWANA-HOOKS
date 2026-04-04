#!/usr/bin/env python3
"""pre_user_prompt_gate: Intent detection and plan reference extraction.

Phase 1 of the hook pipeline (ATLAS-GATE model):
- Detect mutation intent (code write) with confidence scoring
- Detect read-only intent to skip plan requirements
- Extract plan references (hash or alias) from prompt
- Emit structured markers to conversation context

Invariant:
- Never validate BLAKE3 hashes (ATLAS-GATE does)
- Never compute BLAKE3 (Windsurf is pass-through only)
- Annotation only: emit intent/plan markers
- No blocking on missing plans (ATLAS enforcement is upstream)
"""

import json
import re
import sys
from typing import Optional, Tuple

# --------------------------------------------------------------------------
# Pre-compiled keyword patterns (compiled once at module load, not per call)
# --------------------------------------------------------------------------

_MUTATION_PATTERNS = re.compile(
    r"\b(?:"
    r"implement|write|generate|edit|refactor|add|create|patch|modify|change|update|"
    r"delete|remove|fix|replace|rename|move|merge|split|migrate|deploy|configure|"
    r"setup|install|upgrade|downgrade|convert|transform|rewrite|restructure|"
    r"override|extend|inject|insert|append|prepend"
    r")\b",
    re.IGNORECASE,
)

_READONLY_PATTERNS = re.compile(
    r"\b(?:"
    r"explain|show|list|describe|what|why|how|find|search|debug|trace|"
    r"read|view|display|print|check|verify|validate|compare|diff|"
    r"inspect|analyze|audit|review|summarize|count|measure"
    r")\b",
    re.IGNORECASE,
)

_PLAN_REF_PATTERNS = [
    re.compile(r"plan\s*=\s*([a-zA-Z0-9_\-\.]+)"),
    re.compile(r"plan\s*:\s*([a-zA-Z0-9_\-\.]+)"),
    re.compile(r"/docs/plans/([a-zA-Z0-9_\-]+)\.md"),
    re.compile(r"\.kaiza/plans/([a-zA-Z0-9_\-]+)"),
]


def detect_intent(prompt: str) -> Tuple[str, float]:
    """Classify intent as mutation, readonly, or ambiguous with confidence.

    Returns (intent, confidence) where intent is one of:
      'mutation'  — user wants to change code
      'readonly'  — user wants to inspect/understand code
      'ambiguous' — cannot determine
    """
    if not prompt or not prompt.strip():
        return "ambiguous", 0.0

    has_mutation = bool(_MUTATION_PATTERNS.search(prompt))
    has_readonly = bool(_READONLY_PATTERNS.search(prompt))

    if has_mutation and not has_readonly:
        return "mutation", 0.95
    if has_mutation and has_readonly:
        # Both present — mutation takes priority but lower confidence
        return "mutation", 0.6
    if has_readonly and not has_mutation:
        return "readonly", 0.9
    return "ambiguous", 0.0


def extract_plan_reference(prompt: str) -> Optional[str]:
    """Extract plan reference (hash or alias) from prompt.

    Supports:
    - Full BLAKE3 hash: plan=abc123... (64 hex chars)
    - Friendly alias: plan: auth-refactor, plan=auth-refactor
    - Path hint: /docs/plans/auth-refactor.md (extracted as alias)
    - Kaiza path: .kaiza/plans/<name>

    Returns: hash/alias string, or None if not found.
    Note: We never validate the hash; ATLAS-GATE does.
    """
    for pattern in _PLAN_REF_PATTERNS:
        m = pattern.search(prompt)
        if m:
            return m.group(1)
    return None


def main():
    """Extract intent and plan reference from prompt."""
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        sys.exit(1)

    prompt = (payload.get("tool_info") or {}).get("prompt", "") or ""

    intent, confidence = detect_intent(prompt)
    plan_ref = extract_plan_reference(prompt)

    output = {
        "intent": intent,
        "confidence": confidence,
        "mutation_requested": intent == "mutation",
    }

    if plan_ref:
        output["plan_reference"] = plan_ref
        output["conversation_context_marker"] = f"ATLAS_PLAN_REQUESTED={plan_ref}"
    elif intent == "mutation":
        output["plan_reference"] = None
        output["conversation_context_marker"] = "ATLAS_MUTATION_NO_PLAN"

    print(json.dumps(output))
    sys.exit(0)


if __name__ == "__main__":
    main()
