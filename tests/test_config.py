# tests/test_config.py
import os
import textwrap
import pytest
from config import load_config


def write_config(tmp_path, body):
    p = tmp_path / "config.yaml"
    p.write_text(textwrap.dedent(body))
    return p


def test_load_config_reads_provider_and_model(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "k")
    p = write_config(tmp_path, """
        provider: openai
        model: gpt-4o
        base_url: null
        api_key_env: LLM_API_KEY
    """)
    cfg = load_config(p)
    assert cfg["provider"] == "openai"
    assert cfg["model"] == "gpt-4o"
    assert cfg["base_url"] is None
    assert cfg["api_key_env"] == "LLM_API_KEY"


def test_load_config_rejects_unknown_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("K", "x")
    p = write_config(tmp_path, """
        provider: banana
        model: x
        base_url: null
        api_key_env: K
    """)
    with pytest.raises(ValueError, match="provider"):
        load_config(p)


def test_load_config_requires_api_key_in_env(tmp_path, monkeypatch):
    monkeypatch.delenv("MY_KEY", raising=False)
    p = write_config(tmp_path, """
        provider: anthropic
        model: claude
        base_url: null
        api_key_env: MY_KEY
    """)
    with pytest.raises(EnvironmentError, match="MY_KEY"):
        load_config(p)


def test_load_config_defaults_mock_endpoints_to_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("K", "x")
    p = write_config(tmp_path, """
        provider: openai
        model: gpt-4o
        base_url: null
        api_key_env: K
    """)
    cfg = load_config(p)
    assert cfg["mock_endpoints"] == []
