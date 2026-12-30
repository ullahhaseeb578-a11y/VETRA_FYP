"""Server-side upload validation and safe file storage utilities (FR-01 to FR-03, SEC-01 to SEC-03).

Uses PyMuPDF (fitz) for PDF structural & encryption validation — no redundant PDF libraries.
"""

import posixpath
import re
import stat
import uuid
import zipfile
from pathlib import Path

import fitz  # PyMuPDF
from fastapi import UploadFile, status

from app.config import get_max_file_size_bytes, get_max_file_size_mb, get_upload_dir
from app.errors import VetraAPIError

CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MB

# Safety limits used internally for validating DOCX OpenXML ZIP containers.
MAX_DOCX_ENTRIES = 1000
MAX_DOCX_ENTRY_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB per entry
MAX_DOCX_TOTAL_UNCOMPRESSED_BYTES = 250 * 1024 * 1024  # 250 MB total archive
MAX_DOCX_COMPRESSION_RATIO = 100.0
MIN_BYTES_FOR_RATIO_CHECK = 1 * 1024 * 1024  # Apply ratio limit once entry > 1 MB
DOCX_VERIFY_CHUNK_BYTES = 256 * 1024  # 256 KB chunks for CRC / bomb verification

DOCX_MAGIC = b"PK\x03\x04"

ALLOWED_FILE_TYPES: dict[str, dict[str, object]] = {
    ".pdf": {
        "label": "PDF",
        "mime_types": {"application/pdf", "application/x-pdf"},
        "magic": b"%PDF-",
    },
    ".docx": {
        "label": "DOCX",
        "mime_types": {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        },
        "magic": DOCX_MAGIC,
        "required_zip_entries": {"[Content_Types].xml", "word/document.xml"},
    },
}

ALLOWED_EXTENSIONS_TEXT = "PDF (.pdf) and DOCX (.docx)"

CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
WINDOWS_DRIVE_RE = re.compile(r"^[a-zA-Z]:")

__all__ = [
    "ALLOWED_EXTENSIONS_TEXT",
    "ALLOWED_FILE_TYPES",
    "get_max_file_size_bytes",
    "get_max_file_size_mb",
    "get_upload_dir",
    "resolve_safe_storage_path",
    "sanitize_original_filename",
    "stream_and_validate_upload",
    "validate_extension_and_mime",
    "validate_file_structure",
]


def sanitize_original_filename(filename: str | None) -> str:
    """Strip any directory components and unsafe control characters from the filename."""
    if not filename:
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A filename is required.",
            error_code="missing_filename",
            stage="format_validation",
        )

    basename = Path(filename.replace("\\", "/")).name
    cleaned = CONTROL_CHARS_RE.sub("", basename).strip()

    if not cleaned or cleaned in {".", ".."}:
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
            error_code="invalid_filename",
            stage="format_validation",
        )

    if len(cleaned) > 255:
        stem = Path(cleaned).stem
        suffix = Path(cleaned).suffix
        max_stem_len = max(1, 255 - len(suffix))
        cleaned = f"{stem[:max_stem_len]}{suffix}"

    return cleaned


def validate_extension_and_mime(
    original_filename: str, content_type: str | None
) -> tuple[str, str, set[str], bytes]:
    """Validate extension and MIME type; return metadata needed for signature checks."""
    extension = Path(original_filename).suffix.lower()
    rule = ALLOWED_FILE_TYPES.get(extension)
    if rule is None:
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format. Only {ALLOWED_EXTENSIONS_TEXT} files are allowed.",
            error_code="unsupported_format",
            stage="format_validation",
        )

    allowed_mimes: set[str] = rule["mime_types"]  # type: ignore[assignment]
    normalized_mime = (content_type or "").split(";")[0].strip().lower()

    # Allow missing or generic octet-stream only if binary signature and structure checks pass.
    if (
        normalized_mime
        and normalized_mime != "application/octet-stream"
        and normalized_mime not in allowed_mimes
    ):
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File MIME type does not match the declared {rule['label']} format.",
            error_code="format_mismatch",
            stage="format_validation",
        )

    return extension, str(rule["label"]), allowed_mimes, bytes(rule["magic"])  # type: ignore[arg-type]


def generate_stored_filename(extension: str) -> str:
    """Create a collision-free UUID filename that never includes user input (SEC-03)."""
    return f"{uuid.uuid4().hex}{extension}"


def resolve_safe_storage_path(upload_dir: Path, stored_filename: str) -> Path:
    """Resolve a stored filename strictly within upload_dir to prevent path traversal."""
    if not stored_filename or Path(stored_filename).name != stored_filename:
        raise ValueError("Invalid stored filename.")

    resolved_base = upload_dir.resolve()
    candidate = (resolved_base / stored_filename).resolve()

    if not candidate.is_relative_to(resolved_base):
        raise ValueError("Resolved path escapes the upload directory.")

    return candidate


def _validate_docx_entry_name(raw_name: str) -> str:
    """Reject unsafe entry names inside a DOCX OpenXML container."""
    if not raw_name or CONTROL_CHARS_RE.search(raw_name):
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="DOCX package contains an unsafe or invalid entry name.",
            error_code="corrupted_file",
            stage="integrity_validation",
        )

    if raw_name.startswith(("/", "\\")) or WINDOWS_DRIVE_RE.match(raw_name):
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="DOCX package contains an unsafe absolute path.",
            error_code="corrupted_file",
            stage="integrity_validation",
        )

    normalized = raw_name.replace("\\", "/")
    parts = normalized.split("/")
    if ".." in parts:
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="DOCX package contains an unsafe path traversal entry.",
            error_code="corrupted_file",
            stage="integrity_validation",
        )

    cleaned = posixpath.normpath(normalized).lstrip("./")
    if cleaned.startswith(".."):
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="DOCX package contains an unsafe path traversal entry.",
            error_code="corrupted_file",
            stage="integrity_validation",
        )

    return cleaned


def _validate_docx_container(file_path: Path, required_entries: set[str]) -> None:
    """Validate DOCX OpenXML structure, CRC integrity, and bomb limits WITHOUT extracting."""
    if not zipfile.is_zipfile(file_path):
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match a valid DOCX document.",
            error_code="format_mismatch",
            stage="format_validation",
        )

    try:
        with zipfile.ZipFile(file_path, "r") as archive:
            infos = archive.infolist()
            if not infos:
                raise VetraAPIError(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded DOCX document is empty.",
                    error_code="empty_file",
                    stage="integrity_validation",
                )

            if len(infos) > MAX_DOCX_ENTRIES:
                raise VetraAPIError(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="DOCX package contains too many entries and was rejected for safety.",
                    error_code="corrupted_file",
                    stage="integrity_validation",
                )

            seen_entries: set[str] = set()
            declared_total = 0
            actual_total = 0

            for info in infos:
                if info.flag_bits & 0x1:
                    raise VetraAPIError(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Password-protected or encrypted DOCX documents cannot be opened.",
                        error_code="password_protected",
                        stage="integrity_validation",
                    )

                unix_mode = info.external_attr >> 16
                if stat.S_ISLNK(unix_mode):
                    raise VetraAPIError(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="DOCX package contains a symbolic link and was rejected for safety.",
                        error_code="corrupted_file",
                        stage="integrity_validation",
                    )

                normalized_name = _validate_docx_entry_name(info.filename)
                if normalized_name in seen_entries:
                    raise VetraAPIError(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="DOCX package contains duplicate entry names and was rejected for safety.",
                        error_code="corrupted_file",
                        stage="integrity_validation",
                    )
                seen_entries.add(normalized_name)

                if info.file_size > MAX_DOCX_ENTRY_UNCOMPRESSED_BYTES:
                    raise VetraAPIError(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="DOCX package entry exceeds the safe uncompressed size limit.",
                        error_code="corrupted_file",
                        stage="integrity_validation",
                    )

                declared_total += info.file_size
                if declared_total > MAX_DOCX_TOTAL_UNCOMPRESSED_BYTES:
                    raise VetraAPIError(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="DOCX package exceeds the safe total uncompressed size limit.",
                        error_code="corrupted_file",
                        stage="integrity_validation",
                    )

                if info.file_size > MIN_BYTES_FOR_RATIO_CHECK:
                    if (
                        info.compress_size == 0
                        or (info.file_size / info.compress_size) > MAX_DOCX_COMPRESSION_RATIO
                    ):
                        raise VetraAPIError(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="DOCX package compression ratio is unsafe.",
                            error_code="corrupted_file",
                            stage="integrity_validation",
                        )

                if not info.is_dir():
                    entry_actual = 0
                    with archive.open(info, "r") as member_stream:
                        while True:
                            chunk = member_stream.read(DOCX_VERIFY_CHUNK_BYTES)
                            if not chunk:
                                break
                            entry_actual += len(chunk)
                            actual_total += len(chunk)

                            if entry_actual > MAX_DOCX_ENTRY_UNCOMPRESSED_BYTES:
                                raise VetraAPIError(
                                    status_code=status.HTTP_400_BAD_REQUEST,
                                    detail="DOCX package entry exceeds the safe uncompressed size limit.",
                                    error_code="corrupted_file",
                                    stage="integrity_validation",
                                )
                            if actual_total > MAX_DOCX_TOTAL_UNCOMPRESSED_BYTES:
                                raise VetraAPIError(
                                    status_code=status.HTTP_400_BAD_REQUEST,
                                    detail="DOCX package exceeds the safe total uncompressed size limit.",
                                    error_code="corrupted_file",
                                    stage="integrity_validation",
                                )

                    if entry_actual > MIN_BYTES_FOR_RATIO_CHECK:
                        if (
                            info.compress_size == 0
                            or (entry_actual / info.compress_size) > MAX_DOCX_COMPRESSION_RATIO
                        ):
                            raise VetraAPIError(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail="DOCX package compression ratio is unsafe.",
                                error_code="corrupted_file",
                                stage="integrity_validation",
                            )

            missing = [entry for entry in sorted(required_entries) if entry not in seen_entries]
            if missing:
                raise VetraAPIError(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File content does not match a valid DOCX document structure.",
                    error_code="format_mismatch",
                    stage="format_validation",
                )
    except VetraAPIError:
        raise
    except (
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
        EOFError,
        RuntimeError,
        OSError,
        ValueError,
    ) as exc:
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or unreadable DOCX document.",
            error_code="corrupted_file",
            stage="integrity_validation",
        ) from exc


def _validate_pdf_structure(file_path: Path) -> None:
    """Verify PDF container integrity and reject password-protected PDFs using PyMuPDF."""
    try:
        with fitz.open(str(file_path), filetype="pdf") as pdf_doc:
            if not pdf_doc.is_pdf:
                raise VetraAPIError(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File content does not match a valid PDF document.",
                    error_code="format_mismatch",
                    stage="format_validation",
                )

            if pdf_doc.needs_pass or pdf_doc.is_encrypted:
                raise VetraAPIError(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Password-protected or encrypted PDF documents cannot be opened.",
                    error_code="password_protected",
                    stage="integrity_validation",
                )

            if pdf_doc.page_count == 0:
                raise VetraAPIError(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded PDF document contains no readable pages.",
                    error_code="empty_file",
                    stage="integrity_validation",
                )

            # Force lightweight parse of the first page catalog to detect broken xref/objects.
            _ = pdf_doc.load_page(0)
    except VetraAPIError:
        raise
    except Exception as exc:
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or unreadable PDF document.",
            error_code="corrupted_file",
            stage="integrity_validation",
        ) from exc


def validate_file_structure(file_path: Path, extension: str, file_type: str) -> None:
    """Dispatch format-specific structural validation for PDF and DOCX."""
    if extension == ".pdf":
        _validate_pdf_structure(file_path)
    elif extension == ".docx":
        required_entries: set[str] = ALLOWED_FILE_TYPES[extension]["required_zip_entries"]  # type: ignore[assignment]
        _validate_docx_container(file_path, required_entries=required_entries)


async def stream_and_validate_upload(
    upload_file: UploadFile,
    upload_dir: Path,
) -> tuple[str, str, str, int, str, Path]:
    """Validate an uploaded PDF or DOCX SRS file and stream it safely to disk."""
    original_filename = sanitize_original_filename(upload_file.filename)
    extension, file_type, _allowed_mimes, magic_bytes = validate_extension_and_mime(
        original_filename,
        upload_file.content_type,
    )

    max_size_bytes = get_max_file_size_bytes()
    max_size_mb = get_max_file_size_mb()

    stored_filename = generate_stored_filename(extension)
    upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = resolve_safe_storage_path(upload_dir, stored_filename)
    relative_path = f"uploads/{stored_filename}"

    total_bytes = 0
    header = bytearray()

    try:
        with target_path.open("xb") as out_file:
            while True:
                chunk = await upload_file.read(CHUNK_SIZE_BYTES)
                if not chunk:
                    break

                total_bytes += len(chunk)
                if total_bytes > max_size_bytes:
                    raise VetraAPIError(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=f"File exceeds the maximum allowed size of {max_size_mb} MB.",
                        error_code="file_too_large",
                        stage="format_validation",
                    )

                if len(header) < len(magic_bytes):
                    needed = len(magic_bytes) - len(header)
                    header.extend(chunk[:needed])

                out_file.write(chunk)

        if total_bytes == 0:
            raise VetraAPIError(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
                error_code="empty_file",
                stage="integrity_validation",
            )

        if not bytes(header).startswith(magic_bytes):
            raise VetraAPIError(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File content does not match the declared {file_type} format.",
                error_code="format_mismatch",
                stage="format_validation",
            )

        validate_file_structure(target_path, extension, file_type)
    except VetraAPIError:
        target_path.unlink(missing_ok=True)
        raise
    except FileExistsError as exc:
        raise VetraAPIError(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to allocate a unique storage filename.",
            error_code="storage_error",
            stage="storage",
        ) from exc
    except OSError as exc:
        target_path.unlink(missing_ok=True)
        raise VetraAPIError(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save the uploaded file.",
            error_code="storage_error",
            stage="storage",
        ) from exc

    return original_filename, stored_filename, file_type, total_bytes, relative_path, target_path
