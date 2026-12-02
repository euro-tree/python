"""Append predictions and score completed horizons with Yahoo Finance data."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from src.config import PREDICTIONS_PATH
from src.schema import MarketBrief

LOG_COLUMNS = ["generated_at", "asset", "direction", "confidence", "horizon"]


def append_predictions(
    brief: MarketBrief, path: Path = PREDICTIONS_PATH
) -> pd.DataFrame:
    """Append one run's predictions to the CSV log."""
    path.parent.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = [
        {
            "generated_at": generated_at,
            "asset": item.asset,
            "direction": item.direction,
            "confidence": item.confidence,
            "horizon": item.horizon,
        }
        for item in brief.predictions
    ]
    frame = pd.DataFrame(rows, columns=LOG_COLUMNS)
    frame.to_csv(path, mode="a", header=not path.exists() or path.stat().st_size == 0, index=False)
    return frame


def score_predictions(path: Path = PREDICTIONS_PATH) -> pd.DataFrame:
    """Compare due forecasts with daily adjusted closes from Yahoo Finance."""
    if not path.exists() or path.stat().st_size == 0:
        raise FileNotFoundError(f"No prediction log found at {path}. Run the logging cell first.")

    log = pd.read_csv(path)
    if log.empty:
        return _scored_frame(log)
    log["generated_at"] = pd.to_datetime(log["generated_at"], utc=True)
    now = datetime.now(timezone.utc)
    today = now.date()
    scored: list[dict[str, object]] = []

    from yfinance import Ticker

    for asset, asset_rows in log.groupby("asset"):
        first_date = asset_rows["generated_at"].min().date() - timedelta(days=10)
        history = Ticker(str(asset)).history(
            start=first_date.isoformat(),
            end=(today + timedelta(days=2)).isoformat(),
            interval="1d",
            auto_adjust=True,
        )
        prices = history["Close"].dropna() if not history.empty else pd.Series(dtype=float)
        if not prices.empty:
            prices.index = pd.to_datetime(prices.index, utc=True).tz_convert(None).normalize()

        for row in asset_rows.to_dict("records"):
            created_at = row["generated_at"]
            horizon_days = 1 if row["horizon"] == "24h" else 7
            due_at = created_at + pd.Timedelta(days=horizon_days)
            result = {**row, "actual_direction": None, "return_pct": None, "correct": None}
            if now < due_at or prices.empty:
                scored.append(result)
                continue

            start_prices = prices[prices.index.date <= created_at.date()]
            target_prices = prices[
                (prices.index.date >= due_at.date()) & (prices.index.date < today)
            ]
            if start_prices.empty or target_prices.empty:
                scored.append(result)
                continue

            start_price = float(start_prices.iloc[-1])
            end_price = float(target_prices.iloc[0])
            return_pct = (end_price / start_price - 1) * 100
            actual = (
                "up" if return_pct > 1 else "down" if return_pct < -1 else "sideways"
            )
            result.update(
                actual_direction=actual,
                return_pct=round(return_pct, 2),
                correct=actual == row["direction"],
            )
            scored.append(result)

    return _scored_frame(pd.DataFrame(scored))


def _scored_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Add a clear status to each scored or still-pending prediction."""
    if frame.empty:
        return pd.DataFrame(
            columns=LOG_COLUMNS + ["actual_direction", "return_pct", "correct", "status"]
        )
    frame["status"] = frame["correct"].map(
        {True: "correct", False: "incorrect"}
    ).fillna("pending")
    return frame


def accuracy_table(scored: pd.DataFrame) -> pd.DataFrame:
    """Summarize completed prediction accuracy by asset and horizon."""
    completed = scored.dropna(subset=["correct"])
    if completed.empty:
        return pd.DataFrame(columns=["asset", "horizon", "scored", "accuracy_pct"])
    return (
        completed.groupby(["asset", "horizon"], as_index=False)
        .agg(scored=("correct", "count"), accuracy_pct=("correct", "mean"))
        .assign(accuracy_pct=lambda frame: (frame["accuracy_pct"] * 100).round(1))
    )
