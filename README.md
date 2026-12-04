# СТО «Автоэлектрик»: proposal, demos and a working booking bot

A commercial proposal with live demos, made for the СТО «Автоэлектрик» car electrics service in Minsk (3G Vaupshasova St). The demos are concepts. They were made without the business's involvement.

Live: https://guzerchuk.site/demo/avtoelektrik/

| Path | What it is |
| --- | --- |
| `public/index.html` | Commercial proposal (КП): pains from their reviews, the offer, embedded demos, price, timeline |
| `public/bot/` | Web emulator of the Telegram bot, client and master views: diagnostics booking by symptom with a video, waitlist when the next window is far, repair status with price approval, rating (5 → Google review, 1-4 → owner only), review reply helper. "Сценарий" autoplays the show script |
| `public/site/` | One-page site: services by symptom with approximate prices, booking form (same flow as the bot; in the static demo it saves to `localStorage` and shows up in the bot emulator's master view), address |
| `public/insta/` | Instagram Direct automation emulator (generic `index.html`, brand data in `brand.js`; the handle is a placeholder) |
| `public/data/config.json` | Copy of `bot/config.json`: symptoms, diagnostic durations, prices, bays, statuses (approximate values) |
| `public/tokens.css` | Shared design tokens (dashboard ink, voltage lime accent, Exo 2 + Golos Text) |
| `public/img/` | Stock photos from Wikimedia Commons; see `img/CREDITS.txt` for licenses |
| `bot/` | The real bot: Python 3.11 + aiogram 3 + FastAPI + SQLite, pytest suite, Docker. See `bot/README.md` (Russian) |
| `DEMO_SCRIPT.md` | 2-minute phone demo script and questions for the owner (Russian) |

## Run

The web pages are static HTML/CSS/JS with no build step:

```bash
cd public && python3 -m http.server 8080
```

The bot (works without a token in `--check` mode):

```bash
cd bot
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # BOT_TOKEN, ADMIN_IDS, optional ANTHROPIC_API_KEY
python -m avto_bot.main --check
python -m avto_bot.main
pytest -q
```

## Docker

```bash
cd bot && docker compose up -d --build
```

The HTTP API listens on `127.0.0.1:8831`. nginx:

```nginx
location /demo/avtoelektrik/api/ { proxy_pass http://127.0.0.1:8831/api/; }
```

## Deploy

`./deploy.sh` publishes `public/` to https://guzerchuk.site/demo/avtoelektrik/. The bot is not deployed: it needs a token from @BotFather. Without the API the site form falls back to mock windows and `localStorage`.

Author: Dmitry Guzerchuk, [guzerchuk.site](https://guzerchuk.site), [@guzerchuk](https://t.me/guzerchuk)
