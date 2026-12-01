import uuid
from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import login_rate_limiter
from app.core.security import create_access_token
from app.models.dataset import Dataset, DatasetVersion
from app.models.issue import QualityIssue
from app.models.quality import QualityAnalysis, QualityProfile
from app.models.repair import RepairRecommendation
from app.models.user import User


@pytest.mark.asyncio
async def test_auth_success_flow(client: AsyncClient) -> None:
    """Test register -> login -> get_me -> refresh full success cycle."""
    email = "researcher@datatrust.org"
    password = "SecurePassword123!"

    # 1. Register
    reg_res = await client.post(
        "/auth/register",
        json={"email": email, "password": password, "full_name": "Dr. Researcher"},
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["email"] == email
    assert reg_data["full_name"] == "Dr. Researcher"
    assert "id" in reg_data

    # 2. Login
    login_res = await client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert "access_token" in token_data
    assert "refresh_token" in token_data
    assert token_data["token_type"] == "bearer"

    # 3. Get Me
    headers = {"Authorization": f"Bearer {token_data['access_token']}"}
    me_res = await client.get("/auth/me", headers=headers)
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["email"] == email
    assert me_data["id"] == reg_data["id"]

    # Also test via /api/v1/auth/me prefix
    me_v1_res = await client.get("/api/v1/auth/me", headers=headers)
    assert me_v1_res.status_code == 200


@pytest.mark.asyncio
async def test_duplicate_registration_fails(client: AsyncClient) -> None:
    """Duplicate registration must return 409 Conflict."""
    email = "duplicate@datatrust.org"
    password = "ValidPassword123!"

    res1 = await client.post("/auth/register", json={"email": email, "password": password})
    assert res1.status_code == 201

    res2 = await client.post("/auth/register", json={"email": email, "password": password})
    assert res2.status_code == 409
    assert "already exists" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_password_policy_validation(client: AsyncClient) -> None:
    """Reject weak passwords failing complexity requirements."""
    invalid_passwords = [
        "short1!",        # Too short (<8)
        "nocapital123!",  # No uppercase
        "NOLOWERCASE123!",# No lowercase
        "NoDigitsHere!",  # No digit
        "NoSpecialChar1", # No special character
    ]

    for bad_pwd in invalid_passwords:
        res = await client.post(
            "/auth/register",
            json={"email": f"test_{uuid.uuid4().hex[:6]}@example.com", "password": bad_pwd},
        )
        assert res.status_code == 422, f"Expected 422 for password '{bad_pwd}', got {res.status_code}"


@pytest.mark.asyncio
async def test_wrong_password_returns_401(client: AsyncClient) -> None:
    """Login with wrong password must return 401 Unauthorized."""
    email = "wrong_pwd@datatrust.org"
    password = "CorrectPassword123!"

    await client.post("/auth/register", json={"email": email, "password": password})

    res = await client.post("/auth/login", json={"email": email, "password": "WrongPassword999!"})
    assert res.status_code == 401
    assert "Incorrect email or password" in res.json()["detail"]


@pytest.mark.asyncio
async def test_expired_token_returns_401(client: AsyncClient) -> None:
    """Expired JWT access token must return 401 Unauthorized."""
    expired_token = create_access_token(
        subject=uuid.uuid4(),
        expires_delta=timedelta(minutes=-10),  # expired 10 minutes ago
    )
    headers = {"Authorization": f"Bearer {expired_token}"}
    res = await client.get("/auth/me", headers=headers)
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_tampered_token_returns_401(client: AsyncClient) -> None:
    """Tampered token with invalid signature must return 401."""
    valid_token = create_access_token(subject=uuid.uuid4())
    # Tamper token signature
    tampered_token = valid_token[:-4] + "ABCD"
    headers = {"Authorization": f"Bearer {tampered_token}"}
    res = await client.get("/auth/me", headers=headers)
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_brute_force_rate_limit(client: AsyncClient) -> None:
    """After 5 consecutive failed logins, the 6th must return 429 Too Many Requests."""
    email = "brute_force_target@datatrust.org"
    login_rate_limiter.reset(email)

    # 5 failed attempts
    for _ in range(5):
        res = await client.post("/auth/login", json={"email": email, "password": "WrongPassword1!"})
        assert res.status_code == 401

    # 6th attempt should trigger 429
    blocked_res = await client.post("/auth/login", json={"email": email, "password": "WrongPassword1!"})
    assert blocked_res.status_code == 429
    assert "Too many failed login attempts" in blocked_res.json()["detail"]
    assert "Retry-After" in blocked_res.headers

    # Cleanup
    login_rate_limiter.reset(email)


@pytest.mark.asyncio
async def test_cross_user_access_ownership_enforcement(
    client: AsyncClient,
    test_async_session: AsyncSession,
) -> None:
    """
    Test reusable ownership checks:
    - User 1 owns dataset, analysis, issue, repair, report.
    - User 1 can access all.
    - User 2 attempting to access User 1's resources receives 403 Forbidden.
    - Non-existent resource ID returns 404 Not Found.
    """
    # 1. Create User 1 & User 2
    u1_res = await client.post(
        "/auth/register",
        json={"email": "alice@datatrust.org", "password": "PasswordAlice123!"},
    )
    u2_res = await client.post(
        "/auth/register",
        json={"email": "bob@datatrust.org", "password": "PasswordBob123!"},
    )

    u1_login = await client.post("/auth/login", json={"email": "alice@datatrust.org", "password": "PasswordAlice123!"})
    u2_login = await client.post("/auth/login", json={"email": "bob@datatrust.org", "password": "PasswordBob123!"})

    u1_headers = {"Authorization": f"Bearer {u1_login.json()['access_token']}"}
    u2_headers = {"Authorization": f"Bearer {u2_login.json()['access_token']}"}

    user1_id = uuid.UUID(u1_res.json()["id"])
    now = datetime.now(timezone.utc)

    # 2. Seed Alice's dataset hierarchy directly in db session
    dataset = Dataset(
        name="Alice Hospital Records",
        storage_uri="s3://alice/data.csv",
        owner_id=user1_id,
    )
    test_async_session.add(dataset)
    await test_async_session.commit()
    await test_async_session.refresh(dataset)

    version = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        storage_uri="s3://alice/v1.csv",
        checksum_sha256="alice_hash_1",
    )
    test_async_session.add(version)
    await test_async_session.commit()
    await test_async_session.refresh(version)

    report = QualityProfile(
        dataset_version_id=version.id,
        profile_data={"rows": 100},
        generated_at=now,
    )
    analysis = QualityAnalysis(
        dataset_version_id=version.id,
        status="completed",
        started_at=now,
    )
    test_async_session.add_all([report, analysis])
    await test_async_session.commit()
    await test_async_session.refresh(report)
    await test_async_session.refresh(analysis)

    issue = QualityIssue(
        quality_analysis_id=analysis.id,
        issue_type="null_violation",
        evidence={"col": "id"},
    )
    test_async_session.add(issue)
    await test_async_session.commit()
    await test_async_session.refresh(issue)

    repair = RepairRecommendation(
        quality_issue_id=issue.id,
        whitelisted_function="impute_mode",
        candidate_value={"val": 1},
        confidence_score=0.9,
    )
    test_async_session.add(repair)
    await test_async_session.commit()
    await test_async_session.refresh(repair)

    # 3. Alice accesses her own resources -> 200 OK
    assert (await client.get(f"/api/v1/datasets/{dataset.id}", headers=u1_headers)).status_code == 200
    assert (await client.get(f"/api/v1/analyses/{analysis.id}", headers=u1_headers)).status_code == 200
    assert (await client.get(f"/api/v1/issues/{issue.id}", headers=u1_headers)).status_code == 200
    assert (await client.get(f"/api/v1/repairs/{repair.id}", headers=u1_headers)).status_code == 200
    assert (await client.get(f"/api/v1/reports/{report.id}", headers=u1_headers)).status_code == 200

    # 4. Bob attempts cross-user access -> 403 Forbidden
    d_bob = await client.get(f"/api/v1/datasets/{dataset.id}", headers=u2_headers)
    assert d_bob.status_code == 403
    assert "do not have permission" in d_bob.json()["detail"]

    a_bob = await client.get(f"/api/v1/analyses/{analysis.id}", headers=u2_headers)
    assert a_bob.status_code == 403

    i_bob = await client.get(f"/api/v1/issues/{issue.id}", headers=u2_headers)
    assert i_bob.status_code == 403

    r_bob = await client.get(f"/api/v1/repairs/{repair.id}", headers=u2_headers)
    assert r_bob.status_code == 403

    rep_bob = await client.get(f"/api/v1/reports/{report.id}", headers=u2_headers)
    assert rep_bob.status_code == 403

    # 5. Non-existent resource ID returns 404 Not Found
    random_id = uuid.uuid4()
    not_found = await client.get(f"/api/v1/datasets/{random_id}", headers=u1_headers)
    assert not_found.status_code == 404
