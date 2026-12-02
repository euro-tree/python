"""Send Telegram HTML messages without a bot-framework dependency."""

from html.parser import HTMLParser

import httpx

from src.config import require_telegram_settings
from src.formatter import DISCLAIMER


def _telegram_length(value: str) -> int:
    """Count UTF-16 code units conservatively for Telegram's size limit."""
    return len(value.encode("utf-16-le")) // 2


class _TokenParser(HTMLParser):
    """Keep HTML tags and escaped text as separate message tokens."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.tokens: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Record a supported opening tag."""
        self.tokens.append(("open", tag))

    def handle_endtag(self, tag: str) -> None:
        """Record a closing tag."""
        self.tokens.append(("close", tag))

    def handle_data(self, data: str) -> None:
        """Record text content."""
        self.tokens.append(("text", data))

    def handle_entityref(self, name: str) -> None:
        """Keep an escaped named entity intact."""
        self.tokens.append(("text", f"&{name};"))

    def handle_charref(self, name: str) -> None:
        """Keep an escaped numeric entity intact."""
        self.tokens.append(("text", f"&#{name};"))


def _split_html_message(message: str, max_chars: int = 4096) -> list[str]:
    """Split long HTML into valid chunks, each ending with the disclaimer."""
    message = message.rstrip()
    if not message.endswith(DISCLAIMER):
        message = f"{message}\n\n{DISCLAIMER}"
    if _telegram_length(message) <= max_chars:
        return [message]

    body = message.removesuffix(DISCLAIMER).rstrip()
    parser = _TokenParser()
    parser.feed(body)
    budget = max_chars - _telegram_length(DISCLAIMER) - 4 - 40
    active_tags: list[str] = []
    current = ""
    chunks: list[str] = []

    def finish_chunk() -> None:
        """Close active formatting tags before ending a chunk."""
        nonlocal current
        closing = "".join(f"</{tag}>" for tag in reversed(active_tags))
        chunks.append(f"{current}{closing}\n\n{DISCLAIMER}")
        current = "".join(f"<{tag}>" for tag in active_tags)

    for kind, value in parser.tokens:
        if kind == "text":
            remaining = value
            while remaining:
                available = budget - _telegram_length(current)
                if available <= 0:
                    finish_chunk()
                    available = budget - _telegram_length(current)
                end = 0
                used = 0
                for character in remaining:
                    units = _telegram_length(character)
                    if used + units > available:
                        break
                    used += units
                    end += 1
                piece, remaining = remaining[:end], remaining[end:]
                current += piece
                if remaining:
                    finish_chunk()
            continue

        token = f"<{value}>" if kind == "open" else f"</{value}>"
        if _telegram_length(current) + _telegram_length(token) > budget and current:
            finish_chunk()
        current += token
        if kind == "open":
            active_tags.append(value)
        elif active_tags and active_tags[-1] == value:
            active_tags.pop()

    if current.strip():
        finish_chunk()
    return chunks


def send_telegram_message(message: str) -> int:
    """Send HTML to the configured Telegram chat and return part count."""
    token, chat_id = require_telegram_settings()
    chunks = _split_html_message(message)
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    with httpx.Client(timeout=20) as client:
        for index, chunk in enumerate(chunks, start=1):
            try:
                response = client.post(
                    url,
                    json={"chat_id": chat_id, "text": chunk, "parse_mode": "HTML"},
                )
                response.raise_for_status()
                result = response.json()
            except httpx.HTTPStatusError as error:
                raise RuntimeError(
                    f"Telegram returned HTTP {error.response.status_code} "
                    f"on part {index} of {len(chunks)}."
                ) from None
            except httpx.RequestError:
                raise RuntimeError(
                    f"Telegram network request failed on part {index} of {len(chunks)}."
                ) from None
            except ValueError:
                raise RuntimeError(
                    f"Telegram returned invalid JSON on part {index} of {len(chunks)}."
                ) from None
            if not isinstance(result, dict):
                raise RuntimeError(
                    f"Telegram returned an unexpected response on part {index}."
                )
            if not result.get("ok"):
                description = result.get("description", "Telegram rejected the message.")
                raise RuntimeError(f"Telegram send failed on part {index}: {description}")
    return len(chunks)
