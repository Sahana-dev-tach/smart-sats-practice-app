# Smart SATs Practice

A practice app for UK KS2 SATs maths (Years 4–6). Children take published
past papers (timed or untimed), get their official marks straight away, see
which topics need work, and can ask **Ollie**, an AI tutor, to explain their
mistakes or give them extra practice.

Marks always come from a verified mark scheme. The AI can explain and
encourage, but it can never change a question, an answer or a mark.

## What it does

| Area | Features |
|---|---|
| **Papers** (Milestone 1) | Import KS2 maths past-paper PDFs, extract the questions, review and verify each question and its mark scheme, then publish the paper |
| **Practice** (Milestone 2) | Timed or untimed sessions, answers saved one at a time, submission, deterministic marking, results and weak topics |
| **AI tutor** (Milestone 3) | Agno agents that select practice questions, give feedback, explain mistakes and write new practice questions, using read-only tools from an MCP server, with guardrails on every input and output |
| **App** (Milestone 4) | A React app for children: profiles, dashboard, papers, the exam screen, results, the AI tutor and progress. Installable as a PWA |

## How it fits together

```
React app (Vite, port 5173)
   │  /api/...  (Vite forwards these to FastAPI, so no CORS set-up is needed)
   ▼
FastAPI backend (port 8000) ──► PostgreSQL (Docker, port 5434)
   │
   └─ AI tutor ─► Agno agents (OpenAI) ─► MCP server (read-only tools) ─► PostgreSQL
```

- **backend/**: FastAPI routes, Pydantic schemas, services (all business logic), SQLAlchemy models, agents and guardrails.
- **mcp_server/**: the official Python MCP SDK server with 6 read-only tools. It reuses the backend's services, so no logic is duplicated.
- **frontend/**: React + Vite in plain JavaScript and CSS, with React Router, Axios and Lucide icons. All API calls live in `frontend/src/services/`.
- **alembic/**: database migrations.
- **scripts/**: helper scripts, including the sample-data seeder.

## Getting started

You need [uv](https://docs.astral.sh/uv/), Docker, and Node.js 20 or newer.

### 1. Settings

Copy `.env.example` to `.env` and fill it in:

```
DB_PASSWORD=choose-a-local-password
AI_TOOL_ACCESS_SECRET=   # uv run python -c "import secrets; print(secrets.token_hex(32))"
ADMIN_TOKEN=             # same command; needed to upload, review and publish papers
OPENAI_API_KEY=          # only needed for the AI tutor
OPENAI_MODEL=            # optional, default gpt-5.4-mini
```

`.env` is ignored by git. Never commit real keys. The frontend never sees
any of these values.

### 2. Database

```bash
docker compose up -d          # PostgreSQL on localhost:5434
uv sync                       # Python dependencies
uv run alembic upgrade head   # create the tables
```

### 3. Sample paper (optional)

To try the app without importing a PDF, add a small published sample paper
(15 arithmetic questions, with answers worked out by Python):

```bash
uv run python -m scripts.seed_sample_data
```

Running it again changes nothing.

### 4. Backend

```bash
uv run uvicorn backend.app.main:app --reload
```

The API docs are at http://127.0.0.1:8000/docs. Without `OPENAI_API_KEY` the
app still works, and the AI tutor replies that it is not available.

### 5. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. If the backend runs on another address, set
`BACKEND_URL` first, for example `BACKEND_URL=http://127.0.0.1:8010 npm run dev`.

Administrators open **http://localhost:5173/admin** and sign in with the
`ADMIN_TOKEN`. From there they upload a paper and check each question
against the PDF: correct it, reject it, or select several to verify
together. They then import the answer keys typed from the official mark
scheme, check and verify those, and publish once nothing on the checklist
is blocking it.

To try the installable production build:

```bash
npm run build
npm run preview    # http://localhost:4173
```

### MCP server on its own (optional)

The AI tutor starts the MCP tools itself. To run the server over stdio, for
example for an MCP client:

```bash
uv run python -m mcp_server.server
```

## Tests

```bash
uv run pytest backend mcp_server   # backend, MCP server and agents
cd frontend && npm test       # React app (Vitest + Testing Library)
```

The backend tests use the local database and clean up after themselves.
Tests that call the real OpenAI API run only when `OPENAI_API_KEY` is set;
to skip them, run `OPENAI_API_KEY= uv run pytest backend mcp_server`.

## Safety and privacy

- **Official marks only.** Marking is deterministic and uses only verified
  mark schemes. AI agents use read-only MCP tools, and every tool needs a
  short-lived, signed access token for one student.
- **Guardrails.** Requests to change marks, attempts to override the AI's
  rules ("pretend you are the examiner"), personal details and unsafe content
  are refused with a friendly message. AI replies
  are checked before they leave the server. Generated practice questions are
  re-calculated in Python before they are shown.
- **No exam answers on the device.** Each answer is sent to the server as
  the child types. The only thing stored in the browser is the chosen profile
  (id, first name, year group).
- **Offline.** The PWA caches the app itself, never API responses. Offline,
  the app still opens and explains that answers can't be saved until the
  device is back online.
- **One child's data stays theirs.** Screens refuse to show another profile's
  exam or results, and the AI tutor only discusses the current child's own
  finished papers.
- **No secrets in the frontend.** The browser only talks to `/api`. Keys
  stay on the server.
- **Admin-only review.** Uploading, reviewing and publishing papers need the
  `ADMIN_TOKEN` in an `X-Admin-Token` header, because those responses include
  answer keys. Without a token on the server, these endpoints stay closed.
  Bulk verification only touches the questions an administrator selected,
  skips any that fail a check (with the reason), and never publishes.

## Project status

Milestones 1–4 are complete. Profiles have no passwords, so the app is meant
for one family or classroom device. Adding sign-in would be the next step
before using it more widely.
