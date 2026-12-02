"""Make one structured Responses API request to xAI."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from src.config import MODEL_NAME, XAI_BASE_URL, require_grok_api_key
from src.prompt import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from src.schema import MarketBrief


@dataclass(frozen=True)
class GrokResult:
    """Final assistant JSON text and token/tool usage from one API response."""

    raw_text: str
    usage: dict[str, Any]


def _is_retryable_error(error: BaseException) -> bool:
    """Retry only connection, timeout, and server-side API failures."""
    if isinstance(error, (APIConnectionError, APITimeoutError)):
        return True
    return isinstance(error, APIStatusError) and error.status_code >= 500


@retry(
    retry=retry_if_exception(_is_retryable_error),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    reraise=True,
)
def _request_once(client: OpenAI, watchlist: list[str]) -> Any:
    """Submit one request, with retries limited to transient failures."""
    now = datetime.now(timezone.utc)
    current_time = now.isoformat(timespec="minutes")
    user_prompt = USER_PROMPT_TEMPLATE.format(
        watchlist=", ".join(watchlist),
        current_time=current_time,
    )
    return client.responses.create(
        model=MODEL_NAME,
        input=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        tools=[
            {"type": "web_search"},
            {
                "type": "x_search",
                "from_date": (now.date() - timedelta(days=1)).isoformat(),
            },
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "market_brief",
                "strict": True,
                "schema": MarketBrief.model_json_schema(),
            }
        },
        max_output_tokens=1800,
    )


def _final_assistant_text(response: Any) -> str:
    """Get text from the final assistant message, not every response message."""
    assistant_messages = [
        item
        for item in response.output
        if item.type == "message" and item.role == "assistant"
    ]
    if not assistant_messages:
        return ""
    final_message = assistant_messages[-1]
    return "".join(
        content.text
        for content in final_message.content
        if content.type == "output_text"
    )


def get_market_brief(watchlist: list[str], api_key: str | None = None) -> GrokResult:
    """Fetch live research and predictions in one Responses API request."""
    if not watchlist:
        raise ValueError("The watchlist must contain at least one asset.")
    client = OpenAI(
        api_key=api_key or require_grok_api_key(),
        base_url=XAI_BASE_URL,
        max_retries=0,
        timeout=90,
    )
    response = _request_once(client, watchlist)
    raw_text = _final_assistant_text(response)
    if not raw_text:
        raise ValueError("Grok returned no JSON text. Try running the notebook again.")
    usage = response.usage.model_dump() if response.usage else {}
    return GrokResult(raw_text=raw_text, usage=usage)
