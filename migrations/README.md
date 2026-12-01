# Migrations live in `backend/alembic/` (Alembic, see `backend/alembic.ini`).

Run from the project root:

```bash
# Create a new migration after changing backend/app/models.py
cd backend && ../.venv/bin/alembic revision --autogenerate -m "describe change"

# Apply migrations (SQLite example)
DATABASE_URL=sqlite:///./unixe.db ../.venv/bin/alembic upgrade head

# Production (Postgres)
DATABASE_URL=postgresql+psycopg2://unixe:PASSWORD@HOST:5432/unixe ../.venv/bin/alembic upgrade head
```

This directory is kept as a pointer only, so the layout matches the brief.
