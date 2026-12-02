"""Validated response models for Grok's market brief."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Impact = Literal["positive", "negative", "neutral"]
Direction = Literal["up", "down", "sideways"]
Horizon = Literal["24h", "1w"]
Bias = Literal[
    "herding",
    "FOMO",
    "loss aversion",
    "overconfidence",
    "anchoring",
    "recency bias",
    "narrative dominance",
]


def _check_word_limit(value: str, limit: int, field_name: str) -> str:
    """Reject text that exceeds its requested word limit."""
    if len(value.split()) > limit:
        raise ValueError(f"{field_name} must contain at most {limit} words.")
    return value


class StrictModel(BaseModel):
    """Base model that rejects fields outside the documented schema."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NewsItem(StrictModel):
    """One current news item and its market impact."""

    title: str
    summary: str
    impact: Impact
    source: str

    @field_validator("summary")
    @classmethod
    def summary_word_limit(cls, value: str) -> str:
        """Keep each news summary short."""
        return _check_word_limit(value, 25, "News summary")


class MarketMood(StrictModel):
    """Fear/greed score and behavioral-finance observations."""

    fear_greed: int = Field(ge=0, le=100)
    dominant_emotion: str
    biases_detected: list[Bias]
    explanation: str

    @field_validator("explanation")
    @classmethod
    def explanation_word_limit(cls, value: str) -> str:
        """Keep the mood explanation concise."""
        return _check_word_limit(value, 40, "Mood explanation")


class Prediction(StrictModel):
    """A directional forecast with confidence and invalidation condition."""

    asset: str
    direction: Direction
    confidence: int = Field(ge=0, le=100)
    horizon: Horizon
    behavioral_reason: str
    invalidated_if: str

    @field_validator("behavioral_reason")
    @classmethod
    def reason_word_limit(cls, value: str) -> str:
        """Keep behavioral reasoning concise."""
        return _check_word_limit(value, 25, "Behavioral reason")

    @field_validator("invalidated_if")
    @classmethod
    def invalidation_word_limit(cls, value: str) -> str:
        """Keep invalidation conditions concise."""
        return _check_word_limit(value, 20, "Invalidation condition")


class MarketBrief(StrictModel):
    """The complete news, mood, and prediction response."""

    headline: str
    news: list[NewsItem] = Field(max_length=5)
    market_mood: MarketMood
    predictions: list[Prediction] = Field(min_length=1)
