"""Tests for ux_agent.db — RunDB creation, action logging, patience, finalize."""

import sqlite3

from ux_agent.db import RunDB


class TestRunDBCreate:
    def test_creates_run_directory_and_db(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        assert db.db_path.exists()
        assert db.screenshots_dir.exists()
        assert db.patience_budget == 10
        assert db.patience_remaining == 10

    def test_run_meta_row_inserted(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 20)
        conn = sqlite3.connect(str(db.db_path))
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM run_meta WHERE run_id = ?", (db.run_id,)).fetchone()
        conn.close()
        assert row is not None
        assert row["persona_name"] == "test-persona"
        assert row["task_name"] == "test-task"
        assert row["patience_budget"] == 20
        assert row["patience_remaining"] == 20


class TestLogAction:
    def test_increments_step_number(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        step1 = db.log_action("click", tool_name="click_element")
        step2 = db.log_action("scroll", tool_name="scroll_page")
        assert step1 == 1
        assert step2 == 2

    def test_click_costs_patience(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_action("click")
        assert db.patience_remaining == 9

    def test_scroll_is_free(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_action("scroll")
        assert db.patience_remaining == 10

    def test_navigate_costs_patience(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_action("navigate")
        assert db.patience_remaining == 9

    def test_patience_does_not_go_negative(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 1)
        db.log_action("click")
        db.log_action("click")
        assert db.patience_remaining == 0

    def test_action_persisted_to_db(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_action("click", tool_name="click_element", reasoning="testing")
        conn = sqlite3.connect(str(db.db_path))
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM actions WHERE run_id = ?", (db.run_id,)).fetchall()
        conn.close()
        assert len(rows) == 1
        assert rows[0]["action_type"] == "click"
        assert rows[0]["reasoning"] == "testing"


class TestLogFinding:
    def test_finding_persisted(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_action("click")  # step 1
        db.log_finding("confusion", "warning", "Button label unclear")
        conn = sqlite3.connect(str(db.db_path))
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM findings WHERE run_id = ?", (db.run_id,)).fetchall()
        conn.close()
        assert len(rows) == 1
        assert rows[0]["finding_type"] == "confusion"
        assert rows[0]["severity"] == "warning"
        assert rows[0]["description"] == "Button label unclear"


class TestFinalize:
    def test_returns_complete_report_data(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        db.log_action("click")
        db.log_action("navigate")
        db.log_finding("dead-end", "critical", "Page led nowhere")
        data = db.finalize()

        assert data["run_id"] == db.run_id
        assert data["persona"] == "test-persona"
        assert data["task"] == "test-task"
        assert data["patience_budget"] == 10
        assert data["patience_remaining"] == 8
        assert data["findings_count"] == 1
        assert data["outcome"] == "completed"  # patience > 0
        assert data["finished_at"] is not None

    def test_abandoned_when_patience_depleted(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 2)
        db.log_action("click")
        db.log_action("click")
        data = db.finalize()
        assert data["outcome"] == "abandoned"
        assert data["patience_remaining"] == 0
