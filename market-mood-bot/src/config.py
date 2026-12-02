"""Project settings and environment-backed secrets."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_NAME = "grok-4.7"
XAI_BASE_URL = "https://api.x.ai/v1"
WATCHLIST = ["SPY", "QQQ", "BTC-USD", "NVDA", "TSLA"]
DRY_RUN = True
PREDICTIONS_PATH = PROJECT_ROOT / "data" / "predictions_log.csv"


def load_settings() -> dict[str, str]:
    """Load project secrets from the local .env file."""
    load_dotenv(PROJECT_ROOT / ".env")
    return {
        "grok_api_key": os.getenv("GROK_API_KEY", ""),
        "telegram_bot_token": os.getenv("TELEGRAM_BOT_TOKEN", ""),
        "telegram_chat_id": os.getenv("TELEGRAM_CHAT_ID", ""),
    }


def require_grok_api_key() -> str:
    """Return the Grok API key or explain how to configure it."""
    api_key = load_settings()["grok_api_key"]
    if not api_key:
        raise ValueError("GROK_API_KEY is missing. Copy .env.example to .env and add your key.")
    return api_key


def require_telegram_settings() -> tuple[str, str]:
    """Return Telegram credentials or explain how to configure them."""
    settings = load_settings()
    token = settings["telegram_bot_token"]
    chat_id = settings["telegram_chat_id"]
    if not token or not chat_id:
        raise ValueError(
            "Telegram settings are missing. Add TELEGRAM_BOT_TOKEN and "
            "TELEGRAM_CHAT_ID to your .env file."
        )
    return token, chat_id
