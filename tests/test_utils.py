"""Tests for utility functions."""

from datetime import datetime, timedelta

from fastbrn.utils import (
    format_relative_date,
    truncate_content,
)


class TestTruncateContent:
    def test_short_content(self):
        result = truncate_content("Short text", max_length=100)
        assert result == "Short text"

    def test_long_content(self):
        content = "A" * 150
        result = truncate_content(content, max_length=100)
        assert len(result) == 100
        assert result.endswith("...")

    def test_newlines_replaced(self):
        result = truncate_content("Line 1\nLine 2\nLine 3")
        assert "\n" not in result
        assert result == "Line 1 Line 2 Line 3"


class TestFormatRelativeDate:
    def test_just_now(self):
        result = format_relative_date(datetime.now())
        assert result == "just now"

    def test_minutes_ago(self):
        dt = datetime.now() - timedelta(minutes=5)
        result = format_relative_date(dt)
        assert result == "5 minutes ago"

    def test_one_minute_ago(self):
        dt = datetime.now() - timedelta(minutes=1)
        result = format_relative_date(dt)
        assert result == "1 minute ago"

    def test_hours_ago(self):
        dt = datetime.now() - timedelta(hours=3)
        result = format_relative_date(dt)
        assert result == "3 hours ago"

    def test_one_hour_ago(self):
        dt = datetime.now() - timedelta(hours=1)
        result = format_relative_date(dt)
        assert result == "1 hour ago"

    def test_yesterday(self):
        dt = datetime.now() - timedelta(days=1)
        result = format_relative_date(dt)
        assert result == "yesterday"

    def test_days_ago(self):
        dt = datetime.now() - timedelta(days=4)
        result = format_relative_date(dt)
        assert result == "4 days ago"

    def test_old_date(self):
        dt = datetime.now() - timedelta(days=30)
        result = format_relative_date(dt)
        assert result == dt.strftime("%Y-%m-%d")
