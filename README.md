# PlateLens Bot

<p align="center">
  <a href="https://t.me/PlateLens_Bot"><img src="https://img.shields.io/badge/Status-Live%20%2F%20Running-brightgreen" alt="Status: Live / Running"></a>
  <a href="https://t.me/PlateLens_Bot"><img src="https://img.shields.io/badge/Open-Telegram%20Bot-26A5E4?logo=telegram&logoColor=white" alt="Open Telegram Bot"></a>
</p>

**PlateLens Bot** estimates meal composition, calories, and macronutrients from a food photo. It can add a parsed estimate to a personal daily log and report daily intake and weight history.

[Open Telegram Bot](https://t.me/PlateLens_Bot)

## Features

- Analyze a food photo with an optional caption containing ingredients, quantities, or cooking details.
- Accept a text clarification sent as a reply to the original photo.
- Return an estimated dish, portion weight, calories, protein, fat, and carbohydrates.
- Offer an **Add to diary** button when the response can be parsed.
- Collect profile inputs and calculate a daily target from age, height, weight, sex, activity, and goal.
- Show today's intake with `/today`; update weight with `/weight`; remove the latest meal with `/undo`.
- Provide a 30-day summary with `/report` and delete the bot's stored profile, meals, and weight records with `/forget`.

## Screenshots

Real Telegram interface captures. The account name and avatar are obscured in the meal-analysis screenshot.

### `/start`

| Start screen | Meal analysis and daily summary |
| --- | --- |
| <img src="screenshots/start.png" alt="PlateLens Bot start screen and available commands" width="360"> | <img src="screenshots/meal-analysis-and-today.png" alt="PlateLens Bot meal analysis and daily nutrition summary" width="360"> |

## Architecture

```mermaid
flowchart LR
    U[Telegram user] --> A[aiogram handlers]
    A --> P[Download photo and combine caption]
    P --> G[Google Gemini API]
    G --> R[Parse meal estimate]
    R -->|parsed| D[Add to diary button]
    D --> DB[(PostgreSQL via asyncpg)]
    A -->|profile, today, weight, undo, report, forget| DB
    A --> H[aiohttp webhook or Telegram polling]
```

`bot.py` configures the Telegram bot, Gemini client, command handlers, webhook, and health endpoint. `tracker.py` implements profile and diary commands, calculations, and PostgreSQL operations. When `RENDER_EXTERNAL_URL` is set, the app configures a webhook; otherwise it polls Telegram.

## Technology

- Python
- aiogram 3
- Google Gen AI SDK (`google-genai`)
- PostgreSQL with `asyncpg`
- aiohttp for webhook serving

## Run locally

Requirements: Python 3, a Telegram bot token, a Gemini API key, and a reachable PostgreSQL database.

```bash
python -m venv .venv
python -m pip install -r requirements.txt
python bot.py
```

Set `BOT_TOKEN`, `GEMINI_API_KEY`, and `DATABASE_URL` in the process environment before running. The app does not load `.env` files automatically. `.env.example` lists the variable names without credentials; do not commit real keys.

Optional variables: `GEMINI_MODEL` (default `gemini-3.5-flash-lite`), `TZ_OFFSET` (default `3`), `PORT` (default `10000`), and `RENDER_EXTERNAL_URL` for webhook mode.

## Data and limitations

Food photos and captions are sent to Gemini for analysis. PostgreSQL stores Telegram user IDs, profile values, recorded weights, and meal estimates. `/forget` deletes the bot's records for the user who runs it.

Portion sizes and nutrition values from photos are estimates and may be inaccurate. They are informational and are not medical or dietary advice.

## Checks

The project has no lint configuration or build step. Run the unit tests and syntax check with:

```bash
python -m unittest discover -s tests -v
python -m py_compile bot.py tracker.py
```

## License

No license was supplied with the project.
