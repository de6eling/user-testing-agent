"""Configuration loading for ux-agent."""

from pathlib import Path

import yaml


PROJECT_DIR = Path(__file__).resolve().parent.parent
PERSONAS_DIR = PROJECT_DIR / "personas"
TASKS_DIR = PROJECT_DIR / "tasks"
RUNS_DIR = PROJECT_DIR / "runs"
SCHEMA_PATH = PROJECT_DIR / "db" / "schema.sql"
CONFIG_PATH = PROJECT_DIR / "ux-agent.config.yaml"


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f) or {}


def load_persona(name: str) -> dict:
    path = PERSONAS_DIR / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Persona not found: {path}")
    with open(path) as f:
        return yaml.safe_load(f)


def load_task(name: str) -> dict:
    path = TASKS_DIR / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Task not found: {path}")
    with open(path) as f:
        return yaml.safe_load(f)


def list_personas() -> list[str]:
    return sorted(p.stem for p in PERSONAS_DIR.glob("*.yaml"))


def list_tasks() -> list[str]:
    return sorted(t.stem for t in TASKS_DIR.glob("*.yaml"))


def resolve_start_url(task: dict, config: dict, url_override: str | None = None, base_url_override: str | None = None) -> str:
    url = url_override or task.get("start_url", "")
    if not url:
        raise ValueError("No start_url in task file and no --url provided")

    if url.startswith("/"):
        base_url = base_url_override
        if not base_url:
            env = config.get("default_env", "production")
            base_urls = config.get("base_urls", {})
            base_url = base_urls.get(env, "")
        if base_url:
            url = base_url.rstrip("/") + url

    return url


def build_llm(config: dict, llm_override: str | None = None):
    """Build an LLM instance from config or CLI override.

    Override format: "provider/model" e.g. "anthropic/claude-sonnet-4-6"
    """
    if llm_override:
        parts = llm_override.split("/", 1)
        if len(parts) == 2:
            provider, model = parts
        else:
            provider = "anthropic"
            model = parts[0]
    else:
        llm_config = config.get("llm", {})
        provider = llm_config.get("provider", "anthropic")
        model = llm_config.get("model", "claude-sonnet-4-6")

    if provider == "anthropic":
        from browser_use import ChatAnthropic
        return ChatAnthropic(model=model)
    elif provider == "openai":
        from browser_use import ChatOpenAI
        return ChatOpenAI(model=model)
    elif provider == "google":
        from browser_use import ChatGoogle
        return ChatGoogle(model=model)
    elif provider == "ollama":
        from browser_use import ChatOllama
        host = config.get("llm", {}).get("ollama_host", "http://localhost:11434")
        return ChatOllama(model=model, host=host)
    else:
        raise ValueError(f"Unknown LLM provider: {provider}. Use anthropic, openai, google, or ollama.")
