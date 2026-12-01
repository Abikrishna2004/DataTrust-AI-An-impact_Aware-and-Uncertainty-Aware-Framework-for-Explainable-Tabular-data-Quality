import io
import os
import re
import unicodedata
import uuid
import zipfile
from typing import Any
from fastapi import HTTPException, status

# Default max upload file size: 50 MB
MAX_UPLOAD_SIZE_BYTES = 50 * 1024 * 1024

# Default max uncompressed zip/xlsx size: 200 MB
MAX_UNCOMPRESSED_ZIP_BYTES = 200 * 1024 * 1024

# Dangerous formula prefixes for CSV/Excel injection (CWE-1236)
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_filename(filename: str | None) -> str:
    """
    Sanitize uploaded filename to prevent directory traversal and filesystem attacks:
    - Normalizes unicode (NFKD)
    - Strips path traversal sequences (../, ..\\, /, \\)
    - Removes control characters and null bytes
    - Retains safe characters [a-zA-Z0-9._-]
    """
    if not filename:
        return f"dataset_{uuid.uuid4().hex[:8]}.csv"

    # Remove null bytes and control chars
    clean = filename.replace("\x00", "").strip()
    # Normalize path separators and get basename only
    clean = os.path.basename(clean.replace("\\", "/"))

    # Unicode normalization
    clean = unicodedata.normalize("NFKD", clean)
    # Remove characters outside allowed set
    clean = re.sub(r"[^a-zA-Z0-9._-]", "_", clean)
    # Deduplicate consecutive dots/underscores
    clean = re.sub(r"\.{2,}", ".", clean)
    clean = re.sub(r"_{2,}", "_", clean).strip("._")

    if not clean:
        clean = f"dataset_{uuid.uuid4().hex[:8]}.csv"

    return clean


def detect_magic_bytes(content: bytes) -> str:
    """
    Identify file type using magic byte signatures:
    - ZIP / XLSX: PK\x03\x04
    - Compound Document / legacy XLS: \xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1
    - Parquet: PAR1
    - Text / CSV: ASCII/UTF-8 compatible byte streams
    """
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty (0 bytes)",
        )

    if content.startswith(b"PK\x03\x04") or content.startswith(b"PK\x05\x06") or content.startswith(b"PK\x07\x08"):
        return "zip_or_xlsx"

    if content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "xls"

    if content.startswith(b"PAR1"):
        return "parquet"

    # Check for text / CSV byte profile
    # Verify non-text binary control characters (except tab, LF, CR)
    sample = content[:4096]
    non_text_bytes = {byte for byte in sample if byte < 32 and byte not in (9, 10, 13)}
    if len(non_text_bytes) > 2:
        return "binary_unknown"

    return "text_csv"


HTTP_413_STATUS = getattr(status, "HTTP_413_CONTENT_TOO_LARGE", getattr(status, "HTTP_413_REQUEST_ENTITY_TOO_LARGE", 413))


def validate_file_size(content: bytes, max_bytes: int = MAX_UPLOAD_SIZE_BYTES) -> None:
    """Validate that file content does not exceed allowed size limits."""
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=HTTP_413_STATUS,
            detail=f"File size ({len(content)} bytes) exceeds the maximum limit of {max_bytes} bytes",
        )


def validate_archive_safety(content: bytes) -> None:
    """
    Inspect zip/xlsx archives for zip-bombs and forbidden macro executables:
    - Checks uncompressed total size vs compressed size
    - Checks for embedded VBA macro binaries (vbaProject.bin)
    """
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            total_uncompressed = 0
            for info in zf.infolist():
                total_uncompressed += info.file_size
                # Check for Excel macros / VBA binaries
                filename_lower = info.filename.lower()
                if "vbaproject.bin" in filename_lower or filename_lower.endswith(".vba"):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Excel workbook contains active macros or VBA code (vbaProject.bin), which are not permitted",
                    )

            if total_uncompressed > MAX_UNCOMPRESSED_ZIP_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Decompressed file size ({total_uncompressed} bytes) exceeds safety threshold",
                )

            # Check compression ratio (zip-bomb defense)
            if len(content) > 0 and (total_uncompressed / len(content)) > 150:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Excessive compression ratio detected (potential decompression bomb)",
                )
    except zipfile.BadZipFile as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupt ZIP/XLSX archive",
        ) from err


def sanitize_formula_value(val: Any) -> Any:
    """
    Sanitize CSV/Excel formula injection by prepending a single quote
    if a string starts with formula triggers (=, +, -, @, tab, CR).
    """
    if isinstance(val, str) and val.startswith(FORMULA_PREFIXES):
        # Prefix with single quote to force spreadsheet software to treat as text
        return f"'{val}"
    return val


def check_formula_injections(rows: list[list[Any]]) -> list[dict[str, Any]]:
    """
    Detect cells containing formula injection indicators for audit logs.
    """
    detected: list[dict[str, Any]] = []
    for row_idx, row in enumerate(rows):
        for col_idx, cell in enumerate(row):
            if isinstance(cell, str) and cell.startswith(FORMULA_PREFIXES):
                detected.append({
                    "row_index": row_idx,
                    "column_index": col_idx,
                    "value_preview": cell[:50],
                })
    return detected
