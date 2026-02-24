from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, List, Pattern, Tuple


@dataclass(frozen=True)
class CompiledRule:
    rule_id: str
    description: str
    pattern: Pattern[str]


def compile_regex_rules(rules: Iterable[dict]) -> List[CompiledRule]:
    compiled: List[CompiledRule] = []
    for item in rules:
        rule_id = str(item.get("id", "")).strip()
        description = str(item.get("description", "")).strip()
        pattern_text = str(item.get("pattern", "")).strip()

        if not rule_id or not pattern_text:
            raise ValueError("invalid_rule_definition")

        try:
            pattern = re.compile(pattern_text)
        except re.error as exc:
            raise ValueError(f"invalid_regex:{rule_id}") from exc

        compiled.append(CompiledRule(rule_id=rule_id, description=description, pattern=pattern))
    return compiled


def find_regex_violations(compiled: List[CompiledRule], text: str) -> List[dict]:
    violations: List[dict] = []
    for rule in compiled:
        for match in rule.pattern.finditer(text):
            start = match.start()
            end = match.end()
            violations.append(
                {
                    "rule_id": rule.rule_id,
                    "description": rule.description,
                    "start": start,
                    "end": end,
                }
            )
    return violations
