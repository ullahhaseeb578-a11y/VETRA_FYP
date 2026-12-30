import io

import docx
import fitz  # PyMuPDF

from app.models.document import Document

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def make_text_pdf_bytes(pages: list[str]) -> bytes:
    pdf = fitz.open()
    for content in pages:
        page = pdf.new_page(width=612, height=792)
        page.insert_text((72, 72), content, fontsize=11)
    data = pdf.tobytes()
    pdf.close()
    return data


def make_ordered_docx_bytes() -> bytes:
    """Create a DOCX with interleaved paragraph -> table -> paragraph to verify true reading order."""
    document = docx.Document()
    document.add_paragraph("Overview of the student portal system.")
    document.add_paragraph("REQ-010: If credentials are invalid then the system must reject login.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "ID"
    table.cell(0, 1).text = "Requirement Description"
    table.cell(1, 0).text = "FR-020"
    table.cell(1, 1).text = "The platform shall store student records in PostgreSQL."
    document.add_paragraph("Students shall receive confirmation after course registration.")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_extract_requirements_preserves_internal_id_source_id_and_text(test_env):
    client, _, _ = test_env
    pdf_bytes = make_text_pdf_bytes(
        [
            (
                "Software Requirements Specification\n"
                "FR-001: The system shall allow QA engineers to upload PDF documents.\n"
                "The platform must display extracted text for validated documents."
            ),
            (
                "NFR-001: System response time shall not exceed 2 seconds for queries.\n"
                "Administrators shall be able to delete outdated documents."
            ),
        ]
    )

    upload = client.post(
        "/api/documents/upload",
        files={"file": ("srs_sample.pdf", pdf_bytes, PDF_MIME)},
    )
    assert upload.status_code == 201
    doc_id = upload.json()["document"]["id"]

    proc = client.post(f"/api/documents/{doc_id}/process")
    assert proc.status_code == 200
    body = proc.json()
    assert body["status"] == "completed"
    assert body["inserted_count"] == 4
    assert body["skipped_duplicates"] == 0

    reqs = body["requirements"]
    assert [r["internal_id"] for r in reqs] == [
        "VETRA-001",
        "VETRA-002",
        "VETRA-003",
        "VETRA-004",
    ]

    fr1 = next(r for r in reqs if r["source_id"] == "FR-001")
    assert fr1["internal_id"] == "VETRA-001"
    assert fr1["source_text"].startswith("FR-001:")
    assert "Page 1" in fr1["source_location"]

    no_id_req = next(r for r in reqs if "display extracted text" in r["source_text"])
    assert no_id_req["source_id"] is None  # DATA-04: missing source ID stays null

    nfr1 = next(r for r in reqs if r["source_id"] == "NFR-001")
    assert "Page 2" in nfr1["source_location"]

    # Later-iteration QA review / category fields must NOT be present.
    assert "review_status" not in fr1
    assert "requirement_type" not in fr1
    assert "is_edited" not in fr1


def test_docx_reading_order_interleaves_paragraphs_and_tables(test_env):
    client, _, _ = test_env
    doc_id = client.post(
        "/api/documents/upload",
        files={"file": ("ordered.docx", make_ordered_docx_bytes(), DOCX_MIME)},
    ).json()["document"]["id"]

    # Check extracted text order (Paragraph -> Table -> Paragraph)
    full_text = client.get(f"/api/documents/{doc_id}/text").json()["extracted_text"]
    idx_req10 = full_text.index("REQ-010")
    idx_fr20 = full_text.index("FR-020")
    idx_confirm = full_text.index("course registration")
    assert idx_req10 < idx_fr20 < idx_confirm

    proc = client.post(f"/api/documents/{doc_id}/process").json()
    reqs = proc["requirements"]
    assert len(reqs) == 3
    assert [r["source_location"] for r in reqs] == [
        "Paragraph 2",
        "Table 1, Row 2",
        "Paragraph 3",
    ]


def test_reprocessing_skips_duplicates(test_env):
    client, _, _ = test_env
    doc_id = client.post(
        "/api/documents/upload",
        files={"file": ("dedup.docx", make_ordered_docx_bytes(), DOCX_MIME)},
    ).json()["document"]["id"]

    first = client.post(f"/api/documents/{doc_id}/process").json()
    assert first["inserted_count"] == 3
    assert first["skipped_duplicates"] == 0

    second = client.post(f"/api/documents/{doc_id}/process").json()
    assert second["inserted_count"] == 0
    assert second["skipped_duplicates"] == 3


def test_fr09_blocks_rejected_or_no_text_document_from_processing(test_env):
    client, _, SessionLocal = test_env

    # Insert a rejected record directly to verify the FR-09 server-side gate.
    with SessionLocal() as db:
        rejected_doc = Document(
            original_filename="rejected_non_srs.pdf",
            stored_filename="non_existent_rejected.pdf",
            file_type="PDF",
            file_size=123,
            file_path="uploads/non_existent_rejected.pdf",
            validation_status="rejected",
            extraction_status="no_text",
            status_message="Rejected as non-SRS.",
        )
        db.add(rejected_doc)
        db.commit()
        db.refresh(rejected_doc)
        rejected_id = rejected_doc.id

    proc = client.post(f"/api/documents/{rejected_id}/process")
    assert proc.status_code == 422
    assert proc.json()["error_code"] == "document_not_eligible"


def test_requirement_search_and_cascade_delete_and_removed_iter7_endpoints(test_env):
    client, _, _ = test_env
    doc_id = client.post(
        "/api/documents/upload",
        files={"file": ("search.docx", make_ordered_docx_bytes(), DOCX_MIME)},
    ).json()["document"]["id"]

    reqs = client.post(f"/api/documents/{doc_id}/process").json()["requirements"]
    req_id = reqs[0]["id"]

    # Search by source_id, internal_id, text
    assert len(client.get("/api/requirements?q=FR-020").json()) == 1
    assert len(client.get("/api/requirements?q=VETRA-001").json()) == 1
    assert len(client.get(f"/api/documents/{doc_id}/requirements?q=PostgreSQL").json()) == 1

    # Read-only detail endpoint
    detail = client.get(f"/api/requirements/{req_id}")
    assert detail.status_code == 200
    assert detail.json()["document_filename"] == "search.docx"

    # Later-iteration edit/status endpoints must be removed (405 Method Not Allowed).
    assert client.put(f"/api/requirements/{req_id}", json={"title": "Edited"}).status_code == 405
    assert (
        client.patch(f"/api/requirements/{req_id}/status", json={"review_status": "accepted"}).status_code
        == 405
    )

    # Cascade delete removes linked requirements.
    assert client.delete(f"/api/documents/{doc_id}").status_code == 200
    assert client.get("/api/requirements").json() == []
    assert client.get(f"/api/requirements/{req_id}").status_code == 404
    assert client.post("/api/documents/9999/process").status_code == 404
