# Market Mood Bot

A beginner-friendly Jupyter project that asks Grok to combine live news and X
sentiment with behavioral-finance observations, then previews a concise market
brief or sends it to Telegram. Predictions are educational, not investment
advice.

## Setup and run

Use Python 3.10 or newer.

1. `cd market-mood-bot`
2. `python -m venv .venv && source .venv/bin/activate`
3. `python -m pip install -r requirements.txt`
4. `cp .env.example .env`, then add your xAI API key and Telegram bot credentials.
5. `jupyter lab notebook.ipynb`

The notebook defaults to `DRY_RUN = True`, so it only previews the Telegram
message. Set `DRY_RUN = False` in its setup cell when you are ready to send.
Keep `.env` private; it is excluded by `.gitignore`.

## How it works

- One successful run makes one xAI Responses API request with both the
  `web_search` and `x_search` server-side tools. The configured model is
  `grok-4.7`, using `https://api.x.ai/v1` and structured JSON output validated
  with Pydantic v2. Only connection/time-out and server (HTTP 5xx) failures are
  retried; successful calls are never repeated.
- Telegram delivery uses the Bot API directly and HTML-escapes Grok-provided
  text. Long messages are split into valid chunks, each ending with the
  educational disclaimer.
- Predictions are appended to `data/predictions_log.csv`. The later scoring
  cell uses yfinance daily adjusted closes; it scores a forecast only after its
  24-hour or one-week horizon has elapsed. Moves within 1% count as sideways.

## Notebook map

The notebook introduces common behavioral biases, explains the prompt and the
single API request, validates and visualizes the result, previews/sends it,
logs predictions, and demonstrates historical scoring. Its final section
includes cron and GitHub Actions scheduling examples.

## Current xAI API references

- [Models](https://docs.grok.com/developers/models)
- [Web Search](https://docs.grok.com/developers/tools/web-search)
- [X Search](https://docs.grok.com/developers/tools/x-search)
- [Structured Outputs](https://docs.grok.com/developers/model-capabilities/text/structured-outputs)
