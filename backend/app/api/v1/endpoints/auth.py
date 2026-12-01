from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.rate_limit import login_rate_limiter
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_async_db
from app.models.user import User
from app.schemas.auth import RefreshTokenRequest, Token, UserCreate, UserLogin, UserRead

router = APIRouter()


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED, summary="Register User")
async def register(
    user_in: UserCreate,
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> User:
    """Register a new user account with Argon2 hashed password."""
    # Check duplicate email
    query = select(User).where(User.email == user_in.email.lower())
    result = await db.execute(query)
    existing_user = result.scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists",
        )

    # Hash with Argon2
    hashed_pwd = hash_password(user_in.password)

    user = User(
        email=user_in.email.lower(),
        hashed_password=hashed_pwd,
        full_name=user_in.full_name,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return user


@router.post("/login", response_model=Token, summary="User Login")
async def login(
    user_in: UserLogin,
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> Token:
    """Authenticate user with rate limiting and Argon2 password verification."""
    email_key = user_in.email.lower()

    # 1. Enforce rate limiting
    login_rate_limiter.check_rate_limit(email_key)

    # 2. Lookup user
    query = select(User).where(User.email == email_key, User.is_deleted == False)  # noqa: E712
    result = await db.execute(query)
    user = result.scalar_one_or_none()

    # 3. Verify Argon2 password
    if user is None or not verify_password(user_in.password, user.hashed_password):
        login_rate_limiter.record_failure(email_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is inactive",
        )

    # 4. Reset rate limiter on successful login
    login_rate_limiter.reset(email_key)

    # 5. Generate short-lived access token + refresh token
    access_token = create_access_token(
        subject=user.id,
        extra_claims={"email": user.email},
    )
    refresh_token = create_refresh_token(subject=user.id)

    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
    )


@router.get("/me", response_model=UserRead, summary="Get Current User Profile")
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Return profile of the currently authenticated user."""
    return current_user


@router.post("/refresh", response_model=Token, summary="Refresh Access Token")
async def refresh_token_endpoint(
    refresh_in: RefreshTokenRequest,
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> Token:
    """Exchange a valid refresh token for a new access & refresh token pair."""
    try:
        payload = decode_token(refresh_in.refresh_token)
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired refresh token: {err}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from err

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type: expected refresh token",
        )

    user_id = payload.get("sub")
    query = select(User).where(User.id == user_id, User.is_deleted == False)  # noqa: E712
    result = await db.execute(query)
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    new_access_token = create_access_token(subject=user.id, extra_claims={"email": user.email})
    new_refresh_token = create_refresh_token(subject=user.id)

    return Token(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
    )
