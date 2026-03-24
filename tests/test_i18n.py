"""Tests for internationalization."""

import os
from unittest.mock import patch

from multiclaude.i18n import t, _detect_locale, _STRINGS


class TestDetectLocale:
    def test_default_is_english(self):
        with patch.dict(os.environ, {"LANG": "", "LC_ALL": "", "LANGUAGE": ""}):
            assert _detect_locale() == "en"

    def test_chinese_lang(self):
        with patch.dict(os.environ, {"LANG": "zh_CN.UTF-8", "LC_ALL": "", "LANGUAGE": ""}):
            assert _detect_locale() == "zh"

    def test_japanese_lang(self):
        with patch.dict(os.environ, {"LANG": "ja_JP.UTF-8", "LC_ALL": "", "LANGUAGE": ""}):
            assert _detect_locale() == "ja"

    def test_korean_lang(self):
        with patch.dict(os.environ, {"LANG": "ko_KR.UTF-8", "LC_ALL": "", "LANGUAGE": ""}):
            assert _detect_locale() == "ko"

    def test_lc_all_takes_precedence(self):
        with patch.dict(os.environ, {"LANG": "en_US.UTF-8", "LC_ALL": "zh_TW.UTF-8", "LANGUAGE": ""}):
            assert _detect_locale() == "zh"


class TestTranslation:
    def test_english_key(self):
        result = t("total_spend")
        # Default locale — should return something non-empty
        assert result in ("total spend", "总花费", "合計", "총 비용")

    def test_missing_key_returns_key(self):
        result = t("nonexistent_key_xyz")
        assert result == "nonexistent_key_xyz"

    def test_all_keys_have_english(self):
        for key, translations in _STRINGS.items():
            assert "en" in translations, f"Key '{key}' missing English translation"

    def test_all_keys_have_chinese(self):
        for key, translations in _STRINGS.items():
            assert "zh" in translations, f"Key '{key}' missing Chinese translation"

    def test_all_keys_have_japanese(self):
        for key, translations in _STRINGS.items():
            assert "ja" in translations, f"Key '{key}' missing Japanese translation"

    def test_all_keys_have_korean(self):
        for key, translations in _STRINGS.items():
            assert "ko" in translations, f"Key '{key}' missing Korean translation"
