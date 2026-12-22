# TIKUVO

<p>
  <img src="app/static/tikuvo-logo.svg" alt="TIKUVO Logo" width="48" height="48" />
</p>

**Intelligent Support, Made Simple.** *(pronounced Ti-koo-vo)*

TIKUVO is an AI-powered support ticket management and intelligent triage system built with **FastAPI**, **SQLAlchemy + SQLite**, **Groq API**, **JWT + bcrypt auth**, and plain **HTML/CSS/JavaScript**.

Users register/log in and submit support complaints. On creation, the backend uses Groq AI to generate a **2-line summary**, **category** (`Billing`, `Technical`, `Account`, `Delivery`, `Other`), and **priority** (`Low`, `Medium`, `High`). If the API key is missing, the request times out, or the AI returns invalid output, the system falls back to keyword rules and marks the ticket as `rule-based`.

---

## Features

- **Authentication & Roles:** Register, login, and server-side logout using `bcrypt`-hashed passwords and expiring HS256 JWTs (`token_version` invalidates old tokens on logout).
  - `user` role: create tickets and view only their own tickets and history.
  - `admin` role: view all tickets (including pre-auth legacy tickets with `user_id = NULL`), view dashboard totals (`/stats`), advance status, override category/priority, and delete tickets.
  - First admin is created safely via `scripts/create_admin.py` (no hard-coded passwords).
- **Ticket History:** `ticket_history` table records ticket creation, status changes, and label corrections (`old_value`, `new_value`, actor email, UTC timestamp), displayed on each ticket card.
- **Pagination:** `GET /tickets` accepts `page` and `page_size` (default `10`, max `50`) and returns `items`, `total`, `page`, `page_size`, and `total_pages`. Works seamlessly with search and filters.
- **Dark / Light Mode:** Header toggle button; follows system preference (`prefers-color-scheme`) on first visit, remembers choice in `localStorage`, and keeps badges/forms readable in both themes.
- **AI Triage + Sentiment Analysis + Fallback:** Groq API with timeout (`max_retries=0`) and Pydantic validation (`AITriagePayload`) generates a 2-line summary, category, sentiment (`Positive`, `Neutral`, `Negative`), customer emotion (`Happy`, `Satisfied`, `Neutral`, `Frustrated`, `Angry`, `Worried`), optional `sentiment_score` (`-1.0` to `1.0`), and intelligent priority recommendation (`Low`, `Medium`, `High`, `Critical` — driven by issue impact/security risk, not sentiment tone alone). Falls back to word-boundary keyword rules if Groq is unavailable.
- **Sentiment Analytics & Filters:** Admin dashboard shows Positive/Neutral/Negative totals, Negative %, Most Common Emotion, and responsive light/dark bar charts. `GET /tickets` supports `sentiment` filtering.
- **Forgot Password (Email OTP):** Two-step password reset using `smtplib` over TLS with hashed 6-digit OTPs, 10-minute expiry, single-use, 5-attempt lockout, rate limiting, and JWT invalidation after reset.
- **Strict Workflow & Validation:** `Open -> In Progress -> Resolved` (`400` otherwise), preserves original `triage_source` and `recommended_priority` on manual edits, rejects blank/oversized inputs (`200` / `2000` chars).
- **UTC Timestamps:** API always attaches UTC markers (`Z` / `+00:00`) so the browser converts SQLite timestamps to local time accurately.
- **XSS Protection:** Frontend builds dynamic elements via `document.createElement` and `textContent` (no `innerHTML`).

---

## Folder Structure

```text
support-ticket-triage/
├── app/
│   ├── main.py                  # FastAPI app, startup migration, static serving
│   ├── config.py                # Loads .env settings (Groq + JWT)
│   ├── database.py              # SQLAlchemy engine, SQLite FK pragma, safe migrations
│   ├── models/
│   │   ├── user.py              # User ORM model (role, token_version)
│   │   ├── ticket.py            # Ticket ORM model (nullable user_id for legacy rows)
│   │   └── ticket_history.py    # TicketHistory audit log model
│   ├── schemas/
│   │   ├── auth.py              # Register/login/user/token Pydantic schemas
│   │   └── ticket.py            # Ticket, history, pagination, stats, triage schemas
│   ├── routes/
│   │   ├── auth.py              # /auth/register, /login, /logout, /me
│   │   └── tickets.py           # RBAC-protected /tickets CRUD, history, pagination, /stats
│   ├── services/
│   │   ├── auth.py              # bcrypt hashing, PyJWT tokens, auth/admin dependencies
│   │   ├── ai_triage.py         # Groq API client with timeout & JSON validation
│   │   ├── fallback_triage.py   # Keyword-based rules & 2-line summary
│   │   └── triage.py            # AI-first orchestrator with fallback
│   └── static/
│       ├── index.html           # Auth screen, dashboard, ticket list, pagination
│       ├── styles.css           # Light/dark CSS variables & responsive layout
│       └── app.js               # Auth client, theme toggle, paging, XSS-safe DOM rendering
├── scripts/
│   ├── create_admin.py          # Interactive CLI to create an admin (no hard-coded password)
│   ├── evaluate_accuracy.py     # Separate AI vs. rule-based CSV category accuracy report
│   └── labelled_tickets.csv     # Header-only template for your own labelled tickets
├── tests/
│   ├── conftest.py              # Isolated in-memory SQLite + auth header fixtures
│   ├── test_auth_and_roles.py   # Register/login/logout, JWT expiry, RBAC, migration tests
│   ├── test_tickets_api.py      # CRUD, history, pagination, UTC timezone, stats tests
│   └── test_triage_fallback.py  # Mocked AI success, failure, timeout, and rule tests
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup Instructions

```powershell
# Activate virtual environment (Windows PowerShell)
.venv\Scripts\Activate.ps1

# Install dependencies (includes PyJWT and bcrypt)
pip install -r requirements.txt
```

Configure `.env` (copy from `.env.example` if needed — never commit `.env`):

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.1-8b-instant
GROQ_TIMEOUT_SECONDS=10
DATABASE_URL=sqlite:///./tickets.db
JWT_SECRET_KEY=replace_with_a_long_random_secret_key
JWT_EXPIRE_MINUTES=60
```

Create your first admin account (password prompt is hidden and never hard-coded):

```powershell
python scripts/create_admin.py
```

Run the server:

```powershell
uvicorn app.main:app --reload
```

- **Web App:** `http://127.0.0.1:8000`
- **API Docs:** `http://127.0.0.1:8000/docs`

### Existing / Older Tickets

On startup, `migrate_database()` runs safely without deleting existing rows:
- Adds nullable `tickets.user_id` if missing. Older tickets keep `user_id = NULL` (visible and manageable by admins only).
- Adds one initial `created` row in `ticket_history` for any older ticket that has no history yet (idempotent across restarts).

---

## API Reference

### Auth

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/auth/register` | Public | Register a standard `user` account; returns JWT |
| `POST` | `/auth/login` | Public | Verify credentials; returns expiring JWT |
| `POST` | `/auth/logout` | Logged in | Bumps `token_version` to invalidate existing JWTs |
| `GET` | `/auth/me` | Logged in | Returns current user profile |

### Tickets & Stats

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/auth/forgot-password` | Public | Send hashed 6-digit OTP over SMTP TLS (generic response, rate-limited) |
| `POST` | `/auth/reset-password` | Public | Verify 6-digit OTP, reset password, and invalidate old JWTs |
| `POST` | `/tickets` | Logged in | Create ticket owned by caller, run AI/fallback triage + sentiment analysis, record history |
| `GET` | `/tickets` | Logged in | Paginated list (`page`, `page_size` max `50`, `status`, `priority`, `category`, `sentiment`, `search`). Users see own tickets; admins see all. |
| `GET` | `/tickets/{id}` | Owner / Admin | Get a single ticket with sentiment fields and `history` |
| `GET` | `/tickets/{id}/history` | Owner / Admin | Get chronological history list |
| `PATCH` | `/tickets/{id}` | Admin only | Update `status`, `category`, or `priority` (preserves `triage_source` & `recommended_priority`) |
| `DELETE` | `/tickets/{id}` | Admin only | Delete ticket and cascade-delete its history |
| `GET` | `/stats` | Admin only | Global counts by status, category, priority, sentiment, emotion, negative %, and most common emotion |

---

## Running Tests

```powershell
pytest -v
```

---

## Evaluating Category Accuracy

Fill `scripts/labelled_tickets.csv` using these exact columns:

```csv
title,description,expected_category
```

Allowed values for `expected_category`: `Billing`, `Technical`, `Account`, `Delivery`, `Other`.

```powershell
# Run both AI and rule-based accuracy separately (requires GROQ_API_KEY in .env)
python scripts/evaluate_accuracy.py

# Test keyword rules only (no API key required)
python scripts/evaluate_accuracy.py --rules-only
```

---

## Screenshots

*(Add your own screenshots after running the app locally.)*

- `<!-- Login / Register placeholder -->`
- `<!-- Light / Dark Mode Dashboard placeholder -->`
- `<!-- Ticket History & Pagination placeholder -->`
