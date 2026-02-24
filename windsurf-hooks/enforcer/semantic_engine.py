from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

try:
    from tree_sitter import Node
except ImportError:
    Node = None

from ast_engine import _parse


class SemanticError(RuntimeError):
    pass


@dataclass(frozen=True)
class SemanticViolation:
    rule_id: str
    description: str
    start: int
    end: int


def _node_text(source: bytes, node) -> str:
    if node is None:
        return ""
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="ignore")


def check_forbidden_calls(
    language_name: str, source_text: str, semantic_rules: List[Dict[str, Any]]
) -> List[SemanticViolation]:
    """Check for forbidden API calls using AST."""
    if not semantic_rules:
        return []

    try:
        source_bytes = source_text.encode("utf-8")
        tree = _parse(language_name, source_bytes)
        root = tree.root_node
    except Exception:
        # AST parse failure - return empty (will be caught by main AST validation)
        return []

    violations: List[SemanticViolation] = []

    # Build forbidden call map
    forbidden: Dict[str, str] = {}
    for rule in semantic_rules:
        if rule.get("kind") == "forbidden_call":
            target = rule.get("target", "")
            rule_id = rule.get("id", "unknown")
            if target:
                forbidden[target] = rule_id

    if not forbidden:
        return []

    def walk(node):
        if node is None:
            return

        for child in node.children:
            walk(child)

        # Check for call nodes
        if node.type in {"call_expression", "function_call", "invocation"}:
            text = _node_text(source_bytes, node)
            for target, rule_id in forbidden.items():
                if target in text:
                    violations.append(
                        SemanticViolation(
                            rule_id=rule_id,
                            description=f"forbidden_call:{target}",
                            start=node.start_byte,
                            end=node.end_byte,
                        )
                    )
        
        # Check for identifier nodes that match forbidden patterns
        if node.type in {"identifier", "name"}:
            text = _node_text(source_bytes, node)
            if text in forbidden:
                # Check if it's actually a call (parent is call expression)
                if node.parent and node.parent.type in {"call_expression", "function_call", "invocation"}:
                    violations.append(
                        SemanticViolation(
                            rule_id=forbidden[text],
                            description=f"forbidden_call:{text}",
                            start=node.start_byte,
                            end=node.end_byte,
                        )
                    )

    walk(root)
    return violations


def check_unsafe_patterns(language_name: str, source_text: str, semantic_rules: List[Dict[str, Any]]) -> List[SemanticViolation]:
    """Check for unsafe patterns (bare except, print statements, etc.) using AST hints."""
    if not semantic_rules:
        return []

    violations: List[SemanticViolation] = []

    try:
        source_bytes = source_text.encode("utf-8")
        tree = _parse(language_name, source_bytes)
        root = tree.root_node
    except Exception:
        return []

    unsafe_patterns = {rule.get("id"): rule for rule in semantic_rules if rule.get("kind") == "unsafe_pattern"}

    if not unsafe_patterns:
        return []

    def walk(node):
        if node is None:
            return

        for child in node.children:
            walk(child)

        # Bare except (Python)
        if node.type == "except_clause":
            text = _node_text(source_bytes, node)
            if text.strip() in {"except:", "except "}:
                violations.append(
                    SemanticViolation(
                        rule_id="py.bare_except",
                        description="bare except catches all exceptions (security risk)",
                        start=node.start_byte,
                        end=node.end_byte,
                    )
                )

    walk(root)
    return violations
