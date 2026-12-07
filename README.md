# Poll App

> Project #35 - [Manzi's 100 GitHub Projects Roadmap](https://github.com/Manzi-ol)

Create a poll, share it, and watch the bars move. One vote per browser session
per poll, enforced in the database.

## Features

- Create polls with 2-6 options
- Vote once per poll per session
- Live percentage bars and vote counts
- Shows which option you picked
- Results survive a refresh (SQLite)
- Validation for short questions and duplicate options

## Install and run

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate      # macOS / Linux
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000.

Set `SECRET_KEY` in production; the default is only for local development.

## API

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/polls` | List polls with results |
| `POST` | `/api/polls` | Create `{question, options: []}` |
| `POST` | `/api/polls/<id>/vote` | Vote `{option_id}` |

A second vote returns `409 Conflict`.

## How one-vote-per-session works

Each session gets a random voter id. Votes have a unique index on
`(poll_id, voter)`, so even two rapid requests cannot sneak in:

```sql
CREATE UNIQUE INDEX IF NOT EXISTS one_vote
ON votes (poll_id, voter);
```

## Test

```bash
python -m unittest -v
```

## Layout

| File | Purpose |
|------|---------|
| `app.py` | Poll logic, voting and results |
| `templates/index.html` | Create and vote UI |
| `static/style.css` | Styling |
| `test_app.py` | API tests |

---

Built by [Manzi](https://github.com/Manzi-ol) - Phase 2: Real Projects.

## Deploy

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Manzi-ol/poll-app)

The repo ships a `render.yaml` blueprint, a `Procfile`, and a `Dockerfile`, so it can run on any container host:

```bash
docker build -t poll-app .
docker run -p 8000:8000 -e PORT=8000 poll-app
```
