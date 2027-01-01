# Food Photo Tracker Bot

Telegram bot that estimates meal calories and macronutrients from a food photo using Google Gemini. A user can save parsed estimates to a daily log, review intake, record weight, and request a 30-day report.

## Commands

- `/start` — show instructions.
- `/profile` — enter profile data and choose activity and goal.
- `/today` — show the current day's totals.
- `/weight 64.5` — record today's weight.
- `/undo` — remove the latest meal recorded today.
- `/report` — show a 30-day summary.
- `/forget` — delete the bot's stored profile, weights, and meal records for the Telegram user.

## Requirements

- Python 3 (the supplied files do not declare a minimum version).
- A Telegram bot token.
- A Google Gemini API key.
- A PostgreSQL database URL accepted by `asyncpg`.

Create and activate a virtual environment, then install dependencies:

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

Set these required environment variables before starting the bot:

- `BOT_TOKEN`
- `GEMINI_API_KEY`
- `DATABASE_URL`

Optional variables:

- `GEMINI_MODEL` (default in code: `gemini-3.5-flash-lite`)
- `TZ_OFFSET` (default: `3`, whole-hour offset)
- `PORT` (default: `10000`)
- `RENDER_EXTERNAL_URL` (when set, the app configures a webhook at `/webhook`; when absent, it uses Telegram polling)

The `.env.example` file lists variable names. The application reads environment variables directly and does not load a `.env` file automatically. Do not put real credentials in source files or commit them.

After setting the variables, start the bot with:

```bash
python bot.py
```

## Data and limitations

The bot sends meal photos and accompanying captions to the Gemini API for analysis. It stores Telegram user IDs, profile values, recorded weights, and meal estimates in PostgreSQL. `/forget` deletes the bot's stored records for that user.

Photo-based calorie and macronutrient values are estimates and can be inaccurate. They are not medical or dietary advice. The code also computes a daily target from user-entered profile data; consult a qualified health professional for health decisions.

## Checks

There is no test suite, lint configuration, or packaging/build configuration in the supplied files. Syntax can be checked with:

```bash
python -m py_compile bot.py tracker.py
```

The bot cannot be fully exercised without valid Telegram and Gemini credentials and a reachable PostgreSQL database.

## License

No license was supplied. Add a license only after deciding how you want others to use this code.
