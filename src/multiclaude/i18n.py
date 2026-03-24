"""Minimal i18n — detect locale and provide translated strings.

Supports: English (default), Chinese (zh), Japanese (ja), Korean (ko).
Zero config — reads LANG environment variable.
"""

from __future__ import annotations

import os

# String keys → translations
_STRINGS: dict[str, dict[str, str]] = {
    "total_spend": {
        "en": "total spend",
        "zh": "总花费",
        "ja": "合計",
        "ko": "총 비용",
    },
    "today": {
        "en": "today",
        "zh": "今天",
        "ja": "今日",
        "ko": "오늘",
    },
    "this_week": {
        "en": "this week",
        "zh": "本周",
        "ja": "今週",
        "ko": "이번 주",
    },
    "this_month": {
        "en": "this month",
        "zh": "本月",
        "ja": "今月",
        "ko": "이번 달",
    },
    "projected": {
        "en": "projected",
        "zh": "预计月花费",
        "ja": "月間予測",
        "ko": "월 예상",
    },
    "daily_spend": {
        "en": "Daily Spend",
        "zh": "每日花费",
        "ja": "日別コスト",
        "ko": "일별 비용",
    },
    "project": {
        "en": "Project",
        "zh": "项目",
        "ja": "プロジェクト",
        "ko": "프로젝트",
    },
    "cost": {
        "en": "Cost",
        "zh": "花费",
        "ja": "コスト",
        "ko": "비용",
    },
    "trend": {
        "en": "Trend",
        "zh": "趋势",
        "ja": "トレンド",
        "ko": "추세",
    },
    "welcome": {
        "en": "Welcome!",
        "zh": "欢迎！",
        "ja": "ようこそ！",
        "ko": "환영합니다!",
    },
    "no_data_yet": {
        "en": "No Claude Code data found yet.",
        "zh": "暂未发现 Claude Code 数据。",
        "ja": "Claude Code のデータが見つかりません。",
        "ko": "Claude Code 데이터를 찾을 수 없습니다.",
    },
    "run_again": {
        "en": "Once you use Claude Code, run this again to see",
        "zh": "使用 Claude Code 后再次运行即可查看",
        "ja": "Claude Code を使用後、再度実行すると",
        "ko": "Claude Code를 사용한 후 다시 실행하면",
    },
    "where_money_went": {
        "en": "exactly where every dollar went.",
        "zh": "每一分钱花在了哪里。",
        "ja": "すべてのコストの内訳がわかります。",
        "ko": "모든 비용의 내역을 확인할 수 있습니다.",
    },
    "data_from": {
        "en": "Data is read from ~/.claude/projects/",
        "zh": "数据来源：~/.claude/projects/",
        "ja": "データ：~/.claude/projects/",
        "ko": "데이터: ~/.claude/projects/",
    },
    "none": {"en": "none", "zh": "无", "ja": "なし", "ko": "없음"},
    "low": {"en": "low", "zh": "低", "ja": "低", "ko": "낮음"},
    "med": {"en": "med", "zh": "中", "ja": "中", "ko": "중"},
    "high": {"en": "high", "zh": "高", "ja": "高", "ko": "높음"},
    "peak": {"en": "peak", "zh": "峰值", "ja": "最大", "ko": "최대"},
    "on_track": {"en": "On track", "zh": "正常", "ja": "順調", "ko": "정상"},
    "watch_it": {"en": "Watch it", "zh": "注意", "ja": "注意", "ko": "주의"},
    "almost_there": {
        "en": "Almost there",
        "zh": "快超了",
        "ja": "もうすぐ",
        "ko": "거의 초과",
    },
    "over_budget": {
        "en": "Over budget!",
        "zh": "已超预算！",
        "ja": "予算超過！",
        "ko": "예산 초과!",
    },
    "budget": {"en": "Budget", "zh": "预算", "ja": "予算", "ko": "예산"},
    "used": {"en": "Used", "zh": "已用", "ja": "使用済", "ko": "사용"},
    "showing_since": {
        "en": "Showing: since",
        "zh": "显示：自",
        "ja": "表示：",
        "ko": "표시: ",
    },
    "and_more": {"en": "and", "zh": "还有", "ja": "他", "ko": "외"},
    "more": {"en": "more", "zh": "个项目", "ja": "件", "ko": "개"},
}


def _detect_locale() -> str:
    """Detect locale from environment."""
    lang = os.environ.get("LANG", "").lower()
    lc = os.environ.get("LC_ALL", "").lower()
    language = os.environ.get("LANGUAGE", "").lower()

    for val in (lc, lang, language):
        if val.startswith("zh"):
            return "zh"
        if val.startswith("ja"):
            return "ja"
        if val.startswith("ko"):
            return "ko"

    return "en"


_LOCALE = _detect_locale()


def t(key: str) -> str:
    """Get translated string for the current locale."""
    strings = _STRINGS.get(key, {})
    return strings.get(_LOCALE, strings.get("en", key))


def locale() -> str:
    """Return current locale code."""
    return _LOCALE
