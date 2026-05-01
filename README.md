# Startups Practice

React + Python FastAPI implementation of a local pass-and-play Startups-style card game practice project.

![play snapshot](play.png)

## Structure

- `Rules.md`: Chinese rule summary from the official page and local PDF.
- `backend/startups`: FastAPI app and in-memory rules engine.
- `tests`: backend rule tests.
- `frontend`: Vite + React + TypeScript client.

## Backend

Install Python dependencies with uv:

```bash
uv sync
```

Run tests:

```bash
uv run pytest
```

Start the API:

```bash
uv run python -m startups
```

The API runs at `http://127.0.0.1:8000`.

## Frontend

Install frontend dependencies:

```bash
cd frontend
npm install
```

Start Vite:

```bash
npm run dev
```

The app runs at `http://127.0.0.1:5173`.
