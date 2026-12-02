"""Regression tests for extracting the final structured Grok response."""

import json
import unittest
from types import SimpleNamespace

from src.grok_client import _final_assistant_text
from src.schema import MarketBrief


def _assistant_message(*parts: str) -> SimpleNamespace:
    """Build a response message containing one or more text blocks."""
    content = [
        SimpleNamespace(type="output_text", text=part)
        for part in parts
    ]
    return SimpleNamespace(type="message", role="assistant", content=content)


class FinalAssistantTextTests(unittest.TestCase):
    """Check that intermediate assistant output is not joined to the JSON."""

    def test_selects_final_message_and_joins_its_text_blocks(self) -> None:
        """Parse the final brief even when earlier assistant text exists."""
        expected = {
            "headline": "Markets digest today's data",
            "news": [],
            "market_mood": {
                "fear_greed": 50,
                "dominant_emotion": "cautious",
                "biases_detected": [],
                "explanation": "Investors are waiting for confirmation.",
            },
            "predictions": [
                {
                    "asset": "SPY",
                    "direction": "sideways",
                    "confidence": 55,
                    "horizon": "24h",
                    "behavioral_reason": "Mixed signals encourage hesitation.",
                    "invalidated_if": "A clear breakout develops.",
                }
            ],
        }
        final_json = json.dumps(expected)
        response = SimpleNamespace(
            output=[
                _assistant_message('{"intermediate":"analysis"}'),
                _assistant_message(final_json[:80], final_json[80:]),
            ]
        )

        raw_text = _final_assistant_text(response)

        brief = MarketBrief.model_validate_json(raw_text)
        self.assertEqual(brief.headline, expected["headline"])


if __name__ == "__main__":
    unittest.main()
