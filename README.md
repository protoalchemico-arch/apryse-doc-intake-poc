# Apryse Intake & Compliance PoC

Full-stack hybrid document redaction and text extraction proof-of-concept pairing **Apryse WebViewer (React + Vite)** on the client with **Apryse Server SDK (PDFNet / Python FastAPI)** on the backend.

![Apryse Intake & Compliance PoC Demo](docs/demo.png)

## Architecture

1. **Client-Side Interactive Markup (`frontend/src/App.jsx`):** Loads PDF or Office documents in Apryse WebViewer, captures manual redaction regions via `annotationChanged` without flattening them in the browser, and sends the file alongside PII regex presets (Emails, IBAN, DNI/NIE) to the backend.
2. **Server-Side Redaction & Extraction (`backend/main.py`, `backend/redaction_service.py`):**
   - Converts Office documents (`.docx`, `.xlsx`, `.pptx`, `.doc`) to PDF via `Convert.OfficeToPDF`.
   - Maps top-left browser coordinates to PDF bottom-left `Rect` coordinates using `GetPageHeight()`.
   - Combines manual regions, XFDF/embedded redaction annotations, and `TextSearch` regex matches into a single permanent `Redactor.Redact` pass.
   - Scrubs XMP and `DocInfo` metadata, verifies glyph removal with `TextExtractor`, and returns the sanitized PDF plus an audit payload.

## Local Setup

### 1. Backend (FastAPI + Apryse Server SDK)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # fish: source .venv/bin/activate.fish
pip install fastapi uvicorn python-multipart apryse-sdk
uvicorn main:app --port 8000
```

### 2. Frontend (React + Vite + Apryse WebViewer)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.
