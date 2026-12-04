import os, json, base64, tempfile
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from apryse_sdk import PDFNet, PDFDoc, SDFDoc, FDFDoc, Annot, TextExtractor, TextSearch, Redactor, Redaction, Rect

load_dotenv()
PDFNet.Initialize(os.getenv("APRYSE_SERVER_KEY", ""))

app = FastAPI(title="Apryse Document Intake & Compliance API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/health")
def health():
    return {"status": "ok", "sdk": "Apryse Server SDK"}

@app.post("/process-document")
async def process_document(
    file: UploadFile = File(...),
    redact_pattern: str = Form(default=""),
    manual_redactions: str = Form(default="[]")
):
    try:
        raw_bytes = await file.read()
        with tempfile.TemporaryDirectory() as tmpdir:
            in_path = os.path.join(tmpdir, "input.pdf")
            out_path = os.path.join(tmpdir, "processed.pdf")
            with open(in_path, "wb") as f:
                f.write(raw_bytes)
            doc = PDFDoc(in_path)
            doc.InitSecurityHandler()
            page_count = doc.GetPageCount()
            redactions = []
            for box in json.loads(manual_redactions or "[]"):
                pg_num = int(box["page"])
                if 1 <= pg_num <= page_count:
                    pg_h = doc.GetPage(pg_num).GetPageHeight()
                    x1 = float(box["x"])
                    y2 = pg_h - float(box["y"])
                    x2 = x1 + float(box["width"])
                    y1 = y2 - float(box["height"])
                    redactions.append(Redaction(pg_num, Rect(x1, y1, x2, y2), False, "REDACTED"))
            for pg_num in range(1, page_count + 1):
                page = doc.GetPage(pg_num)
                for idx in range(page.GetNumAnnots() - 1, -1, -1):
                    annot = page.GetAnnot(idx)
                    if annot.IsValid() and annot.GetType() == Annot.e_Redact:
                        redactions.append(Redaction(pg_num, annot.GetRect(), False, "REDACTED"))
                        page.AnnotRemove(idx)
            if redact_pattern.strip():
                txt_search = TextSearch()
                txt_search.Begin(doc, redact_pattern.strip(), TextSearch.e_reg_expression | TextSearch.e_highlight)
                while True:
                    result = txt_search.Run()
                    if not result.IsFound():
                        break
                    hlts = result.GetHighlights()
                    hlts.Begin(doc)
                    while hlts.HasNext():
                        for q in hlts.GetCurrentQuads():
                            xs = [q.p1.x, q.p2.x, q.p3.x, q.p4.x]
                            ys = [q.p1.y, q.p2.y, q.p3.y, q.p4.y]
                            rect = Rect(min(xs), min(ys), max(xs), max(ys))
                            redactions.append(Redaction(result.GetPageNumber(), rect, False, "REDACTED"))
                        hlts.Next()
            if redactions:
                Redactor.Redact(doc, redactions)
            extractor = TextExtractor()
            extracted_pages = []
            for page_num in range(1, page_count + 1):
                page = doc.GetPage(page_num)
                extractor.Begin(page)
                extracted_pages.append(extractor.GetAsText())
            full_text = "\n".join(extracted_pages).strip()
            doc.Save(out_path, SDFDoc.e_linearized)
            doc.Close()
            with open(out_path, "rb") as f:
                processed_b64 = base64.b64encode(f.read()).decode("utf-8")
        return {
            "filename": file.filename,
            "page_count": page_count,
            "redaction_count": len(redactions),
            "extracted_text_preview": full_text[:1500],
            "processed_pdf_base64": processed_b64
        }
    except Exception as exc:
        import traceback; traceback.print_exc()
        raise HTTPException(status_code=400, detail=str(exc))
