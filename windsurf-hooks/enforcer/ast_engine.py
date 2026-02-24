from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


class AstUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class AstViolation:
    rule_id: str
    description: str
    start_byte: int
    end_byte: int


def _load_tree_sitter(language_name: str):
    try:
        from tree_sitter_languages import get_language
    except Exception as exc:
        raise AstUnavailable("tree_sitter_languages_unavailable") from exc

    try:
        return get_language(language_name)
    except Exception as exc:
        raise AstUnavailable(f"tree_sitter_language_unavailable:{language_name}") from exc


def _parse(language_name: str, source_bytes: bytes):
    try:
        from tree_sitter import Parser
    except ImportError as exc:
        raise AstUnavailable("tree_sitter_unavailable") from exc

    lang = _load_tree_sitter(language_name)
    parser = Parser()
    parser.set_language(lang)
    return parser.parse(source_bytes)


def _node_text(source: bytes, node) -> bytes:
    return source[node.start_byte : node.end_byte]


def _is_only_whitespace_or_comments(source: bytes, node) -> bool:
    snippet = _node_text(source, node)
    stripped = snippet.strip()
    return len(stripped) == 0


def check_empty_bodies(language_name: str, source_text: str, structural_rules: List[Dict[str, Any]]) -> List[AstViolation]:
    source_bytes = source_text.encode("utf-8", errors="strict")
    tree = _parse(language_name, source_bytes)
    root = tree.root_node

    desired_kinds = {str(rule.get("kind")): rule for rule in structural_rules if "kind" in rule and "id" in rule}
    if not desired_kinds:
        return []

    violations: List[AstViolation] = []

    def walk(node):
        for child in node.children:
            walk(child)

        node_type = node.type

        if "empty_function_body" in desired_kinds:
            if node_type in {"function_definition", "function_declaration", "function_item", "function"}:
                body = None
                for child in node.children:
                    if child.type in {"block", "compound_statement", "statement_block", "function_body"}:
                        body = child
                        break
                if body is not None and _is_only_whitespace_or_comments(source_bytes, body) is False:
                    text = _node_text(source_bytes, body).strip()
                    if text in {b"{}", b"{\n}", b"{\r\n}", b"{\n\n}"}:
                        rule = desired_kinds["empty_function_body"]
                        violations.append(
                            AstViolation(
                                rule_id=str(rule["id"]),
                                description="empty function body",
                                start_byte=body.start_byte,
                                end_byte=body.end_byte,
                            )
                        )

        if "empty_method_body" in desired_kinds:
            if node_type in {"method_declaration", "method_definition"}:
                body = None
                for child in node.children:
                    if child.type in {"block", "compound_statement", "statement_block"}:
                        body = child
                        break
                if body is not None:
                    text = _node_text(source_bytes, body).strip()
                    if text in {b"{}", b"{\n}", b"{\r\n}", b"{\n\n}"}:
                        rule = desired_kinds["empty_method_body"]
                        violations.append(
                            AstViolation(
                                rule_id=str(rule["id"]),
                                description="empty method body",
                                start_byte=body.start_byte,
                                end_byte=body.end_byte,
                            )
                        )

    walk(root)
    return violations
