"""Tests for CLI output formatting."""

from multiclaude.cli import _cost, _bar, _spark, _cost_color, _colored_spark


class TestCostFormatting:
    def test_zero(self):
        assert _cost(0) == "—"

    def test_tiny(self):
        assert _cost(0.001) == "$0.0010"

    def test_small(self):
        assert _cost(5.50) == "$5.50"

    def test_medium(self):
        assert _cost(150.3) == "$150.3"

    def test_large(self):
        assert _cost(5000) == "$5,000"


class TestBar:
    def test_full(self):
        bar = _bar(100, 100, 10)
        assert bar == "██████████"

    def test_half(self):
        bar = _bar(50, 100, 10)
        assert bar == "█████░░░░░"

    def test_zero(self):
        bar = _bar(0, 100, 10)
        assert bar == "░░░░░░░░░░"

    def test_zero_total(self):
        bar = _bar(50, 0, 10)
        assert bar == "░░░░░░░░░░"


class TestSparkline:
    def test_empty(self):
        result = _spark([], 5)
        assert len(result) == 0  # empty list = empty string

    def test_all_zeros(self):
        result = _spark([0, 0, 0], 5)
        assert "░" in result

    def test_ascending(self):
        result = _spark([1, 2, 3, 4, 5], 5)
        # Should be ascending blocks
        assert len(result) == 5

    def test_truncation(self):
        result = _spark([1, 2, 3, 4, 5, 6, 7], 3)
        assert len(result) == 3  # only last 3


class TestCostColor:
    def test_zero_is_dim(self):
        assert _cost_color(0) == "dim"

    def test_low_is_green(self):
        assert _cost_color(15) == "green"

    def test_medium_is_yellow(self):
        assert _cost_color(75) == "yellow"

    def test_high_is_red(self):
        assert _cost_color(200) == "bright_red"

    def test_extreme_is_bold_red(self):
        assert _cost_color(600) == "bold red"
