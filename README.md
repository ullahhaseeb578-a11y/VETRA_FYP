# VETRA — SRS Handling, Document Processing & Requirement Extraction

**BS Software Engineering Final Year Project (FYP-I: Iterations 1 & 2)**

VETRA is a full-stack web platform for uploading, validating, and extracting readable text and identifiable software requirement statements from Software Requirements Specification (SRS) documents in PDF and DOCX format.

This repository strictly covers **Iteration 1 (Initial Application Setup and SRS Handling)** and **Iteration 2 (Document Processing and Requirement Extraction)**. Later FYP-II features (NLP attribute extraction, ML scenario classification, rule-based test case generation, verification/traceability, and QA review workflows) are intentionally out of scope.

---

## Implemented Features (FYP-I)

### Iteration 1 — Initial Application Setup and SRS Handling
- **Layered Architecture:** React 19 + Vite 6 + Tailwind CSS 4 frontend communicating over REST/JSON (`multipart/form-data` for uploads) with a FastAPI + SQLAlchemy 2 + PostgreSQL backend.
- **Format & Integrity Validation (`FR-01`–`FR-03`, `SEC-01`–`SEC-03`):**
  - Accepts **PDF (`.pdf`)** and **Word (`.docx`)** only (configurable max size, default **50 MB**).
  - Rejects unsupported extensions, mismatched MIME types, invalid magic bytes, empty files, corrupted files, password-protected PDFs/DOCXs, and unsafe DOCX ZIP archives (zip-bomb/traversal/symlink protection).
  - Stores accepted uploads under collision-free UUID filenames outside user-controlled paths.
- **Document Repository & Dashboard:** Total documents, extracted requirements count, PDF/DOCX format breakdown, extraction status tracking, search/filter, metadata inspection, and cascading delete.

### Iteration 2 — Document Processing and Requirement Extraction
- **Reading-Order Text Extraction (`FR-06`–`FR-08`):**
  - PDF text extraction via **PyMuPDF (`fitz`)** with `sort=True` reading order and per-page tracking.
  - DOCX extraction via **`python-docx`** preserving true paragraph and table body order.
  - Rejects image-only/blank PDFs and unreadable files (`no_text` / `failed`) instead of silently marking them accepted.
  - Flags **incomplete/partial extraction** (e.g., blank or failed pages alongside readable pages, or skipped embedded images in DOCX) clearly in the database and UI.
  - Persists and displays full readable extracted text (`GET /api/documents/{id}/text`) with copy support.
- **SRS Content Validation (`FR-04`, `FR-05`, Table 3.15):**
  - Distinguishes **non-SRS readable documents** from **file-format/integrity errors** and **extraction failures**.
  - Transparent validation criteria (minimum readable content + identifiable explicit requirement IDs or normative clauses such as `shall`, `must`, `should`, `will`, `required to`).
- **Gated Processing & Retry (`FR-09`, `FR-46`):**
  - Rejected or unreadable documents cannot enter requirement extraction.
  - Clear retry flow after any format, integrity, extraction, or non-SRS validation failure.
- **Requirement Identification (`FR-10`–`FR-12`):**
  - Assigns unique internal identifiers (`VETRA-001`, `VETRA-002`, ...) per document.
  - Preserves any explicit source identifier (`FR-001`, `NFR-002`, `REQ-010`, `BR-01`, `UC-01`, etc.), or `null` when absent.
  - Preserves exact `source_text` and `source_location` (`Page X, Paragraph Y` or `Table T, Row R`).
  - Prevents duplicate insertions on re-processing using normalized SHA-256 fingerprints.

### Minimalist Monochrome UI
Redesigned with a black-and-white typographic system (`#FAFAFA` canvas, `#FFFFFF` surfaces, hairline neutral borders, `#0A0A0A` primary ink and actions, monospace IDs and metadata, responsive mobile navigation, and high-contrast monochrome status differentiation).

---

## Technology Stack

- **Frontend:** React 19, Vite 6, Tailwind CSS 4 (`@tailwindcss/vite`), Axios, Lucide React
- **Backend:** Python 3, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, `psycopg[binary]` 3, `python-dotenv`, `python-multipart`, PyMuPDF (`fitz`), `python-docx`
- **Database:** PostgreSQL 16 (configured via `backend/.env` or Docker Compose)
- **Testing:** Pytest, FastAPI `TestClient`, HTTPX

---

## Project Structure

```text
FYP Project/
├── docker-compose.yml
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── config.py
│   │   ├── errors.py
│   │   ├── main.py
│   │   ├── database/connection.py
│   │   ├── models/ (document.py, requirement.py)
│   │   ├── routes/ (documents.py, requirements.py)
│   │   ├── schemas/ (document.py, requirement.py)
│   │   ├── services/ (document_service.py, extraction_service.py,
│   │   │              requirement_extractor.py, requirement_service.py, srs_validator.py)
│   │   └── utils/file_utils.py
│   ├── tests/ (conftest.py, test_documents.py, test_requirements.py, test_postgres_live.py)
│   └── uploads/.gitkeep
└── frontend/
    ├── .env.example
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── components/ (ConfirmDeleteDialog, DocumentTable, EmptyState,
        │                FileDropzone, FileTypeBadge, Layout, Sidebar,
        │                StatusAlert, StatusBadge)
        ├── pages/ (DashboardPage, DocumentDetailsPage, DocumentsPage,
        │           RequirementDetailsPage, RequirementsPage, UploadPage)
        ├── services/api.js
        ├── utils/formatters.js
        ├── App.jsx
        ├── index.css
        └── main.jsx
```

---

## Setup & Running (Windows PowerShell)

### 1. Database Setup (PostgreSQL 16)
Install **PostgreSQL 16** locally (or **Docker Desktop** and run Compose):

- **Option A — Docker Compose (recommended):**
  ```powershell
  Copy-Item backend\.env.example backend\.env   # set POSTGRES_PASSWORD
  docker compose --env-file backend\.env up -d --wait
  ```
- **Option B — Local PostgreSQL Installer:**
  Create a database named `vetra` and user `vetra_user`, then update `backend/.env` with matching `POSTGRES_*` credentials (or set `DATABASE_URL`). Tables are created automatically on FastAPI startup (non-destructive).

### 2. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
API docs are available at `http://127.0.0.1:8000/docs`.

### 3. Frontend Setup
```powershell
cd frontend
Copy-Item .env.example .env
npm.cmd install
npm.cmd run dev
```
Open `http://localhost:5173`.

---

## Testing & Build

```powershell
# Backend automated test suite (uses isolated temp SQLite via VETRA_DATABASE_URL)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production build
cd frontend
npm.cmd run build
```

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health check |
| `POST` | `/api/documents/upload` | Upload, validate (format, integrity & SRS content), and extract text (`multipart/form-data`) |
| `GET` | `/api/documents` | List documents (`?q=`, `?file_type=`, `?extraction_status=`) |
| `GET` | `/api/documents/stats` | Totals, PDF/DOCX counts, extraction status counts, recent uploads |
| `GET` | `/api/documents/{document_id}` | Metadata and validation/extraction status for one document |
| `GET` | `/api/documents/{document_id}/text` | Full readable extracted text (`FR-08`) |
| `DELETE` | `/api/documents/{document_id}` | Delete document, cascaded requirements, and stored file |
| `POST` | `/api/documents/{document_id}/process` | Extract and store requirement statements (`FR-09`–`FR-12`) |
| `GET` | `/api/documents/{document_id}/requirements` | List extracted requirements for one document (`?q=`) |
| `GET` | `/api/requirements` | List all extracted requirements (`?document_id=`, `?q=`) |
| `GET` | `/api/requirements/{requirement_id}` | Read-only details for one requirement |

---

## Environment Variables

See [backend/.env.example](backend/.env.example) and [frontend/.env.example](frontend/.env.example) for all supported configuration keys. Never commit `backend/.env` or `frontend/.env`.
