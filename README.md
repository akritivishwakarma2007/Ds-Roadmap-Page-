# Data Science Roadmap (FastAPI + MongoDB)

Checklist web app with streaks. Ticks and streak days are stored in MongoDB.

## Run locally
1. `python -m venv .venv` then activate it
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and **paste your MongoDB URL** in `MONGODB_URL`
4. `uvicorn main:app --reload`
5. Open http://localhost:8000

## Deploy (Render / Railway)
- Build: `pip install -r requirements.txt`  |  Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Add env vars `MONGODB_URL`, `DB_NAME`, and (recommended) `API_KEY` (the page asks for it once).
- In MongoDB Atlas > Network Access, allow your host's IP (or 0.0.0.0/0 for testing).

## Data (collection `progress`, one document)
`{ "_id": "me", "ticks": {"3_1_4": true}, "days": {"2026-12-8": 5} }`
Streaks are calculated in the page from `days`.

## API
GET /api/state | POST /api/sync {add, remove, day, delta} | POST /api/reset | GET /api/health

## Split deploy: backend on Render, frontend on Vercel
1. Render: deploy this repo as a Web Service (see above) and copy its URL.
2. Edit `static/config.js`: `window.API_URL = "https://<your-app>.onrender.com/api";`
3. Vercel: import the repo, set Root Directory to `static`, Framework "Other", no build command.
