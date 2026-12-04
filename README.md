# Apryse Intake & Compliance PoC

Full-stack hybrid document redaction and text extraction proof-of-concept pairing **Apryse WebViewer (React)** on the client with **Apryse Server SDK (PDFNet / Python FastAPI)** on the backend.

## Architecture

1. **Client-Side Interactive Markup (frontend/src/App.jsx):** Captures manual region redaction boxes (page, x, y, width, height) via a live annotationChanged listener without flattening them in the browser, and sends the PDF binary alongside PII regex rules to the backend.
2. **Server-Side Permanent Redaction (backend/main.py):** Maps top-left browser coordinates to PDF bottom-left Rect coordinates using GetPageHeight(), burns manual regions and TextSearch regex matches in one Redactor.Redact pass, and verifies glyph removal with TextExtractor.

## Local Setup

### 1. Backend (FastAPI + Apryse Server SDK)

    cd backend
    python -m venv .venv
    source .venv/bin/activate
    pip install fastapi uvicorn python-multipart apryse-sdk
    uvicorn main:app --reload --port 8000

### 2. Frontend (React + Vite + Apryse WebViewer)

    cd frontend
    npm install
    npm run dev
