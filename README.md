# Revenue Intelligence — Revenue Forensics & Decision Command Center

An enterprise business intelligence application for SaaS revenue forensics, customer cohort segmentation, statistical initiative evaluation, counterfactual scenario simulation, and auditable decision governance.

> **Important Data Notice:** No original company dataset was supplied. On startup, the backend generates and seeds a **clearly labelled synthetic demonstration dataset** (`data/synthetic/`) calibrated to the stated business dynamics (Q3 revenue -5.57% vs Q2, +22% sign-ups, 30-day retention 41.6% -> 52.7%). Real `.csv` and `.parquet` files can be imported at any time via the UI or `POST /api/datasets/import`.

---

## Technology Stack
- **Frontend:** React.js (Vite), Recharts, Lucide Icons, Modern Responsive CSS
- **Backend:** Python 3.13, FastAPI, Pydantic
- **Database:** SQLite (`backend/revenue_intelligence.db`) for persistent datasets, decision records, and audit logs
- **Analytical Engine:** DuckDB (in-memory analytical SQL registered over SQLite tables), Pandas, NumPy, SciPy

---

## Project Structure

```text
Revenue-Intelligence/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint & lifespan seeding
│   │   ├── config.py              # Paths & CORS settings
│   │   ├── database.py            # SQLite schema, DuckDB connector, audit logging
│   │   ├── models.py              # Pydantic validation schemas
│   │   ├── data_generator.py      # Deterministic synthetic demo generator (CSV + Parquet)
│   │   ├── ingestion.py           # CSV & Parquet schema validator and importer
│   │   ├── analytics/             # Separated analytical calculations (no UI logic)
│   │   └── routers/               # REST API endpoints
│   ├── tests/                     # Pytest analytics & API integration tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.js          # Fetch client
│   │   ├── components/            # Reusable layout, KPI cards, sortable DataTable, modal dialog
│   │   ├── pages/                 # 6 command center modules
│   │   └── styles/                # Design tokens & responsive CSS
│   └── package.json
├── data/
│   ├── README.md                  # Real CSV/Parquet import schema contract
│   └── synthetic/                 # Auto-generated synthetic CSV & Parquet files
├── UNDERSTANDING.md
├── DECISIONS.md
└── REPORT.md
```

---

## Setup & Execution

### 1. Backend (FastAPI)

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

API docs are available at `http://127.0.0.1:8000/docs`.

### 2. Frontend (React + Vite)

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

### Demo Authentication Accounts & RBAC Roles

| Role | Email | Password | Permissions |
| --- | --- | --- | --- |
| **Admin** | `admin@revintel.local` | `AdminDemo123!` | Manage users, roles, and CSV/Parquet datasets |
| **Analyst** | `analyst@revintel.local` | `AnalystDemo123!` | Access analytics, run simulations, propose decisions |
| **VP Finance / Manager** | `vpfinance@revintel.local` | `FinanceDemo123!` | Access analytics, review and approve decisions |

New users can also self-register via the Registration page (defaulting to the `Analyst` role).

### AI Assistant (Gemini API Configuration)

Configure backend-only environment variables (or place them in a root `.env` file, never in frontend code):

```bash
export RI_AI_PROVIDER=gemini
export GEMINI_API_KEY=your_gemini_api_key_here
export GEMINI_MODEL=gemini-4-hydrogen
export RI_CHAT_RATE_LIMIT_PER_MIN=20
```

If `GEMINI_API_KEY` is omitted, the assistant automatically runs in a strictly grounded local fallback mode using the RAG documentation index and validated live database queries without fabricating numbers.

### 3. Running Tests

```bash
# Backend unit & API tests
.venv/bin/pytest backend/tests -v

# Frontend production build check
cd frontend && npm run build
```
