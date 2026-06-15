# Deploy to Render

## One-click deploy

1. Push this repo to GitHub
2. Go to https://dashboard.render.com/blueprints
3. Connect your GitHub repo
4. Render will detect `render.yaml` and ask you to confirm
5. Click **Apply** — Render provisions:
   - **PostgreSQL** database (free)
   - **Web Service** running FastAPI + dashboard (free)

That's it. The `render.yaml` blueprint defines everything.

## What gets deployed

| Component | Technology | Render Service |
|---|---|---|
| API + Dashboard | FastAPI + React | Web Service (uvicorn) |
| Database | PostgreSQL | Render Managed Postgres |
| Analytics | In-process asyncio queue | Runs inside Web Service |

## Notes

- **No Redis/Kafka** on free tier — the deployment uses an in-process async queue and direct DB writes for analytics instead
- The dashboard is pre-built and served as static files from the API at `/`
- Tables are auto-created on startup via `init_db()`
- Rate limiting uses a simple in-memory counter on free tier (no Redis dependency)
