import csv
import hashlib
import io
import os
import uuid
from typing import Any
import charset_normalizer
from fastapi import HTTPException, status
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dataset import Dataset, DatasetColumn, DatasetVersion
from app.storage.base import StorageBackend
from app.utils.file_validation import (
    check_formula_injections,
    detect_magic_bytes,
    sanitize_filename,
    validate_archive_safety,
    validate_file_size,
)


def detect_encoding(content: bytes) -> str:
    """
    Detect character encoding using charset_normalizer with fallback to utf-8 / latin-1.
    """
    if not content:
        return "utf-8"

    try:
        results = charset_normalizer.from_bytes(content)
        best = results.best()
        if best and best.encoding:
            return best.encoding.lower()
    except Exception:
        pass

    for enc in ("utf-8", "utf-8-sig", "latin-1", "cp1252", "iso-8859-1"):
        try:
            content[:4096].decode(enc)
            return enc
        except UnicodeDecodeError:
            continue

    return "utf-8"


def detect_delimiter(sample_text: str) -> str:
    """
    Determine delimiter for delimited text files using csv.Sniffer with frequency fallback.
    """
    if not sample_text.strip():
        return ","

    # Try csv.Sniffer
    try:
        sniffer = csv.Sniffer()
        dialect = sniffer.sniff(sample_text[:4096], delimiters=[",", ";", "\t", "|"])
        if dialect.delimiter in (",", ";", "\t", "|"):
            return dialect.delimiter
    except Exception:
        pass

    # Fallback: Count character occurrences in the first non-empty lines
    lines = [line for line in sample_text.splitlines() if line.strip()][:5]
    if not lines:
        return ","

    first_line = lines[0]
    counts = {
        ",": first_line.count(","),
        ";": first_line.count(";"),
        "\t": first_line.count("\t"),
        "|": first_line.count("|"),
    }

    best_delim = max(counts, key=counts.get)  # type: ignore[arg-type]
    if counts[best_delim] > 0:
        return best_delim

    return ","


def detect_has_header(sample_text: str, delimiter: str) -> bool:
    """
    Check whether delimited text starts with a header row.
    """
    if not sample_text.strip():
        return True

    try:
        sniffer = csv.Sniffer()
        return bool(sniffer.has_header(sample_text[:4096]))
    except Exception:
        return True


def infer_column_types(df: pd.DataFrame) -> list[dict[str, Any]]:
    """
    Infer SQL / analytical data types and semantic types for each column in a DataFrame.
    """
    inferred: list[dict[str, Any]] = []

    for pos, col in enumerate(df.columns, start=1):
        col_name = str(col)
        series = df[col]
        non_null = series.dropna()

        data_type = "string"
        semantic_type = "text"

        if pd.api.types.is_bool_dtype(series):
            data_type = "boolean"
            semantic_type = "boolean"
        elif pd.api.types.is_integer_dtype(series):
            data_type = "integer"
            semantic_type = "numeric"
        elif pd.api.types.is_float_dtype(series):
            data_type = "float"
            semantic_type = "numeric"
        elif pd.api.types.is_datetime64_any_dtype(series):
            data_type = "datetime"
            semantic_type = "temporal"
        else:
            # Attempt parsing objects / strings
            if len(non_null) > 0:
                # Check integer
                try:
                    pd.to_numeric(non_null, downcast="integer")
                    if all(float(x).is_integer() for x in non_null if pd.notna(x)):
                        data_type = "integer"
                        semantic_type = "numeric"
                except (ValueError, TypeError, OverflowError):
                    # Check float
                    try:
                        pd.to_numeric(non_null, downcast="float")
                        data_type = "float"
                        semantic_type = "numeric"
                    except (ValueError, TypeError):
                        # Check datetime
                        try:
                            pd.to_datetime(non_null, format="mixed")
                            data_type = "datetime"
                            semantic_type = "temporal"
                        except (ValueError, TypeError):
                            data_type = "string"

        # Check semantic heuristics for identifiers
        name_lower = col_name.lower()
        if any(term in name_lower for term in ("id", "uuid", "key", "code", "guid", "ssn", "isbn")):
            semantic_type = "identifier"
        elif semantic_type == "text" and len(non_null) > 0:
            unique_ratio = len(non_null.unique()) / len(non_null)
            if unique_ratio < 0.2 and len(non_null.unique()) <= 50:
                semantic_type = "categorical"

        is_nullable = bool(series.isna().any())

        profile_summary: dict[str, Any] = {
            "total_count": int(len(series)),
            "null_count": int(series.isna().sum()),
            "unique_count": int(series.nunique(dropna=True)),
        }

        if data_type in ("integer", "float") and len(non_null) > 0:
            try:
                numeric_s = pd.to_numeric(non_null, errors="coerce").dropna()
                if len(numeric_s) > 0:
                    profile_summary["min"] = float(numeric_s.min())
                    profile_summary["max"] = float(numeric_s.max())
                    profile_summary["mean"] = float(numeric_s.mean())
            except Exception:
                pass

        inferred.append({
            "ordinal_position": pos,
            "column_name": col_name,
            "data_type": data_type,
            "semantic_type": semantic_type,
            "is_nullable": is_nullable,
            "profile_summary": profile_summary,
        })

    return inferred


def compute_sha256(content: bytes) -> str:
    """Calculate SHA-256 hexadecimal digest for raw content bytes."""
    hasher = hashlib.sha256()
    hasher.update(content)
    return hasher.hexdigest()


def parse_tabular_data(
    content: bytes,
    filename: str,
    detected_type: str,
) -> tuple[pd.DataFrame, str, str]:
    """
    Parse uploaded content into a pandas DataFrame using chunking for CSV
    and robust engines for XLSX/XLS.
    Returns: (df, encoding, delimiter)
    """
    if not content or len(content.strip()) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is empty",
        )

    # 1. Excel XLSX
    if detected_type == "zip_or_xlsx" or filename.lower().endswith(".xlsx"):
        validate_archive_safety(content)
        try:
            df = pd.read_excel(io.BytesIO(content), engine="openpyxl")
            return df, "utf-8", "excel"
        except Exception as err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to parse Excel (.xlsx) file: {err}",
            ) from err

    # 2. Legacy Excel XLS
    if detected_type == "xls" or filename.lower().endswith(".xls"):
        try:
            df = pd.read_excel(io.BytesIO(content), engine="xlrd")
            return df, "utf-8", "excel"
        except Exception as err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to parse legacy Excel (.xls) file: {err}",
            ) from err

    # 3. Delimited Text / CSV
    encoding = detect_encoding(content)
    try:
        sample_text = content[:8192].decode(encoding, errors="replace")
    except Exception:
        sample_text = content[:8192].decode("utf-8", errors="replace")
        encoding = "utf-8"

    delimiter = detect_delimiter(sample_text)

    # Read with chunking
    try:
        chunks: list[pd.DataFrame] = []
        chunk_iter = pd.read_csv(
            io.BytesIO(content),
            sep=delimiter,
            encoding=encoding,
            chunksize=10000,
            dtype=object,  # keep raw as object first to avoid type distortion
            keep_default_na=False,
        )
        for chunk in chunk_iter:
            chunks.append(chunk)

        if not chunks:
            # In case of header-only or 0 rows
            df = pd.read_csv(
                io.BytesIO(content),
                sep=delimiter,
                encoding=encoding,
                dtype=object,
                keep_default_na=False,
            )
        else:
            df = pd.concat(chunks, ignore_index=True)

        return df, encoding, delimiter
    except pd.errors.EmptyDataError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File contains no data or columns",
        ) from err
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse delimited CSV file: {err}",
        ) from err


async def ingest_dataset_file(
    db: AsyncSession,
    storage: StorageBackend,
    content: bytes,
    original_filename: str,
    user_id: uuid.UUID,
    dataset_id: uuid.UUID | None = None,
    name: str | None = None,
    description: str | None = None,
    domain: str | None = None,
    change_summary: str | None = None,
) -> tuple[Dataset, DatasetVersion, list[DatasetColumn], str, str, list[dict[str, Any]]]:
    """
    Orchestrate full ingestion workflow:
    1. Validation (magic bytes, size, archive safety, filename sanitization)
    2. Parsing (encoding, delimiter, chunked CSV, Excel)
    3. Formula injection scanning
    4. Immutable storage persistence
    5. Database record creation (Dataset, DatasetVersion, DatasetColumn)
    """
    # 1. Validate file size
    validate_file_size(content)

    # 2. Sanitize filename
    safe_filename = sanitize_filename(original_filename)

    # 3. Detect magic bytes
    detected_type = detect_magic_bytes(content)
    if detected_type == "binary_unknown":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported binary file format",
        )

    # 4. Parse tabular data
    df, encoding, delimiter = parse_tabular_data(content, safe_filename, detected_type)

    # 5. Check preview rows for formula injections (CWE-1236)
    preview_rows = df.head(50).values.tolist()
    detected_injections = check_formula_injections(preview_rows)

    # 6. Calculate checksum
    checksum = compute_sha256(content)

    # 7. Check or create Dataset
    if dataset_id is not None:
        query = select(Dataset).where(Dataset.id == dataset_id, Dataset.is_deleted == False)  # noqa: E712
        result = await db.execute(query)
        dataset = result.scalar_one_or_none()
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset with ID {dataset_id} not found",
            )
        # Determine next version number and parent
        versions_query = (
            select(DatasetVersion)
            .where(DatasetVersion.dataset_id == dataset.id)
            .order_by(DatasetVersion.version_number.desc())
        )
        versions_result = await db.execute(versions_query)
        latest_version = versions_result.scalars().first()

        version_number = (latest_version.version_number + 1) if latest_version else 1
        parent_version_id = latest_version.id if latest_version else None
    else:
        dataset_uuid = uuid.uuid4()
        dataset_name = name or os.path.splitext(safe_filename)[0].replace("_", " ").title()
        file_format = "excel" if "excel" in delimiter else "csv"

        dataset = Dataset(
            id=dataset_uuid,
            name=dataset_name,
            description=description,
            domain=domain,
            storage_uri="",  # Will be set to root storage URI or latest version URI
            format=file_format,
            owner_id=user_id,
            dataset_metadata={
                "original_filename": original_filename,
                "sanitized_filename": safe_filename,
                "detected_encoding": encoding,
                "detected_delimiter": delimiter,
                "detected_formula_injections_count": len(detected_injections),
            },
        )
        db.add(dataset)
        version_number = 1
        parent_version_id = None

    # 8. Persist raw bytes to storage backend
    dest_path = f"datasets/{dataset.id}/v{version_number}/{safe_filename}"
    storage_uri = await storage.save_file(content, dest_path)

    # If new dataset, update its primary storage_uri
    if not dataset.storage_uri:
        dataset.storage_uri = storage_uri

    # 9. Create DatasetVersion
    dataset_version = DatasetVersion(
        id=uuid.uuid4(),
        dataset_id=dataset.id,
        version_number=version_number,
        parent_version_id=parent_version_id,
        storage_uri=storage_uri,
        row_count=len(df),
        column_count=len(df.columns),
        checksum_sha256=checksum,
        change_summary=change_summary or (f"Initial ingestion of {safe_filename}" if version_number == 1 else f"Upload version {version_number}"),
    )
    db.add(dataset_version)

    # 10. Infer and save DatasetColumns
    columns_info = infer_column_types(df)
    dataset_columns: list[DatasetColumn] = []
    for col_info in columns_info:
        col_record = DatasetColumn(
            id=uuid.uuid4(),
            dataset_version_id=dataset_version.id,
            column_name=col_info["column_name"],
            ordinal_position=col_info["ordinal_position"],
            data_type=col_info["data_type"],
            semantic_type=col_info["semantic_type"],
            is_nullable=col_info["is_nullable"],
            profile_summary=col_info["profile_summary"],
        )
        db.add(col_record)
        dataset_columns.append(col_record)

    await db.commit()
    await db.refresh(dataset)
    await db.refresh(dataset_version)

    return dataset, dataset_version, dataset_columns, encoding, delimiter, detected_injections
