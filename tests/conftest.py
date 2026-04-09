"""Shared test fixtures."""

from pathlib import Path

import pytest
import yaml


@pytest.fixture
def tmp_project(tmp_path, monkeypatch):
    """Create a temporary project structure with personas, tasks, and schema."""
    personas_dir = tmp_path / "personas"
    tasks_dir = tmp_path / "tasks"
    runs_dir = tmp_path / "runs"
    db_dir = tmp_path / "db"

    for d in (personas_dir, tasks_dir, runs_dir, db_dir):
        d.mkdir()

    # Write schema
    schema_sql = (Path(__file__).parent.parent / "db" / "schema.sql").read_text()
    (db_dir / "schema.sql").write_text(schema_sql)

    # Write a test persona
    persona = {
        "name": "test-persona",
        "backstory": "A test user.",
        "traits": {
            "search_vs_browse": "search-first",
            "reading_depth": "scans",
            "exploration_strategy": "depth-first",
            "scent_threshold": "high",
            "cognitive_effort": "low",
            "error_recovery": "retries",
            "persistence": "medium",
        },
        "patience_budget": 10,
    }
    (personas_dir / "test-persona.yaml").write_text(yaml.dump(persona))

    # Write a test task
    task = {
        "description": "Find the settings page",
        "start_url": "/settings",
        "success_criteria": {
            "navigation_target": "/settings",
            "interaction_targets": ["Settings button"],
            "completion_signal": "Settings page is visible",
        },
    }
    (tasks_dir / "test-task.yaml").write_text(yaml.dump(task))

    # Write a minimal config
    config = {
        "base_urls": {"production": "https://example.com"},
        "default_env": "production",
    }
    (tmp_path / "ux-agent.config.yaml").write_text(yaml.dump(config))

    # Monkeypatch the config module paths
    import ux_agent.config as cfg
    monkeypatch.setattr(cfg, "PROJECT_DIR", tmp_path)
    monkeypatch.setattr(cfg, "PERSONAS_DIR", personas_dir)
    monkeypatch.setattr(cfg, "TASKS_DIR", tasks_dir)
    monkeypatch.setattr(cfg, "RUNS_DIR", runs_dir)
    monkeypatch.setattr(cfg, "SCHEMA_PATH", db_dir / "schema.sql")
    monkeypatch.setattr(cfg, "CONFIG_PATH", tmp_path / "ux-agent.config.yaml")

    return tmp_path
