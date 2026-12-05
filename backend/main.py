import os
import base64
import traceback
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from apryse_sdk import PDFNet
from redaction_service import redact_and_extract

load_dotenv()
PDFNet.Initialize(os.getenv("APRYSE_SERVER_KEY", ""))

app = FastAPI(title="Apryse Document Intake & Compliance API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok", "sdk": "Apryse Server SDK"}


@app.post("/process-document")
async def process_document(
    file: UploadFile = File(...),
    redact_pattern: str = Form(default=""),
    manual_redactions: str = Form(default="[]"),
    xfdf: str = Form(default=""),
):
    try:
        raw_bytes = await file.read()
        output_bytes, audit = redact_and_extract(
            file_bytes=raw_bytes,
            filename=file.filename or "document.pdf",
            redact_pattern=redact_pattern,
            manual_redactions_json=manual_redactions,
            xfdf_annotations=xfdf,
        )
        processed_b64 = base64.b64encode(output_bytes).decode("utf-8")

        return {
            "filename": file.filename,
            "source_format": audit["source_format"],
            "page_count": audit["page_count"],
            "redaction_count": audit["redaction_count"],
            "metadata_scrubbed": audit["metadata_scrubbed"],
            "extracted_text_preview": audit["extracted_text"][:1500],
            "processed_pdf_base64": processed_b64,
        }
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=str(exc))
