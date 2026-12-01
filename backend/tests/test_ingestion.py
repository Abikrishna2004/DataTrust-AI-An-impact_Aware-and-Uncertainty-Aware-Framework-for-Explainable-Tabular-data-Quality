import io
import zipfile
import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dataset import Dataset, DatasetVersion
from app.storage.local import LocalStorageBackend
from app.utils.file_validation import (
    check_formula_injections,
    detect_magic_bytes,
    sanitize_filename,
    sanitize_formula_value,
    validate_archive_safety,
    validate_file_size,
)


async def get_auth_token(client: AsyncClient, email: str = "analyst@datatrust.org") -> str:
    """Helper to register and login a user and return access token."""
    await client.post(
        "/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "Test User"},
    )
    res = await client.post(
        "/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_upload_and_preview_csv(client: AsyncClient) -> None:
    """Test full upload -> get -> preview pipeline with standard CSV."""
    token = await get_auth_token(client, "user_csv@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    csv_content = b"id,patient_name,age,admission_date\n1,Alice,29,2026-01-15\n2,Bob,45,2026-02-10\n"
    files = {"file": ("patients.csv", csv_content, "text/csv")}
    data = {"name": "Patient Records", "domain": "healthcare"}

    # 1. Upload
    upload_res = await client.post("/datasets/upload", headers=headers, files=files, data=data)
    assert upload_res.status_code == 201
    upload_data = upload_res.json()

    dataset_id = upload_data["dataset"]["id"]
    version_id = upload_data["version"]["id"]
    assert upload_data["dataset"]["name"] == "Patient Records"
    assert upload_data["version"]["version_number"] == 1
    assert upload_data["version"]["row_count"] == 2
    assert upload_data["version"]["column_count"] == 4
    assert len(upload_data["columns"]) == 4

    col_names = [col["column_name"] for col in upload_data["columns"]]
    assert col_names == ["id", "patient_name", "age", "admission_date"]

    # 2. Get Dataset Detail
    get_res = await client.get(f"/datasets/{dataset_id}", headers=headers)
    assert get_res.status_code == 200
    detail = get_res.json()
    assert detail["id"] == dataset_id
    assert len(detail["versions"]) == 1
    assert detail["versions"][0]["id"] == version_id

    # 3. Preview Dataset
    preview_res = await client.get(f"/datasets/{dataset_id}/preview", headers=headers)
    assert preview_res.status_code == 200
    preview = preview_res.json()
    assert preview["headers"] == ["id", "patient_name", "age", "admission_date"]
    assert len(preview["rows"]) == 2
    assert preview["total_rows"] == 2
    assert preview["detected_delimiter"] == ","


@pytest.mark.asyncio
async def test_version_lineage_chain(client: AsyncClient) -> None:
    """Test uploading version 1 and subsequent version 2 with parent linkage."""
    token = await get_auth_token(client, "user_versioning@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    # Upload v1
    v1_content = b"id,val\n1,10\n2,20\n"
    v1_res = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("data_v1.csv", v1_content, "text/csv")},
        data={"name": "Linear Data"},
    )
    assert v1_res.status_code == 201
    v1_data = v1_res.json()
    dataset_id = v1_data["dataset"]["id"]
    v1_id = v1_data["version"]["id"]
    assert v1_data["version"]["version_number"] == 1
    assert v1_data["version"]["parent_version_id"] is None

    # Upload v2
    v2_content = b"id,val,val_cleaned\n1,10,10.0\n2,20,20.0\n3,30,30.0\n"
    v2_res = await client.post(
        f"/datasets/{dataset_id}/versions",
        headers=headers,
        files={"file": ("data_v2.csv", v2_content, "text/csv")},
        data={"change_summary": "Added row 3 and cleaned column"},
    )
    assert v2_res.status_code == 201
    v2_data = v2_res.json()
    assert v2_data["version"]["version_number"] == 2
    assert v2_data["version"]["parent_version_id"] == v1_id
    assert v2_data["version"]["row_count"] == 3
    assert v2_data["version"]["column_count"] == 3

    # Check dataset detail returns both versions descending
    get_res = await client.get(f"/datasets/{dataset_id}", headers=headers)
    assert get_res.status_code == 200
    versions = get_res.json()["versions"]
    assert len(versions) == 2
    assert versions[0]["version_number"] == 2
    assert versions[1]["version_number"] == 1


@pytest.mark.asyncio
async def test_wrong_encoding_handling(client: AsyncClient) -> None:
    """Test reading file with non-UTF-8 Latin-1 accented characters."""
    token = await get_auth_token(client, "user_encoding@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    # "city,specialty\nMünchen,Café\nZürich,Präzision\n" encoded as latin-1
    text_latin1 = "city,specialty\nMünchen,Café\nZürich,Präzision\n"
    latin1_bytes = text_latin1.encode("iso-8859-1")

    upload_res = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("international.csv", latin1_bytes, "text/csv")},
    )
    assert upload_res.status_code == 201
    dataset_id = upload_res.json()["dataset"]["id"]

    preview_res = await client.get(f"/datasets/{dataset_id}/preview", headers=headers)
    assert preview_res.status_code == 200
    preview = preview_res.json()
    assert len(preview["rows"]) == 2
    # Verify characters München and Zürich are parsed
    assert any("München" in str(row) for row in preview["rows"])


@pytest.mark.asyncio
async def test_mixed_delimiters_detection(client: AsyncClient) -> None:
    """Test automatic delimiter detection across semicolon, tab, and pipe."""
    token = await get_auth_token(client, "user_delims@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    # Semicolon
    semi_csv = b"item;price;qty\napple;1.5;10\nbanana;0.8;25\n"
    res_semi = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("semi.csv", semi_csv, "text/csv")},
    )
    assert res_semi.status_code == 201
    assert res_semi.json()["detected_delimiter"] == ";"

    # Tab
    tab_csv = b"item\tprice\tqty\napple\t1.5\t10\nbanana\t0.8\t25\n"
    res_tab = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("tab.csv", tab_csv, "text/csv")},
    )
    assert res_tab.status_code == 201
    assert res_tab.json()["detected_delimiter"] == "\t"

    # Pipe
    pipe_csv = b"item|price|qty\napple|1.5|10\nbanana|0.8|25\n"
    res_pipe = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("pipe.csv", pipe_csv, "text/csv")},
    )
    assert res_pipe.status_code == 201
    assert res_pipe.json()["detected_delimiter"] == "|"


@pytest.mark.asyncio
async def test_empty_file_rejection(client: AsyncClient) -> None:
    """Test that empty 0-byte file is rejected with 400 Bad Request."""
    token = await get_auth_token(client, "user_empty@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    empty_res = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty_res.status_code == 400
    assert "empty" in empty_res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_header_only_file(client: AsyncClient) -> None:
    """Test that a header-only file is valid schema with 0 rows."""
    token = await get_auth_token(client, "user_header@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    header_csv = b"col_a,col_b,col_c\n"
    res = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("headers_only.csv", header_csv, "text/csv")},
    )
    assert res.status_code == 201
    data = res.json()
    assert data["version"]["row_count"] == 0
    assert data["version"]["column_count"] == 3
    assert len(data["columns"]) == 3


@pytest.mark.asyncio
async def test_oversized_file_rejection() -> None:
    """Test file size limit check directly."""
    # 50MB limit
    oversized = b"x" * (50 * 1024 * 1024 + 1)
    with pytest.raises(HTTPException) as exc:
        validate_file_size(oversized, max_bytes=50 * 1024 * 1024)
    assert "exceeds" in str(exc.value.detail).lower()


@pytest.mark.asyncio
async def test_malicious_filename_sanitization(client: AsyncClient) -> None:
    """Test path traversal sequences in filename are sanitized."""
    token = await get_auth_token(client, "user_path@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    traversal_filename = "../../../../etc/passwd..csv"
    res = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": (traversal_filename, b"a,b\n1,2\n", "text/csv")},
    )
    assert res.status_code == 201
    sanitized_name = res.json()["dataset"]["name"]
    assert ".." not in sanitized_name
    assert "/" not in sanitized_name
    assert "\\" not in sanitized_name


@pytest.mark.asyncio
async def test_formula_injection_cells(client: AsyncClient) -> None:
    """Test detection and sanitization of CSV/Excel formula injection (CWE-1236)."""
    token = await get_auth_token(client, "user_formula@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    # CSV with formula payloads starting with =, +, -, @
    dangerous_csv = (
        b"name,calculation,cmd\n"
        b"safe,100,normal_text\n"
        b"=SUM(A1:A10),+1+2,-cmd|' /C calc'!A0\n"
        b"@calc,safe_val,another_safe\n"
    )

    upload_res = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("formulas.csv", dangerous_csv, "text/csv")},
    )
    assert upload_res.status_code == 201
    dataset_id = upload_res.json()["dataset"]["id"]

    # Preview should sanitize and detect formulas
    preview_res = await client.get(f"/datasets/{dataset_id}/preview", headers=headers)
    assert preview_res.status_code == 200
    preview_data = preview_res.json()

    # Formula injection alerts should be reported
    assert len(preview_data["formula_injections_detected"]) > 0

    # In sanitized preview rows, dangerous cells should be prefixed with single quote
    rows = preview_data["rows"]
    row_1 = rows[1]  # The dangerous row
    assert row_1[0].startswith("'=")
    assert row_1[1].startswith("'+")
    assert row_1[2].startswith("'-")


@pytest.mark.asyncio
async def test_xlsx_macro_rejection(client: AsyncClient) -> None:
    """Test that XLSX archive containing embedded VBA macros (vbaProject.bin) is rejected."""
    token = await get_auth_token(client, "user_macro@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    # Build zip containing xl/vbaProject.bin
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", b"<Types></Types>")
        zf.writestr("xl/vbaProject.bin", b"DANGEROUS_MACRO_BYTES")
    macro_xlsx = buf.getvalue()

    res = await client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("macro_report.xlsx", macro_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert res.status_code == 400
    assert "macro" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_cross_user_dataset_access_forbidden(client: AsyncClient) -> None:
    """Verify that User B cannot access or preview User A's dataset."""
    token_a = await get_auth_token(client, "alice@datatrust.org")
    token_b = await get_auth_token(client, "bob@datatrust.org")

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Alice uploads dataset
    res_a = await client.post(
        "/datasets/upload",
        headers=headers_a,
        files={"file": ("alice_secrets.csv", b"secret_id,secret_val\n1,classified\n", "text/csv")},
    )
    assert res_a.status_code == 201
    dataset_id = res_a.json()["dataset"]["id"]

    # Bob attempts to get dataset -> 403 Forbidden
    get_res = await client.get(f"/datasets/{dataset_id}", headers=headers_b)
    assert get_res.status_code == 403

    # Bob attempts to preview dataset -> 403 Forbidden
    prev_res = await client.get(f"/datasets/{dataset_id}/preview", headers=headers_b)
    assert prev_res.status_code == 403

    # Bob attempts to add version to Alice's dataset -> 403 Forbidden
    v_res = await client.post(
        f"/datasets/{dataset_id}/versions",
        headers=headers_b,
        files={"file": ("tamper.csv", b"a,b\n1,2\n", "text/csv")},
    )
    assert v_res.status_code == 403
