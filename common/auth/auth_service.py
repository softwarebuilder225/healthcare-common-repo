# app/auth/auth_service.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, delete
from sqlalchemy.future import select
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from common.sqlalchemy.user import User, Account, Session as UserSession, VerificationToken
from common.utils.utils_email import normalize_email

import logging
logger = logging.getLogger(__name__)


async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
    """Get user by email asynchronously"""
    # Normalize email address
    normalized_email = normalize_email(email)
    
    result = await db.execute(
        select(User).filter(User.email == normalized_email)
    )
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: int) -> Optional[User]:
    """Retrieve a user by ID asynchronously"""
    result = await db.execute(select(User).filter(User.id == user_id))
    return result.scalars().first()


async def create_user(
    db: AsyncSession, 
    email: str, 
    password: Optional[str] = None, 
    name: Optional[str] = None,
    image: Optional[str] = None,
    email_verified_dt: Optional[datetime] = None
) -> User:
    """Create a new user asynchronously"""
    is_verified = email_verified_dt is not None
    user = User(
        email=email,
        password=password,
        name=name,
        image=image,
        email_verified_dt=email_verified_dt,
        is_email_verified=is_verified
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str, pwd_context) -> Optional[User]:
    """Verify email/password combination asynchronously"""
    user = await get_user_by_email(db, email)
    if not user or not user.password:
        return None
    if not pwd_context.verify(password, user.password):
        return None
    return user


async def get_user_accounts(db: AsyncSession, user_id: int):
    """Get all OAuth accounts linked to a user asynchronously"""
    result = await db.execute(select(Account).filter(Account.user_id == user_id))
    return result.scalars().all()


async def get_account_by_provider(db: AsyncSession, user_id: int, provider: str):
    """Get specific OAuth account by provider asynchronously"""
    result = await db.execute(
        select(Account).filter(
            and_(Account.user_id == user_id, Account.provider == provider)
        )
    )
    return result.scalars().first()


async def link_oauth_account(
    db: AsyncSession,
    user_id: int,
    provider: str,
    provider_account_id: str,
    type: str,
    refresh_token: Optional[str] = None,
    access_token: Optional[str] = None,
    expires_at: Optional[int] = None,
    token_type: Optional[str] = None,
    scope: Optional[str] = None,
    id_token: Optional[str] = None,
    session_state: Optional[str] = None
) -> Account:
    """Link an OAuth account to a user asynchronously"""
    # Check if account already exists
    result = await db.execute(
        select(Account).filter(
            and_(
                Account.provider == provider,
                Account.provider_account_id == provider_account_id
            )
        )
    )
    existing_account = result.scalars().first()
    
    if existing_account:
        # Update existing account
        existing_account.user_id = user_id
        existing_account.refresh_token = refresh_token
        existing_account.access_token = access_token
        existing_account.expires_at = expires_at
        existing_account.token_type = token_type
        existing_account.scope = scope
        existing_account.id_token = id_token
        existing_account.session_state = session_state
        existing_account.updated_at = datetime.utcnow()
        
        await db.commit()
        await db.refresh(existing_account)
        return existing_account
    
    # Create new account
    new_account = Account(
        user_id=user_id,
        type=type,
        provider=provider,
        provider_account_id=provider_account_id,
        refresh_token=refresh_token,
        access_token=access_token,
        expires_at=expires_at,
        token_type=token_type,
        scope=scope,
        id_token=id_token,
        session_state=session_state
    )
    
    db.add(new_account)
    await db.commit()
    await db.refresh(new_account)
    return new_account


async def create_session(
    db: AsyncSession,
    user_id: int,
    session_token: str,
    expires: datetime
) -> UserSession:
    """Create a new session for a user asynchronously"""
    db_session = UserSession(
        user_id=user_id,
        session_token=session_token,
        expires=expires
    )
    db.add(db_session)
    await db.commit()
    await db.refresh(db_session)
    return db_session


async def get_session(db: AsyncSession, session_token: str) -> Optional[UserSession]:
    """Get a session by token asynchronously"""
    result = await db.execute(
        select(UserSession).filter(
            and_(
                UserSession.session_token == session_token,
                UserSession.expires > datetime.utcnow()
            )
        )
    )
    return result.scalars().first()


async def verify_session(db: AsyncSession, session_token: str) -> Optional[UserSession]:
    """Verify a session is valid asynchronously"""
    session = await get_session(db, session_token)
    if not session or session.expires < datetime.utcnow():
        return None
    return session


async def revoke_session(db: AsyncSession, session_token: str) -> bool:
    """Revoke/delete a session asynchronously"""
    result = await db.execute(
        select(UserSession).filter(UserSession.session_token == session_token)
    )
    session = result.scalars().first()
    if not session:
        return False
    
    await db.delete(session)
    await db.commit()
    return True


async def create_verification_token(
    db: AsyncSession, 
    email: str, 
    user_data: Optional[dict] = None
) -> VerificationToken:
    """
    Create a new email verification token asynchronously
    
    Args:
        db: Database session
        email: Email to verify
        user_data: Optional user data to store for account creation after verification
        
    Returns:
        The created verification token
    """
    # Normalize email address
    normalized_email = normalize_email(email)
    
    # Delete any existing tokens for this email
    result = await db.execute(
        select(VerificationToken).filter(VerificationToken.identifier == normalized_email)
    )
    existing_tokens = result.scalars().all()
    for token in existing_tokens:
        await db.delete(token)
    
    # Create new token
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=24)
    
    db_token = VerificationToken(
        identifier=normalized_email,
        token=token,
        expires=expires,
        user_data=user_data
    )
    
    db.add(db_token)
    await db.commit()
    await db.refresh(db_token)
    return db_token


async def verify_email(db: AsyncSession, email: str, token: str) -> bool:
    """Verify an email with a token asynchronously"""
    # Find the verification token
    result = await db.execute(
        select(VerificationToken).filter(
            and_(
                VerificationToken.identifier == email,
                VerificationToken.token == token,
                VerificationToken.expires > datetime.utcnow()
            )
        )
    )
    verification = result.scalars().first()
    
    if not verification:
        return False
    
    # Update user's email_verified_dt status
    user = await get_user_by_email(db, email)
    if not user:
        return False
    
    user.email_verified_dt = datetime.now(timezone.utc)
    user.is_email_verified = True
    await db.commit()
    
    # Delete the verification token
    await db.delete(verification)
    await db.commit()
    
    return True


async def create_user_from_verification(db: AsyncSession, email: str, token: str) -> Optional[User]:
    """
    Create a user after email verification
    
    Args:
        db: Database session
        email: Verified email address
        token: Verification token
        
    Returns:
        Created user or None if verification fails
    """
    # Find the verification token
    result = await db.execute(
        select(VerificationToken).filter(
            and_(
                VerificationToken.identifier == email,
                VerificationToken.token == token,
                VerificationToken.expires > datetime.utcnow()
            )
        )
    )
    verification = result.scalars().first()
    
    if not verification or not verification.user_data:
        return None
    
    # Check if user with this email already exists
    existing_user = await get_user_by_email(db, email)
    if existing_user:
        # Delete the verification token
        await db.delete(verification)
        await db.commit()
        return None
    
    # Get stored user data
    user_data = verification.user_data
    
    # Create the user with verified email
    now = datetime.utcnow()
    user = User(
        email=email,
        password=user_data.get("password"),
        name=user_data.get("name"),
        is_email_verified=True,
        email_verified_dt=now
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    
    # Delete the verification token
    await db.delete(verification)
    await db.commit()
    
    return user


async def delete_user(db: AsyncSession, user_id: int) -> bool:
    """
    Delete a user by ID
    
    Args:
        db: Database session
        user_id: ID of the user to delete
        
    Returns:
        True if successful, False otherwise
    """
    try:
        # First delete any associated records
        # For example, verification tokens:
        await db.execute(delete(VerificationToken).where(VerificationToken.user_id == user_id))
        # And sessions:
        await db.execute(delete(UserSession).where(UserSession.user_id == user_id))
        # And OAuth accounts:
        await db.execute(delete(Account).where(Account.user_id == user_id))
        
        # Then delete the user
        result = await db.execute(delete(User).where(User.id == user_id))
        await db.commit()
        
        return result.rowcount > 0
    except Exception as e:
        await db.rollback()
        logger.error(f"Error deleting user: {e}")
        return False