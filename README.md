# PMX to BPMN 2.0 Converter

A modular full-stack web application that parses ProcessMaker `.pmx` / `.xml` exports, performs semantic mapping into standards-compliant **BPMN 2.0 XML + BPMN-DI**, validates the output, previews the diagram in the browser with `bpmn-js`, and exports downloadable `.bpmn` files.

## Architecture
- **Backend (`backend/`):** Python 3.11+, FastAPI, `lxml` (XXE & network disabled), Pydantic v2, `pytest`
  - `app/parser/` — Secure PMX XML parser & schema detector (PM 3.x BPMN & PM 2.x fallback)
  - `app/model/` — Version-independent Pydantic Intermediate Process Model
  - `app/mapping/` — Explicit semantic mapping rules & engine (preserves conditions in `conditionExpression` without cluttering diagram labels)
  - `app/generator/` — BPMN 2.0 XML serializer & BPMN-DI layout generator
  - `app/validation/` — Well-formedness, ID uniqueness, flow reference, and BPMN-DI validator
  - `app/reporting/` — Structured conversion report separating DynaForms, PHP Triggers, and assignments
- **Frontend (`frontend/`):** React, TypeScript, Vite, `bpmn-js` (`NavigatedViewer` with zoom, pan, and fit-to-viewport)

## Quick Start

### 1. Run Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --port 8000
```

### 2. Run Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.
