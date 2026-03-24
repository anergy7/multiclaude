"""Tests for cost calculation engine."""

from datetime import datetime, timezone

import pytest

from multiclaude.costs import (
    CostSummary,
    MessageCost,
    ModelCost,
    ProjectCost,
    _calc_cost,
    _parse_project_name,
    summarize_costs,
)


class TestParseProjectName:
    def test_simple_git_path(self):
        assert _parse_project_name("-Users-x-git-melora-web") == "melora-web"

    def test_code_path(self):
        assert _parse_project_name("-Users-x-code-my-app") == "my-app"

    def test_single_segment(self):
        assert _parse_project_name("-Users-x-myproject") == "myproject"

    def test_empty(self):
        assert _parse_project_name("") == "(unknown)"

    def test_dash_only(self):
        assert _parse_project_name("-") == "(unknown)"

    def test_deep_path(self):
        result = _parse_project_name("-Users-x-git-org-frontend")
        assert "frontend" in result


class TestCalcCost:
    def test_opus_pricing(self):
        usage = {
            "input_tokens": 1000,
            "output_tokens": 500,
            "cache_read_input_tokens": 0,
            "cache_creation_input_tokens": 0,
        }
        inp, out, cr, cw, cost = _calc_cost(usage, "claude-opus-4-6")
        assert inp == 1000
        assert out == 500
        assert cr == 0
        assert cw == 0
        # Cost: 1000 * 15/1M + 500 * 75/1M = 0.015 + 0.0375 = 0.0525
        assert abs(cost - 0.0525) < 0.0001

    def test_sonnet_pricing(self):
        usage = {
            "input_tokens": 10000,
            "output_tokens": 1000,
        }
        _, _, _, _, cost = _calc_cost(usage, "claude-sonnet-4-6")
        # 10000 * 3/1M + 1000 * 15/1M = 0.03 + 0.015 = 0.045
        assert abs(cost - 0.045) < 0.0001

    def test_haiku_pricing(self):
        usage = {"input_tokens": 100000, "output_tokens": 10000}
        _, _, _, _, cost = _calc_cost(usage, "claude-haiku-4-5")
        # 100000 * 0.8/1M + 10000 * 4/1M = 0.08 + 0.04 = 0.12
        assert abs(cost - 0.12) < 0.0001

    def test_cache_tokens(self):
        usage = {
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_input_tokens": 100000,
            "cache_creation_input_tokens": 10000,
        }
        _, _, cr, cw, cost = _calc_cost(usage, "claude-opus-4-6")
        assert cr == 100000
        assert cw == 10000
        # 100000 * 1.5/1M + 10000 * 18.75/1M = 0.15 + 0.1875 = 0.3375
        assert abs(cost - 0.3375) < 0.0001

    def test_unknown_model_uses_default(self):
        usage = {"input_tokens": 1000000, "output_tokens": 0}
        _, _, _, _, cost = _calc_cost(usage, "unknown-model-99")
        # Default is Sonnet pricing: 1M * 3/1M = 3.0
        assert abs(cost - 3.0) < 0.01

    def test_empty_usage(self):
        _, _, _, _, cost = _calc_cost({}, "claude-opus-4-6")
        assert cost == 0.0


class TestSummarizeCosts:
    def _make_message(
        self,
        project: str = "test-project",
        model: str = "claude-sonnet-4-6",
        cost: float = 1.0,
        day_offset: int = 0,
    ) -> MessageCost:
        ts = datetime(2026, 3, 24, 12, 0, tzinfo=timezone.utc)
        return MessageCost(
            timestamp=ts,
            project=project,
            model=model,
            input_tokens=1000,
            output_tokens=500,
            cache_read_tokens=0,
            cache_write_tokens=0,
            cost_usd=cost,
        )

    def test_empty_messages(self):
        summary = summarize_costs([])
        assert summary.total_cost == 0.0
        assert summary.total_messages == 0
        assert len(summary.projects) == 0

    def test_single_message(self):
        msgs = [self._make_message(cost=5.0)]
        summary = summarize_costs(msgs)
        assert summary.total_messages == 1
        assert abs(summary.total_cost - 5.0) < 0.01
        assert len(summary.projects) == 1
        assert summary.projects[0].name == "test-project"

    def test_multiple_projects(self):
        msgs = [
            self._make_message(project="alpha", cost=10.0),
            self._make_message(project="beta", cost=5.0),
            self._make_message(project="alpha", cost=3.0),
        ]
        summary = summarize_costs(msgs)
        assert summary.total_messages == 3
        assert abs(summary.total_cost - 18.0) < 0.01
        assert len(summary.projects) == 2
        # Sorted by cost descending
        assert summary.projects[0].name == "alpha"
        assert summary.projects[1].name == "beta"

    def test_model_breakdown(self):
        msgs = [
            self._make_message(model="claude-opus-4-6", cost=10.0),
            self._make_message(model="claude-sonnet-4-6", cost=2.0),
            self._make_message(model="claude-opus-4-6", cost=5.0),
        ]
        summary = summarize_costs(msgs)
        assert len(summary.model_breakdown) == 2
        assert summary.model_breakdown[0].short_name == "Opus"
        assert abs(summary.model_breakdown[0].cost - 15.0) < 0.01

    def test_daily_costs_has_14_entries(self):
        msgs = [self._make_message()]
        summary = summarize_costs(msgs)
        assert len(summary.daily_costs) == 14

    def test_projected_monthly(self):
        summary = CostSummary(
            projects=(),
            total_cost=100.0,
            total_messages=10,
            cost_today=10.0,
            cost_this_week=70.0,
            cost_this_month=100.0,
            daily_costs=tuple(("2026-03-24", 10.0) for _ in range(14)),
        )
        assert abs(summary.projected_monthly - 300.0) < 0.01
        assert abs(summary.daily_average - 10.0) < 0.01


class TestModelCost:
    def test_short_name_opus(self):
        mc = ModelCost(model="claude-opus-4-6", cost=1.0, messages=1, tokens_in=0, tokens_out=0)
        assert mc.short_name == "Opus"

    def test_short_name_sonnet(self):
        mc = ModelCost(model="claude-sonnet-4-5", cost=1.0, messages=1, tokens_in=0, tokens_out=0)
        assert mc.short_name == "Sonnet"

    def test_short_name_haiku(self):
        mc = ModelCost(model="claude-haiku-4-5", cost=1.0, messages=1, tokens_in=0, tokens_out=0)
        assert mc.short_name == "Haiku"


class TestProjectCost:
    def test_immutability(self):
        pc = ProjectCost(
            name="test",
            total_cost=100.0,
            total_messages=10,
            total_tokens_in=1000,
            total_tokens_out=500,
            total_cache_read=0,
            total_cache_write=0,
            models_used=frozenset(["claude-opus-4-6"]),
        )
        with pytest.raises(AttributeError):
            pc.name = "changed"

    def test_total_tokens(self):
        pc = ProjectCost(
            name="test",
            total_cost=0,
            total_messages=0,
            total_tokens_in=1000,
            total_tokens_out=500,
            total_cache_read=200,
            total_cache_write=100,
            models_used=frozenset(),
        )
        assert pc.total_tokens == 1800
