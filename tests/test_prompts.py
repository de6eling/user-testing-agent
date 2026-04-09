"""Tests for ux_agent.prompts — system prompt generation."""

from ux_agent.prompts import build_system_prompt, TRAIT_BEHAVIORS


class TestBuildSystemPrompt:
    def _make_persona(self, **overrides):
        base = {
            "name": "Test User",
            "backstory": "A test backstory.",
            "traits": {
                "search_vs_browse": "search-first",
                "reading_depth": "scans",
                "exploration_strategy": "depth-first",
                "scent_threshold": "high",
                "cognitive_effort": "low",
                "error_recovery": "retries",
                "persistence": "medium",
            },
        }
        base.update(overrides)
        return base

    def _make_task(self, **overrides):
        base = {
            "description": "Find the settings page",
            "success_criteria": {
                "navigation_target": "/settings",
                "interaction_targets": ["Settings button"],
                "completion_signal": "Settings page is visible",
            },
        }
        base.update(overrides)
        return base

    def test_includes_persona_name(self):
        prompt = build_system_prompt(self._make_persona(), self._make_task(), 10)
        assert "Test User" in prompt

    def test_includes_backstory(self):
        prompt = build_system_prompt(self._make_persona(), self._make_task(), 10)
        assert "A test backstory." in prompt

    def test_includes_patience_budget(self):
        prompt = build_system_prompt(self._make_persona(), self._make_task(), 25)
        assert "25" in prompt

    def test_includes_task_description(self):
        prompt = build_system_prompt(self._make_persona(), self._make_task(), 10)
        assert "Find the settings page" in prompt

    def test_includes_trait_behaviors(self):
        prompt = build_system_prompt(self._make_persona(), self._make_task(), 10)
        # search-first should produce the right behavior text
        assert "search bar immediately" in prompt

    def test_includes_success_criteria(self):
        prompt = build_system_prompt(self._make_persona(), self._make_task(), 10)
        assert "/settings" in prompt
        assert "Settings button" in prompt

    def test_all_traits_have_behaviors(self):
        """Every trait value referenced in test personas should have a behavior mapping."""
        for trait_name, values in TRAIT_BEHAVIORS.items():
            for value_name, behavior_text in values.items():
                assert len(behavior_text) > 10, f"Empty behavior for {trait_name}.{value_name}"

    def test_empty_traits_still_produces_prompt(self):
        persona = self._make_persona(traits={})
        prompt = build_system_prompt(persona, self._make_task(), 10)
        assert "Usability Test Participant" in prompt

    def test_missing_success_criteria_has_fallback(self):
        task = self._make_task(success_criteria={})
        prompt = build_system_prompt(self._make_persona(), task, 10)
        assert "Complete the task as described" in prompt
