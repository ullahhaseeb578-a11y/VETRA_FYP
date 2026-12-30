import io
import zipfile
from pathlib import Path

import docx
import fitz  # PyMuPDF

from app.config import get_max_file_size_bytes

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

SAMPLE_SRS_TEXT = (
    "Software Requirements Specification\n"
    "FR-001: The system shall allow QA engineers to upload PDF and DOCX documents.\n"
    "FR-002: The system shall reject files that exceed the configured maximum size."
)


def make_srs_pdf_bytes(
    pages: list[str] | None = None,
    password: str | None = None,
) -> bytes:
    """Create a real PDF using PyMuPDF, optionally encrypted or multi-page."""
    content_pages = pages if pages is not None else [SAMPLE_SRS_TEXT]
    pdf = fitz.open()
    for content in content_pages:
        page = pdf.new_page(width=612, height=792)
        if content:
            page.insert_text((72, 72), content, fontsize=11)

    if password:
        data = pdf.tobytes(
            encryption=fitz.PDF_ENCRYPT_AES_256,
            owner_pw=password,
            user_pw=password,
        )
    else:
        data = pdf.tobytes()
    pdf.close()
    return data


def make_srs_docx_bytes(
    paragraphs: list[str] | None = None,
    table_rows: list[list[str]] | None = None,
) -> bytes:
    """Create a valid DOCX containing real paragraphs and optional table rows."""
    document = docx.Document()
    items = (
        paragraphs
        if paragraphs is not None
        else [
            "Software Requirements Specification",
            "FR-001: The system shall validate uploaded DOCX documents.",
            "The platform must store extracted text in the database.",
        ]
    )
    for para in items:
        document.add_paragraph(para)
    if table_rows:
        cols = len(table_rows[0])
        table = document.add_table(rows=len(table_rows), cols=cols)
        for r_idx, row in enumerate(table_rows):
            for c_idx, cell_text in enumerate(row):
                table.cell(r_idx, c_idx).text = cell_text
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_padded_srs_pdf_file(path: Path, target_size_bytes: int) -> Path:
    """Stream a valid SRS PDF padded with PDF comments to reach target_size_bytes."""
    base = make_srs_pdf_bytes()
    with path.open("wb") as handle:
        handle.write(base)
        remaining = max(0, target_size_bytes - len(base))
        if remaining > 0:
            chunk = b"%" + (b"0" * (1024 * 1024 - 2)) + b"\n"
            while remaining >= len(chunk):
                handle.write(chunk)
                remaining -= len(chunk)
            if remaining > 1:
                handle.write(b"%" + (b"0" * (remaining - 2)) + b"\n")
            elif remaining == 1:
                handle.write(b"\n")
    return path


def make_zip_bytes() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("notes.txt", b"not allowed")
    return buffer.getvalue()


def make_xlsx_bytes() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types></Types>")
        archive.writestr("xl/workbook.xml", "<workbook/>")
    return buffer.getvalue()


def test_health_check(test_env):
    client, _, _ = test_env
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "app": "VETRA",
        "phase": "FYP-I (Iterations 1-2)",
    }
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_upload_valid_srs_pdf_and_view_extracted_text(test_env):
    client, upload_dir, _ = test_env
    payload = make_srs_pdf_bytes()

    response = client.post(
        "/api/documents/upload",
        files={"file": ("sample_srs.pdf", payload, PDF_MIME)},
    )
    assert response.status_code == 201
    body = response.json()
    doc = body["document"]
    assert doc["id"] == 1
    assert doc["original_filename"] == "sample_srs.pdf"
    assert doc["file_type"] == "PDF"
    assert doc["file_size"] == len(payload)
    assert doc["validation_status"] == "accepted"
    assert doc["extraction_status"] == "extracted"
    assert doc["page_count"] == 1
    assert body["validation_metrics"]["requirement_candidate_count"] >= 2
    assert body["validation_metrics"]["explicit_id_count"] >= 2
    assert "file_path" not in doc  # internal path not leaked
    assert len(list(upload_dir.iterdir())) == 1

    # FR-08: Extracted text endpoint returns full readable text.
    text_resp = client.get(f"/api/documents/{doc['id']}/text")
    assert text_resp.status_code == 200
    assert "FR-001" in text_resp.json()["extracted_text"]
    assert "upload PDF and DOCX documents" in text_resp.json()["extracted_text"]


def test_upload_valid_srs_docx_success(test_env):
    client, upload_dir, _ = test_env
    payload = make_srs_docx_bytes()

    response = client.post(
        "/api/documents/upload",
        files={"file": ("system_requirements.docx", payload, DOCX_MIME)},
    )
    assert response.status_code == 201
    doc = response.json()["document"]
    assert doc["original_filename"] == "system_requirements.docx"
    assert doc["file_type"] == "DOCX"
    assert doc["validation_status"] == "accepted"
    assert doc["extraction_status"] == "extracted"
    assert len(list(upload_dir.iterdir())) == 1


def test_upload_unsupported_formats_rejected(test_env):
    client, upload_dir, _ = test_env
    cases = [
        ("bundle.zip", make_zip_bytes(), "application/zip"),
        (
            "sheet.xlsx",
            make_xlsx_bytes(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ),
        ("legacy.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1dummy", "application/vnd.ms-excel"),
        ("notes.txt", b"hello", "text/plain"),
        ("legacy.doc", b"hello", "application/msword"),
        ("archive.rar", b"hello", "application/x-rar-compressed"),
    ]
    for filename, payload, mime in cases:
        response = client.post(
            "/api/documents/upload",
            files={"file": (filename, payload, mime)},
        )
        assert response.status_code == 400, (filename, response.status_code, response.text)
        assert response.json()["error_code"] == "unsupported_format"
        assert response.json()["stage"] == "format_validation"
        assert "PDF (.pdf) and DOCX (.docx)" in response.json()["detail"]

    assert list(upload_dir.iterdir()) == []


def test_upload_empty_mime_mismatch_corrupted_and_password_protected_rejected(test_env):
    client, upload_dir, _ = test_env

    # Empty file
    empty_resp = client.post(
        "/api/documents/upload",
        files={"file": ("empty.pdf", b"", PDF_MIME)},
    )
    assert empty_resp.status_code == 400
    assert empty_resp.json()["error_code"] == "empty_file"

    # MIME mismatch
    for filename, payload, mime in [
        ("fake.pdf", make_srs_pdf_bytes(), "text/plain"),
        ("fake.docx", make_srs_docx_bytes(), PDF_MIME),
    ]:
        resp = client.post(
            "/api/documents/upload",
            files={"file": (filename, payload, mime)},
        )
        assert resp.status_code == 400
        assert resp.json()["error_code"] == "format_mismatch"

    # Corrupted / spoofed content
    for filename, payload, mime in [
        ("not_pdf.pdf", b"plain text pretending to be pdf", PDF_MIME),
        ("corrupt.pdf", b"%PDF-1.4\nnot valid pdf objects", PDF_MIME),
        ("zip_as_docx.docx", make_zip_bytes(), DOCX_MIME),
        ("xlsx_as_docx.docx", make_xlsx_bytes(), DOCX_MIME),
    ]:
        resp = client.post(
            "/api/documents/upload",
            files={"file": (filename, payload, mime)},
        )
        assert resp.status_code == 400, (filename, resp.text)

    # Password-protected PDF
    encrypted_pdf = make_srs_pdf_bytes(password="secret123")
    enc_resp = client.post(
        "/api/documents/upload",
        files={"file": ("locked.pdf", encrypted_pdf, PDF_MIME)},
    )
    assert enc_resp.status_code == 400
    assert enc_resp.json()["error_code"] == "password_protected"

    assert list(upload_dir.iterdir()) == []


def test_image_only_pdf_rejected_as_extraction_failure(test_env):
    client, upload_dir, _ = test_env
    blank_pdf = make_srs_pdf_bytes(pages=[""])

    response = client.post(
        "/api/documents/upload",
        files={"file": ("scanned_only.pdf", blank_pdf, PDF_MIME)},
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "no_extractable_text"
    assert response.json()["stage"] == "extraction"
    assert list(upload_dir.iterdir()) == []
    assert client.get("/api/documents").json() == []


def test_non_srs_readable_document_rejected_distinctly(test_env):
    client, upload_dir, _ = test_env
    non_srs_pdf = make_srs_pdf_bytes(
        pages=[
            "Chocolate Cake Recipe\n"
            "Mix flour, sugar, cocoa powder, milk, and eggs together.\n"
            "Bake the batter in a preheated oven for thirty minutes and serve warm."
        ]
    )

    response = client.post(
        "/api/documents/upload",
        files={"file": ("recipe.pdf", non_srs_pdf, PDF_MIME)},
    )
    assert response.status_code == 422
    assert response.json()["error_code"] == "non_srs_content"
    assert response.json()["stage"] == "srs_validation"
    assert "non-srs" in response.json()["detail"].lower()
    assert list(upload_dir.iterdir()) == []

    # FR-46: User can immediately retry with a valid SRS document.
    retry_resp = client.post(
        "/api/documents/upload",
        files={"file": ("valid_srs.pdf", make_srs_pdf_bytes(), PDF_MIME)},
    )
    assert retry_resp.status_code == 201
    assert retry_resp.json()["document"]["validation_status"] == "accepted"


def test_partial_extraction_pdf_is_flagged_not_silent(test_env):
    client, _, _ = test_env
    mixed_pdf = make_srs_pdf_bytes(
        pages=[
            SAMPLE_SRS_TEXT,
            "",  # Simulates an image-only / blank page alongside readable content.
        ]
    )

    response = client.post(
        "/api/documents/upload",
        files={"file": ("mixed_srs.pdf", mixed_pdf, PDF_MIME)},
    )
    assert response.status_code == 201
    doc = response.json()["document"]
    assert doc["validation_status"] == "accepted"
    assert doc["extraction_status"] == "partial"
    assert doc["page_count"] == 2
    assert "incomplete" in doc["status_message"].lower()
    assert response.json()["validation_metrics"]["empty_pages"] == [2]


def test_upload_larger_than_50mb_rejected(test_env, tmp_path: Path):
    client, upload_dir, _ = test_env
    oversized_path = make_padded_srs_pdf_file(
        tmp_path / "over_50mb.pdf",
        get_max_file_size_bytes() + 1024,
    )

    with oversized_path.open("rb") as handle:
        response = client.post(
            "/api/documents/upload",
            files={"file": ("over_50mb.pdf", handle, PDF_MIME)},
        )

    assert response.status_code == 413
    assert response.json()["error_code"] == "file_too_large"
    assert "50 MB" in response.json()["detail"]
    assert list(upload_dir.iterdir()) == []


def test_path_traversal_sanitization_and_unique_storage(test_env):
    client, upload_dir, _ = test_env
    payload = make_srs_pdf_bytes()

    first = client.post(
        "/api/documents/upload",
        files={"file": ("../../etc/srs.pdf", payload, PDF_MIME)},
    ).json()["document"]
    second = client.post(
        "/api/documents/upload",
        files={"file": ("srs.pdf", payload, PDF_MIME)},
    ).json()["document"]

    assert first["id"] != second["id"]
    assert first["original_filename"] == second["original_filename"] == "srs.pdf"
    assert len(list(upload_dir.iterdir())) == 2


def test_list_filters_stats_details_and_delete(test_env):
    client, upload_dir, _ = test_env

    empty_stats = client.get("/api/documents/stats").json()
    assert empty_stats["total_documents"] == 0
    assert empty_stats["total_requirements"] == 0
    assert empty_stats["counts_by_type"] == {"PDF": 0, "DOCX": 0}
    assert empty_stats["recent_documents"] == []

    pdf_doc = client.post(
        "/api/documents/upload",
        files={"file": ("ecommerce_srs.pdf", make_srs_pdf_bytes(), PDF_MIME)},
    ).json()["document"]
    docx_doc = client.post(
        "/api/documents/upload",
        files={"file": ("portal_srs.docx", make_srs_docx_bytes(), DOCX_MIME)},
    ).json()["document"]

    listed = client.get("/api/documents").json()
    assert [d["original_filename"] for d in listed] == ["portal_srs.docx", "ecommerce_srs.pdf"]

    only_pdf = client.get("/api/documents?file_type=PDF").json()
    assert [d["original_filename"] for d in only_pdf] == ["ecommerce_srs.pdf"]

    search_hit = client.get("/api/documents?q=portal").json()
    assert [d["original_filename"] for d in search_hit] == ["portal_srs.docx"]

    stats = client.get("/api/documents/stats?limit=5").json()
    assert stats["total_documents"] == 2
    assert stats["counts_by_type"] == {"PDF": 1, "DOCX": 1}
    assert stats["counts_by_extraction_status"]["extracted"] == 2

    assert client.get(f"/api/documents/{pdf_doc['id']}").json()["file_type"] == "PDF"

    del_resp = client.delete(f"/api/documents/{pdf_doc['id']}")
    assert del_resp.status_code == 200 and del_resp.json()["file_removed"] is True
    assert client.get(f"/api/documents/{pdf_doc['id']}").status_code == 404
    assert len(list(upload_dir.iterdir())) == 1

    # Missing physical file handled gracefully on delete
    next(upload_dir.iterdir()).unlink()
    del_missing = client.delete(f"/api/documents/{docx_doc['id']}")
    assert del_missing.status_code == 200 and del_missing.json()["file_removed"] is False

    assert client.get("/api/documents/9999").status_code == 404
    assert client.get("/api/documents/0").status_code == 422
    assert client.delete("/api/documents/9999").status_code == 404
