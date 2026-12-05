import os
import json
import tempfile
from typing import Tuple, Dict, Any
from apryse_sdk import (
    PDFDoc,
    Convert,
    OfficeToPDFOptions,
    FDFDoc,
    Annot,
    TextSearch,
    Redactor,
    Redaction,
    Appearance,
    ColorPt,
    SDFDoc,
    TextExtractor,
    Rect,
)

OFFICE_EXTS = {".docx", ".xlsx", ".pptx", ".doc"}


def scrub_metadata(doc: PDFDoc) -> None:
    root = doc.GetRoot()
    if root.FindObj("Metadata"):
        root.Erase("Metadata")

    info = doc.GetDocInfo()
    for setter in (
        info.SetAuthor,
        info.SetCreator,
        info.SetKeywords,
        info.SetProducer,
        info.SetSubject,
        info.SetTitle,
    ):
        setter("")


def redact_and_extract(
    file_bytes: bytes,
    filename: str,
    redact_pattern: str = "",
    manual_redactions_json: str = "[]",
    xfdf_annotations: str = "",
) -> Tuple[bytes, Dict[str, Any]]:
    ext = os.path.splitext(filename)[1].lower() or ".pdf"

    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    doc = None
    try:
        if ext in OFFICE_EXTS:
            doc = PDFDoc()
            opts = OfficeToPDFOptions()
            Convert.OfficeToPDF(doc, tmp_path, opts)
            source_format = ext.lstrip(".")
        else:
            doc = PDFDoc(tmp_path)
            source_format = "pdf"

        doc.InitSecurityHandler()
        page_count = doc.GetPageCount()

        redactions = []

        # 1. Manual coordinate boxes from your React frontend
        for box in json.loads(manual_redactions_json or "[]"):
            pg_num = int(box["page"])
            if 1 <= pg_num <= page_count:
                pg_h = doc.GetPage(pg_num).GetPageHeight()
                x1 = float(box["x"])
                y2 = pg_h - float(box["y"])
                x2 = x1 + float(box["width"])
                y1 = y2 - float(box["height"])
                redactions.append(Redaction(pg_num, Rect(x1, y1, x2, y2), False, "REDACTED"))

        # 2. Optional XFDF annotations from WebViewer
        if xfdf_annotations.strip():
            fdf_doc = FDFDoc.CreateFromXFDF(xfdf_annotations)
            doc.FDFUpdate(fdf_doc)

        # 3. Embedded PDF redaction annotations
        for pg_num in range(1, page_count + 1):
            page = doc.GetPage(pg_num)
            for idx in range(page.GetNumAnnots() - 1, -1, -1):
                annot = page.GetAnnot(idx)
                if annot.IsValid() and annot.GetType() == Annot.e_Redact:
                    redactions.append(Redaction(pg_num, annot.GetRect(), False, "REDACTED"))
                    page.AnnotRemove(idx)

        # 4. Regex pattern search
        if redact_pattern.strip():
            txt_search = TextSearch()
            mode = TextSearch.e_reg_expression | TextSearch.e_highlight
            txt_search.Begin(doc, redact_pattern.strip(), mode)
            while True:
                result = txt_search.Run()
                if result.IsFound():
                    hlts = result.GetHighlights()
                    hlts.Begin(doc)
                    while hlts.HasNext():
                        for q in hlts.GetCurrentQuads():
                            xs = [q.p1.x, q.p2.x, q.p3.x, q.p4.x]
                            ys = [q.p1.y, q.p2.y, q.p3.y, q.p4.y]
                            redactions.append(
                                Redaction(
                                    hlts.GetCurrentPageNumber(),
                                    Rect(min(xs), min(ys), max(xs), max(ys)),
                                    False,
                                    "REDACTED",
                                )
                            )
                        hlts.Next()
                elif result.IsDocEnd():
                    break

        # 5. Burn redactions permanently
        if redactions:
            app = Appearance()
            app.RedactionOverlay = True
            app.Border = False
            app.PositiveOverlayColor = ColorPt(0, 0, 0)
            Redactor.Redact(doc, redactions, app, False, True)

        # 6. Scrub XMP and Info metadata
        scrub_metadata(doc)

        # 7. Extract post-redaction text
        extractor = TextExtractor()
        extracted_pages = []
        for page_num in range(1, page_count + 1):
            extractor.Begin(doc.GetPage(page_num))
            extracted_pages.append(extractor.GetAsText())
        full_text = "\n".join(extracted_pages).strip()

        # 8. Save in-memory without unused objects
        output_bytes = bytes(doc.Save(SDFDoc.e_remove_unused))

        audit = {
            "source_format": source_format,
            "page_count": page_count,
            "redaction_count": len(redactions),
            "metadata_scrubbed": True,
            "extracted_text": full_text,
        }
        return output_bytes, audit
    finally:
        if doc is not None:
            doc.Close()
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
