"""Tests for the windsurf enforcer system."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest


@pytest.fixture
def enforcer_bin():
    """Get the path to the enforcer binary."""
    base = Path(__file__).parent.parent
    return base / "windsurf-hooks" / "enforcer" / "bin" / "windsurf-enforce"


@pytest.fixture
def policy_path():
    """Get the policy.yaml path."""
    base = Path(__file__).parent.parent
    return base / "windsurf-hooks" / "enforcer" / "etc" / "windsurf" / "enforcer" / "policy.yaml"


@pytest.fixture
def enforcer_env(enforcer_bin):
    """Set up environment for enforcer."""
    env = os.environ.copy()
    base = enforcer_bin.parent.parent
    env["PYTHONPATH"] = f"{base}:{env.get('PYTHONPATH', '')}"
    return env


class TestPythonEnforcement:
    """Test Python enforcement rules."""

    def test_not_implemented_blocked(self, enforcer_bin, enforcer_env):
        """NotImplementedError should be blocked."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "python",
            "inputs": [
                {
                    "path": "/tmp/test.py",
                    "content": "def compute():\n    raise NotImplementedError\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0, "Should block NotImplementedError"
        output = json.loads(result.stdout)
        assert not output["allowed"]
        assert len(output["report"]["results"][0]["violations"]) > 0

    def test_todo_comment_blocked(self, enforcer_bin, enforcer_env):
        """TODO comments should be blocked."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "python",
            "inputs": [
                {
                    "path": "/tmp/test.py",
                    "content": "def compute():\n    # TODO: implement this\n    pass\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]

    def test_valid_python_allowed(self, enforcer_bin, enforcer_env):
        """Valid Python code should be allowed."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "python",
            "inputs": [
                {
                    "path": "/tmp/test.py",
                    "content": "def compute(x):\n    return x * 2\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode == 0
        output = json.loads(result.stdout)
        assert output["allowed"]


class TestJavaScriptEnforcement:
    """Test JavaScript enforcement rules."""

    def test_not_implemented_error_blocked(self, enforcer_bin, enforcer_env):
        """throw new Error('Not implemented') should be blocked."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "javascript",
            "inputs": [
                {
                    "path": "/tmp/test.js",
                    "content": "function parse() { throw new Error('Not implemented'); }\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]

    def test_fixme_comment_blocked(self, enforcer_bin, enforcer_env):
        """FIXME comments should be blocked."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "javascript",
            "inputs": [
                {
                    "path": "/tmp/test.js",
                    "content": "function parse() {\n  // FIXME: implement parsing\n  return null;\n}\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0


class TestTypeScriptEnforcement:
    """Test TypeScript enforcement rules."""

    def test_null_return_blocked(self, enforcer_bin, enforcer_env):
        """Returning null should be blocked."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "typescript",
            "inputs": [
                {
                    "path": "/tmp/test.ts",
                    "content": "export function loadConfig(): Record<string, unknown> { return null; }\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]

    def test_valid_typescript_allowed(self, enforcer_bin, enforcer_env):
        """Valid TypeScript code should be allowed."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "typescript",
            "inputs": [
                {
                    "path": "/tmp/test.ts",
                    "content": "export function loadConfig(path: string): any { return {}; }\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode == 0
        output = json.loads(result.stdout)
        assert output["allowed"]


class TestRustEnforcement:
    """Test Rust enforcement rules."""

    def test_todo_macro_blocked(self, enforcer_bin, enforcer_env):
        """todo!() macro should be blocked."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "rust",
            "inputs": [
                {
                    "path": "/tmp/test.rs",
                    "content": "pub fn parse_port(text: &str) -> u16 { todo!() }\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]

    def test_unimplemented_macro_blocked(self, enforcer_bin, enforcer_env):
        """unimplemented!() macro should be blocked."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "rust",
            "inputs": [
                {
                    "path": "/tmp/test.rs",
                    "content": "pub fn parse_port(text: &str) -> u16 { unimplemented!() }\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]


class TestPayloadValidation:
    """Test payload validation."""

    def test_empty_input_rejected(self, enforcer_bin, enforcer_env):
        """Empty stdin should be rejected."""
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=b"",
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]

    def test_invalid_json_rejected(self, enforcer_bin, enforcer_env):
        """Invalid JSON should be rejected."""
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=b"not valid json",
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]

    def test_wrong_event_rejected(self, enforcer_bin, enforcer_env):
        """Wrong event type should be rejected."""
        payload = {
            "event": "wrong_event",
            "tier": "enterprise",
            "language": "python",
            "inputs": [{"path": "/tmp/test.py", "content": "x = 1\n"}],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0

    def test_unknown_tier_rejected(self, enforcer_bin, enforcer_env):
        """Unknown tier should be rejected."""
        payload = {
            "event": "post_generate",
            "tier": "unknown_tier",
            "language": "python",
            "inputs": [{"path": "/tmp/test.py", "content": "x = 1\n"}],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]

    def test_unknown_language_rejected(self, enforcer_bin, enforcer_env):
        """Unknown language should be rejected."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "unknown_lang",
            "inputs": [{"path": "/tmp/test.py", "content": "x = 1\n"}],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]


class TestMultipleLanguages:
    """Test enforcement across multiple languages."""

    def test_go_enforcement(self, enforcer_bin, enforcer_env):
        """Test Go enforcement."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "go",
            "inputs": [
                {
                    "path": "/tmp/test.go",
                    "content": 'func Enabled() bool { return false }\n',
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        assert result.returncode != 0
        output = json.loads(result.stdout)
        assert not output["allowed"]

    def test_java_enforcement(self, enforcer_bin, enforcer_env):
        """Test Java enforcement."""
        payload = {
            "event": "post_generate",
            "tier": "enterprise",
            "language": "java",
            "inputs": [
                {
                    "path": "/tmp/Test.java",
                    "content": "public int size() { return 0; }\n",
                }
            ],
        }
        
        result = subprocess.run(
            [str(enforcer_bin), "post"],
            input=json.dumps(payload).encode(),
            capture_output=True,
            env=enforcer_env,
        )
        
        # May not block simple return 0 without context, but should handle gracefully
        output = json.loads(result.stdout)
        assert "allowed" in output


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
