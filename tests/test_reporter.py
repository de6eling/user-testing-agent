"""Tests for ux_agent.reporter — report generation."""

import json

from ux_agent.db import RunDB
from ux_agent.reporter import generate_reports


class TestGenerateReports:
    def test_creates_json_and_markdown(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_action("click", reasoning="Clicked the button")
        db.log_finding("confusion", "warning", "Label unclear")

        report_path = generate_reports(db)

        assert report_path.exists()
        assert report_path.suffix == ".md"
        assert (db.run_dir / "report.json").exists()

    def test_markdown_contains_metadata(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_action("click")
        report_path = generate_reports(db)
        content = report_path.read_text()

        assert "test-persona" in content
        assert "test-task" in content
        assert "https://example.com" in content

    def test_markdown_contains_findings(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_finding("dead-end", "critical", "Hit a wall")
        report_path = generate_reports(db)
        content = report_path.read_text()

        assert "dead-end" in content
        assert "critical" in content
        assert "Hit a wall" in content

    def test_json_report_is_valid(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_action("navigate")
        generate_reports(db)

        with open(db.run_dir / "report.json") as f:
            data = json.load(f)

        assert data["run_id"] == db.run_id
        assert isinstance(data["actions"], list)
        assert isinstance(data["findings"], list)
