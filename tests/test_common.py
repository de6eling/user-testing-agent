"""Tests for scripts.common — action classification and patience costs."""

import sys
import os

# Add scripts to path so we can import common
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from common import classify_action, PATIENCE_COSTS


class TestClassifyAction:
    def test_navigate_tool(self):
        assert classify_action("mcp__chrome__navigate", {}) == "navigate"

    def test_computer_click(self):
        assert classify_action("mcp__computer__computer", {"action": "left_click"}) == "click"

    def test_computer_type(self):
        assert classify_action("mcp__computer__computer", {"action": "type"}) == "type"

    def test_computer_scroll(self):
        assert classify_action("mcp__computer__computer", {"action": "scroll"}) == "scroll"

    def test_computer_screenshot(self):
        assert classify_action("mcp__computer__computer", {"action": "screenshot"}) == "screenshot"

    def test_form_input(self):
        assert classify_action("mcp__chrome__form_input", {}) == "type"

    def test_find(self):
        assert classify_action("mcp__chrome__find", {}) == "find"

    def test_read_page(self):
        assert classify_action("mcp__chrome__read_page", {}) == "read_page"

    def test_unknown_tool(self):
        assert classify_action("some_random_tool", {}) == "other"


class TestPatienceCosts:
    def test_click_costs_one(self):
        assert PATIENCE_COSTS["click"] == 1

    def test_scroll_is_free(self):
        assert PATIENCE_COSTS["scroll"] == 0

    def test_screenshot_is_free(self):
        assert PATIENCE_COSTS["screenshot"] == 0

    def test_navigate_costs_one(self):
        assert PATIENCE_COSTS["navigate"] == 1

    def test_all_costs_are_non_negative(self):
        for action, cost in PATIENCE_COSTS.items():
            assert cost >= 0, f"{action} has negative cost: {cost}"
