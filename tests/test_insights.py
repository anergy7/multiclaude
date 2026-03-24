"""Tests for insights engine."""

from multiclaude.costs import CostSummary, ModelCost, ProjectCost
from multiclaude.insights import generate_insights, _relatable_cost


class TestGenerateInsights:
    def _make_summary(self, **overrides) -> CostSummary:
        defaults = dict(
            projects=(),
            total_cost=1000.0,
            total_messages=100,
            cost_today=50.0,
            cost_this_week=300.0,
            cost_this_month=1000.0,
            daily_costs=tuple(("2026-03-24", 50.0) for _ in range(14)),
            model_breakdown=(
                ModelCost("claude-opus-4-6", 900.0, 80, 10000, 5000),
                ModelCost("claude-sonnet-4-6", 100.0, 20, 5000, 2000),
            ),
            weekday_cost=800.0,
            weekend_cost=200.0,
            weekday_days=10,
            weekend_days=4,
        )
        defaults.update(overrides)
        return CostSummary(**defaults)

    def test_returns_max_3_insights(self):
        summary = self._make_summary()
        insights = generate_insights(summary)
        assert len(insights) <= 3

    def test_model_dominance_insight(self):
        summary = self._make_summary()
        insights = generate_insights(summary)
        assert any("Opus" in i for i in insights)

    def test_no_model_insight_when_balanced(self):
        summary = self._make_summary(
            model_breakdown=(
                ModelCost("claude-opus-4-6", 500.0, 50, 5000, 2500),
                ModelCost("claude-sonnet-4-6", 500.0, 50, 5000, 2500),
            ),
        )
        insights = generate_insights(summary)
        # 50% is not > 60%, so no model dominance insight
        assert not any("accounts for" in i for i in insights)

    def test_weekday_weekend_insight(self):
        summary = self._make_summary(
            weekday_cost=900.0,
            weekend_cost=100.0,
            weekday_days=10,
            weekend_days=4,
        )
        insights = generate_insights(summary)
        # weekday avg = 90, weekend avg = 25, ratio = 3.6x
        assert any("weekday" in i.lower() for i in insights)

    def test_projection_insight(self):
        summary = self._make_summary(
            daily_costs=tuple(("2026-03-24", 100.0) for _ in range(14)),
        )
        insights = generate_insights(summary)
        assert any("pace" in i.lower() for i in insights)

    def test_empty_summary(self):
        summary = self._make_summary(
            total_cost=0.0,
            cost_today=0.0,
            cost_this_week=0.0,
            model_breakdown=(),
        )
        insights = generate_insights(summary)
        assert isinstance(insights, list)


class TestRelatableCost:
    def test_high_cost(self):
        result = _relatable_cost(12000)
        assert "car" in result.lower() or "$" in result

    def test_medium_cost(self):
        result = _relatable_cost(3000)
        assert "coffee" in result.lower() or "netflix" in result.lower()

    def test_low_cost(self):
        result = _relatable_cost(15)
        assert "lunch" in result.lower() or "latte" in result.lower()

    def test_very_low_cost(self):
        result = _relatable_cost(0.5)
        assert result == ""
