"""
SMB CRM API — FastAPI + SQLite + Groq AI
Run: uvicorn main:app --reload
Docs: http://localhost:8000/docs
"""

import os
import sqlite3
import json
from datetime import datetime
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Path
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ── Groq (optional) ──────────────────────────────────────────────────────────
try:
    from groq import Groq
    GROQ_CLIENT = Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
    GROQ_MODEL  = "llama-3.3-70b-versatile"
except Exception:
    GROQ_CLIENT = None

# ── Database ──────────────────────────────────────────────────────────────────
DB_PATH = "crm.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS customers (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        name       TEXT    NOT NULL,
        email      TEXT,
        phone      TEXT,
        company    TEXT,
        created_at TEXT    DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS leads (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER REFERENCES customers(id),
        name        TEXT    NOT NULL,
        company     TEXT,
        email       TEXT,
        title       TEXT,
        company_size TEXT,
        notes       TEXT,
        status      TEXT    DEFAULT 'New',
        score       INTEGER DEFAULT 0,
        score_reason TEXT,
        created_at  TEXT    DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS orders (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER REFERENCES customers(id),
        item        TEXT    NOT NULL,
        quantity    INTEGER DEFAULT 1,
        price       REAL    NOT NULL,
        status      TEXT    DEFAULT 'pending',
        created_at  TEXT    DEFAULT (datetime('now'))
    );
    """)
    conn.commit()
    conn.close()

# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="SMB CRM API",
    version="1.0.0",
    description="Customer, Lead, Order management + AI assistant for small businesses.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Schemas ───────────────────────────────────────────────────────────────────
class CustomerCreate(BaseModel):
    name:    str
    email:   Optional[str] = None
    phone:   Optional[str] = None
    company: Optional[str] = None

class LeadCreate(BaseModel):
    name:         str
    company:      Optional[str] = None
    email:        Optional[str] = None
    title:        Optional[str] = None
    company_size: Optional[str] = None
    notes:        Optional[str] = None
    customer_id:  Optional[int] = None

class LeadStatusUpdate(BaseModel):
    status: str

class OrderCreate(BaseModel):
    item:        str
    quantity:    int   = 1
    price:       float
    customer_id: Optional[int] = None
    status:      str  = "pending"

class ChatRequest(BaseModel):
    message: str
    context: Optional[str] = None

class ChatResponse(BaseModel):
    reply:  str
    model:  str

# ── Helpers ───────────────────────────────────────────────────────────────────
def row_to_dict(row):
    return dict(row) if row else None

# ═════════════════════════════════════════════════════════════════════════════
# CUSTOMERS
# ═════════════════════════════════════════════════════════════════════════════

@app.get("/customers/", tags=["customers"], summary="List Customers")
def list_customers():
    conn = get_db()
    rows = conn.execute("SELECT * FROM customers ORDER BY id DESC").fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


@app.post("/customers/", tags=["customers"], summary="Create Customer", status_code=201)
def create_customer(body: CustomerCreate):
    conn = get_db()
    cur  = conn.execute(
        "INSERT INTO customers (name, email, phone, company) VALUES (?,?,?,?)",
        (body.name, body.email, body.phone, body.company),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM customers WHERE id=?", (cur.lastrowid,)).fetchone()
    conn.close()
    return row_to_dict(row)


@app.get("/customers/{customer_id}", tags=["customers"], summary="Get Customer")
def get_customer(customer_id: int = Path(...)):
    conn = get_db()
    row  = conn.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Customer not found")
    return row_to_dict(row)


# ═════════════════════════════════════════════════════════════════════════════
# LEADS
# ═════════════════════════════════════════════════════════════════════════════

@app.post("/leads/", tags=["leads"], summary="Create Lead", status_code=201)
def create_lead(body: LeadCreate):
    conn = get_db()
    cur  = conn.execute(
        """INSERT INTO leads (name, company, email, title, company_size, notes, customer_id)
           VALUES (?,?,?,?,?,?,?)""",
        (body.name, body.company, body.email, body.title,
         body.company_size, body.notes, body.customer_id),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM leads WHERE id=?", (cur.lastrowid,)).fetchone()
    conn.close()
    return row_to_dict(row)


@app.get("/leads/", tags=["leads"], summary="List Leads")
def list_leads():
    conn = get_db()
    rows = conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


@app.get("/leads/{lead_id}", tags=["leads"], summary="Get Lead")
def get_lead(lead_id: int = Path(...)):
    conn = get_db()
    row  = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    return row_to_dict(row)


@app.patch("/leads/{lead_id}/status", tags=["leads"], summary="Update Lead Status")
def update_lead_status(body: LeadStatusUpdate, lead_id: int = Path(...)):
    allowed = {"New", "Contacted", "Qualified", "Closed", "Disqualified"}
    if body.status not in allowed:
        raise HTTPException(status_code=400, detail=f"Status must be one of {allowed}")
    conn = get_db()
    conn.execute("UPDATE leads SET status=? WHERE id=?", (body.status, lead_id))
    conn.commit()
    row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    return row_to_dict(row)


@app.post("/leads/{lead_id}/score", tags=["leads"], summary="Trigger Score")
def score_lead(lead_id: int = Path(...)):
    conn = get_db()
    row  = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Lead not found")
    lead = row_to_dict(row)

    groq_key = (os.environ.get("GROQ_API_KEY") or "").strip()

    # Demo fallback
    if not groq_key or not GROQ_CLIENT:
        import random
        score  = random.randint(50, 89)
        reason = "Demo mode — add GROQ_API_KEY for real AI scoring."
        conn.execute("UPDATE leads SET score=?, score_reason=? WHERE id=?",
                     (score, reason, lead_id))
        conn.commit()
        lead = row_to_dict(conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone())
        conn.close()
        return {"score": score, "reason": reason, "lead": lead}

    # Real Groq scoring
    prompt = f"""Score this B2B lead 0-100. Reply JSON only:
{{"score": 75, "confidence": "high", "reasons": ["reason1", "reason2"], "summary": "one sentence"}}

Lead: {lead['name']} ({lead.get('title','')}) at {lead.get('company','')}
Size: {lead.get('company_size','unknown')}
Notes: {lead.get('notes','none')}"""

    resp = GROQ_CLIENT.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=150, temperature=0.2,
    )
    raw    = resp.choices[0].message.content
    data   = json.loads(raw.strip().split("\n")[0] if raw.strip().startswith("{") else
                        raw[raw.find("{"):raw.rfind("}")+1])
    score  = int(data.get("score", 50))
    reason = data.get("summary", "")
    conn.execute("UPDATE leads SET score=?, score_reason=? WHERE id=?",
                 (score, reason, lead_id))
    conn.commit()
    lead = row_to_dict(conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone())
    conn.close()
    return {"score": score, "confidence": data.get("confidence"), "reasons": data.get("reasons", []), "summary": reason, "lead": lead}


# ═════════════════════════════════════════════════════════════════════════════
# ORDERS
# ═════════════════════════════════════════════════════════════════════════════

@app.get("/orders/", tags=["orders"], summary="List Orders")
def list_orders():
    conn = get_db()
    rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]


@app.post("/orders/", tags=["orders"], summary="Create Order", status_code=201)
def create_order(body: OrderCreate):
    if body.price <= 0:
        raise HTTPException(status_code=400, detail="Price must be > 0")
    if body.quantity < 1:
        raise HTTPException(status_code=400, detail="Quantity must be >= 1")
    conn = get_db()
    cur  = conn.execute(
        "INSERT INTO orders (item, quantity, price, customer_id, status) VALUES (?,?,?,?,?)",
        (body.item, body.quantity, body.price, body.customer_id, body.status),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM orders WHERE id=?", (cur.lastrowid,)).fetchone()
    conn.close()
    return row_to_dict(row)


# ═════════════════════════════════════════════════════════════════════════════
# ASSISTANT
# ═════════════════════════════════════════════════════════════════════════════

@app.post("/assistant/chat", tags=["assistant"], summary="Business Chat",
          response_model=ChatResponse)
def business_chat(body: ChatRequest):
    groq_key = (os.environ.get("GROQ_API_KEY") or "").strip()

    if not groq_key or not GROQ_CLIENT:
        return ChatResponse(
            reply="Demo mode — add GROQ_API_KEY to use the AI assistant.",
            model="demo",
        )

    system = (
        "You are a helpful CRM assistant for a small business. "
        "Help with customer follow-ups, lead qualification, order tracking, "
        "and general business advice. Be concise and practical."
    )
    if body.context:
        system += f"\n\nContext: {body.context}"

    resp = GROQ_CLIENT.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user",   "content": body.message},
        ],
        max_tokens=300, temperature=0.7,
    )
    return ChatResponse(
        reply=resp.choices[0].message.content.strip(),
        model=GROQ_MODEL,
    )


# ═════════════════════════════════════════════════════════════════════════════
# HEALTH
# ═════════════════════════════════════════════════════════════════════════════

@app.get("/health", tags=["default"], summary="Health")
def health():
    return {"status": "ok", "version": "1.0.0", "timestamp": datetime.utcnow().isoformat()}
