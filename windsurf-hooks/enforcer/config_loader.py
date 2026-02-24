from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict

import yaml


@dataclass(frozen=True)
class EnforcerConfig:
    root_policy: Dict[str, Any]
    language: Dict[str, Any]


class ConfigError(RuntimeError):
    pass


def _read_yaml(path: str) -> Dict[str, Any]:
    try:
        with open(path, "rb") as handle:
            data = yaml.safe_load(handle.read())
    except FileNotFoundError as exc:
        raise ConfigError(f"missing_config:{path}") from exc
    except Exception as exc:
        raise ConfigError(f"unreadable_config:{path}") from exc

    if not isinstance(data, dict):
        raise ConfigError(f"invalid_config_format:{path}")
    return data


def load_config(global_policy_path: str, language_name: str) -> EnforcerConfig:
    # If relative path, resolve it
    if not os.path.isabs(global_policy_path):
        base = os.path.dirname(os.path.abspath(__file__))
        global_policy_path = os.path.join(base, global_policy_path)
    
    root_policy = _read_yaml(global_policy_path)
    base_dir = os.path.dirname(os.path.abspath(global_policy_path))

    registry = root_policy.get("language_registry")
    if not isinstance(registry, dict) or language_name not in registry:
        raise ConfigError("unknown_language")

    language_path = registry[language_name]
    # Resolve relative paths
    if not os.path.isabs(language_path):
        language_path = os.path.join(base_dir, language_path)
    language = _read_yaml(language_path)

    return EnforcerConfig(root_policy=root_policy, language=language)
