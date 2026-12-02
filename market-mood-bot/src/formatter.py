"""Build readable pandas tables and Telegram-safe HTML."""

from __future__ import annotations

import html
from datetime import datetime

import pandas as pd
from pandas.io.formats.style import Styler

from src.schema import MarketBrief

DISCLAIMER = "Not financial advice. Educational project only."
_IMPACT_ICONS = {"positive": "🟢", "negative": "🔴", "neutral": "⚪"}
_DIRECTION_ICONS = {"up": "▲", "down": "▼", "sideways": "►"}


def escape_html(value: str) -> str:
    """Escape Grok-provided text for Telegram's HTML parser."""
    return html.escape(value, quote=True).replace("&#x27;", "&#39;")


def news_table(brief: MarketBrief) -> pd.DataFrame:
    """Return news as a simple display-ready DataFrame."""
    return pd.DataFrame(
        [item.model_dump() for item in brief.news],
        columns=["title", "summary", "impact", "source"],
    )


def styled_news_table(brief: MarketBrief) -> Styler:
    """Color the impact column in the news table."""
    frame = news_table(brief)

    def impact_style(value: str) -> str:
        """Choose a readable background for a news impact."""
        colors = {"positive": "#dcfce7", "negative": "#fee2e2", "neutral": "#fef9c3"}
        return f"background-color: {colors[value]}"

    return frame.style.map(impact_style, subset=["impact"])


def prediction_table(brief: MarketBrief) -> pd.DataFrame:
    """Return predictions as a display-ready DataFrame."""
    return pd.DataFrame([item.model_dump() for item in brief.predictions])


def styled_prediction_table(brief: MarketBrief) -> Styler:
    """Color prediction rows by direction."""
    frame = prediction_table(brief)

    def row_style(row: pd.Series) -> list[str]:
        """Choose a readable background for a forecast direction."""
        colors = {"up": "#dcfce7", "down": "#fee2e2", "sideways": "#fef9c3"}
        return [f"background-color: {colors[row['direction']]}"] * len(row)

    return frame.style.apply(row_style, axis=1)


def _mood_emoji(score: int) -> str:
    """Map a fear/greed score to a quick visual cue."""
    if score <= 20:
        return "😱"
    if score <= 40:
        return "😟"
    if score <= 60:
        return "😐"
    if score <= 80:
        return "🙂"
    return "🤑"


def _prediction_pre(brief: MarketBrief) -> str:
    """Render predictions as an aligned monospace HTML table."""
    headers = ("Asset", "Dir", "Conf", "Horizon")
    rows = [
        (
            prediction.asset,
            _DIRECTION_ICONS[prediction.direction],
            f"{prediction.confidence}%",
            prediction.horizon,
        )
        for prediction in brief.predictions
    ]
    widths = [
        max(len(headers[index]), *(len(row[index]) for row in rows))
        for index in range(len(headers))
    ]
    lines = [
        "  ".join(value.ljust(widths[index]) for index, value in enumerate(headers)),
        "  ".join("-" * width for width in widths),
    ]
    lines.extend(
        "  ".join(value.ljust(widths[index]) for index, value in enumerate(row))
        for row in rows
    )
    return f"<pre>{escape_html(chr(10).join(lines))}</pre>"


def format_telegram_message(
    brief: MarketBrief, generated_at: datetime | None = None
) -> str:
    """Format the news, mood, and predictions as Telegram HTML."""
    date_label = (generated_at or datetime.now()).strftime("%Y-%m-%d")
    lines = [
        f"<b>📰 Market Mood Bot – {escape_html(date_label)}</b>",
        f"<b>{escape_html(brief.headline)}</b>",
        "",
        "<b>News</b>",
    ]
    for item in brief.news[:5]:
        icon = _IMPACT_ICONS[item.impact]
        lines.append(
            f"{icon} <b>{escape_html(item.title)}</b> — "
            f"{escape_html(item.summary)} "
            f"(<i>{escape_html(item.source)}</i>)"
        )
    mood = brief.market_mood
    lines.extend(
        [
            "",
            (
                f"<b>Mood:</b> {_mood_emoji(mood.fear_greed)} "
                f"{mood.fear_greed}/100 — "
                f"{escape_html(mood.dominant_emotion)}"
            ),
            escape_html(mood.explanation),
            (
                "<b>Biases:</b> "
                + escape_html(", ".join(mood.biases_detected) or "none identified")
            ),
            "",
            "<b>Predictions</b>",
            _prediction_pre(brief),
            "",
            escape_html(DISCLAIMER),
        ]
    )
    return "\n".join(lines)
