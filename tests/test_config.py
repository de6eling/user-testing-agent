"""Tests for ux_agent.config — loading, validation, URL resolution."""

import pytest

from ux_agent.config import (
    load_config,
    load_persona,
    load_task,
    list_personas,
    list_tasks,
    resolve_start_url,
    build_llm,
)


class TestLoadConfig:
    def test_loads_yaml(self, tmp_project):
        config = load_config()
        assert config["default_env"] == "production"
        assert "production" in config["base_urls"]

    def test_returns_empty_dict_when_missing(self, tmp_project, monkeypatch):
        import ux_agent.config as cfg
        monkeypatch.setattr(cfg, "CONFIG_PATH", tmp_project / "nonexistent.yaml")
        assert load_config() == {}


class TestLoadPersona:
    def test_loads_existing_persona(self, tmp_project):
        persona = load_persona("test-persona")
        assert persona["name"] == "test-persona"
        assert "traits" in persona
        assert persona["patience_budget"] == 10

    def test_raises_on_missing_persona(self, tmp_project):
        with pytest.raises(FileNotFoundError, match="Persona not found"):
            load_persona("nonexistent-persona")


class TestLoadTask:
    def test_loads_existing_task(self, tmp_project):
        task = load_task("test-task")
        assert task["description"] == "Find the settings page"
        assert "success_criteria" in task

    def test_raises_on_missing_task(self, tmp_project):
        with pytest.raises(FileNotFoundError, match="Task not found"):
            load_task("nonexistent-task")


class TestListPersonasAndTasks:
    def test_list_personas(self, tmp_project):
        assert "test-persona" in list_personas()

    def test_list_tasks(self, tmp_project):
        assert "test-task" in list_tasks()


class TestResolveStartUrl:
    def test_absolute_url_passthrough(self, tmp_project):
        task = {"start_url": "https://example.com/page"}
        url = resolve_start_url(task, {})
        assert url == "https://example.com/page"

    def test_relative_url_with_config_base(self, tmp_project):
        task = {"start_url": "/settings"}
        config = {
            "default_env": "production",
            "base_urls": {"production": "https://myapp.com"},
        }
        url = resolve_start_url(task, config)
        assert url == "https://myapp.com/settings"

    def test_url_override_takes_priority(self, tmp_project):
        task = {"start_url": "/old"}
        url = resolve_start_url(task, {}, url_override="https://override.com/new")
        assert url == "https://override.com/new"

    def test_base_url_override(self, tmp_project):
        task = {"start_url": "/page"}
        config = {"base_urls": {"production": "https://default.com"}, "default_env": "production"}
        url = resolve_start_url(task, config, base_url_override="https://staging.com")
        assert url == "https://staging.com/page"

    def test_raises_when_no_url(self, tmp_project):
        with pytest.raises(ValueError, match="No start_url"):
            resolve_start_url({}, {})


class TestBuildLlm:
    def test_unknown_provider_raises(self, tmp_project):
        with pytest.raises(ValueError, match="Unknown LLM provider"):
            build_llm({}, llm_override="fake_provider/fake_model")
