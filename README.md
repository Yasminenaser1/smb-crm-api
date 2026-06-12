# SMB CRM API

A FastAPI REST API for small business CRM — customers, leads, orders, and an AI business assistant.

**Swagger docs auto-generated at:** `http://localhost:8000/docs`

---

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /customers/ | List all customers |
| POST | /customers/ | Create customer |
| GET | /customers/{id} | Get customer |
| POST | /leads/ | Create lead |
| GET | /leads/ | List leads |
| GET | /leads/{id} | Get lead |
| PATCH | /leads/{id}/status | Update lead status |
| POST | /leads/{id}/score | AI score a lead |
| GET | /orders/ | List orders |
| POST | /orders/ | Create order |
| POST | /assistant/chat | AI business chat |
| GET | /health | Health check |

---

## Quick start

```bash
# 1 — install
pip install -r requirements.txt

# 2 — add your Groq key (optional, for AI features)
# copy .env.example to .env and fill in your key
# then run: set GROQ_API_KEY=your_key   (Windows)
#        or export GROQ_API_KEY=your_key (Mac/Linux)

# 3 — run
uvicorn main:app --reload

# 4 — open Swagger UI
# http://localhost:8000/docs
```

---

## Tech stack

| Layer    | Tech                  |
|----------|-----------------------|
| API      | FastAPI (Python)      |
| Database | SQLite (`crm.db`)     |
| AI       | Groq (llama-3.3-70b)  |
| Docs     | Swagger UI (built-in) |
