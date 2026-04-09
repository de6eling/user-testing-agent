"""Tests for ux_agent.hooks — action classification and frustration levels."""

from ux_agent.hooks import classify_action, RunHooks
from ux_agent.db import RunDB


class TestClassifyAction:
    def test_known_actions(self):
        assert classify_action("click") == "click"
        assert classify_action("navigate") == "navigate"
        assert classify_action("scroll") == "scroll"
        assert classify_action("done") == "done"
        assert classify_action("log_finding") == "log_finding"

    def test_unknown_action_returns_other(self):
        assert classify_action("unknown_action") == "other"

    def test_go_back_is_navigate(self):
        assert classify_action("go_back") == "navigate"

    def test_select_dropdown_is_click(self):
        assert classify_action("select_dropdown_option") == "click"


class TestFrustrationLevel:
    def test_no_frustration_when_patience_high(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 20)
        hooks = RunHooks(db)
        assert hooks.frustration_level() is None

    def test_moderate_frustration(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        # Use 7 clicks to get to 30% remaining
        for _ in range(7):
            db.log_action("click")
        hooks = RunHooks(db)
        msg = hooks.frustration_level()
        assert msg is not None
        assert "MODERATE" in msg or "HIGH" in msg

    def test_high_frustration(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 10)
        # Use 9 clicks to get to 10% remaining
        for _ in range(9):
            db.log_action("click")
        hooks = RunHooks(db)
        msg = hooks.frustration_level()
        assert msg is not None
        assert "HIGH" in msg

    def test_depleted_frustration(self, tmp_project):
        db = RunDB.create("test-persona", "test-task", "https://example.com", 2)
        db.log_action("click")
        db.log_action("click")
        hooks = RunHooks(db)
        msg = hooks.frustration_level()
        assert "DEPLETED" in msg
