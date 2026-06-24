# config.py
import os

import yaml

_VALID_PROVIDERS = {"openai", "anthropic", "openrouter"}


def load_config(path) -> dict:
    """Load + validate config.yaml.

    The API key is read from the env var named in `api_key_env` — never from disk.
    """
    with open(path) as f:
        cfg = yaml.safe_load(f)

    provider = cfg.get("provider")
    if provider not in _VALID_PROVIDERS:
        raise ValueError(
            f"provider must be one of {sorted(_VALID_PROVIDERS)}, got {provider!r}"
        )

    key_env = cfg.get("api_key_env")
    if not key_env:
        raise ValueError("api_key_env must be set in config")
    if key_env not in os.environ:
        raise EnvironmentError(
            f"API key env var {key_env!r} (from config api_key_env) is not set"
        )

    cfg.setdefault("base_url", None)
    cfg.setdefault("mock_endpoints", [])
    return cfg
