# app/auth/auth_service.py
import re
import uuid
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, delete
from sqlalchemy.future import select
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from fastapi import HTTPException, status

from common.sqlalchemy_models.user.org import Organization, OrganizationMember, OrgType, OrganizationRoleType, AdminActiveOrg
from common.sqlalchemy_models.user.user import User, Account, VerificationToken, OAuthState
from common.utils.utils_email import normalize_email

logger = logging.getLogger(__name__)

# Password validation constants
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
UPPERCASE_REGEX = re.compile(r'[A-Z]')
LOWERCASE_REGEX = re.compile(r'[a-z]')
NUMBER_REGEX = re.compile(r'[0-9]')
SPECIAL_CHAR_REGEX = re.compile(r'[!@#$%^&*(),.?":{}|<>]')


def validate_password(password: str) -> None:
    """
    Validate password according to security requirements.
    Raises HTTPException if password doesn't meet requirements.
    
    Args:
        password: The password to validate
        
    Raises:
        HTTPException: If password doesn't meet requirements
    """
    if not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password is required"
        )
    
    if len(password) < PASSWORD_MIN_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Password must be at least {PASSWORD_MIN_LENGTH} characters long"
        )
    
    if len(password) > PASSWORD_MAX_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Password must not exceed {PASSWORD_MAX_LENGTH} characters"
        )
    
    # Check for required character types
    validation_errors = []
    
    if not UPPERCASE_REGEX.search(password):
        validation_errors.append("at least one uppercase letter")
    
    if not LOWERCASE_REGEX.search(password):
        validation_errors.append("at least one lowercase letter")
    
    if not NUMBER_REGEX.search(password):
        validation_errors.append("at least one number")
    
    if not SPECIAL_CHAR_REGEX.search(password):
        validation_errors.append("at least one special character (!@#$%^&*(),.?\":{}|<>)")
    
    if validation_errors:
        error_message = f"Password must contain {', '.join(validation_errors)}"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_message
        )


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


def generate_profile_id(name: str | None) -> str:
    """
    Generate a slug-like profile_id from the user's name.
    e.g. "John Doe" -> "john-doe-a1b2c3d4"
    Falls back to "user-<uid>" if name is empty.
    """
    unique_suffix = uuid.uuid4().hex[:8]

    if name and name.strip():
        # Lowercase, replace non-alphanumeric chars with hyphens, strip leading/trailing hyphens
        slug = re.sub(r'[^a-z0-9]+', '-', name.strip().lower()).strip('-')
        return f"{slug}-{unique_suffix}"

    return f"user-{unique_suffix}"


async def create_user(
    db: AsyncSession, 
    email: str, 
    password: Optional[str] = None, 
    name: Optional[str] = None,
    image: Optional[str] = None,
    is_email_verified: bool = False
) -> Optional[User]:
    """
    Create a new user asynchronously
    
    Args:
        db: Database session
        email: User's email (will be normalized to lowercase)
        password: Hashed password
        name: User's display name
        image: User's profile image URL
        is_email_verified: Whether the email is verified
        
    Returns:
        Created user or None if email already exists
    """
    normalized_email = normalize_email(email)
    
    # Check if user already exists
    existing_user = await get_user_by_email(db, normalized_email)
    if existing_user:
        logger.info(f"User with email {normalized_email} already exists")
        return None
    
    # Set email_verified_dt automatically based on is_email_verified
    email_verified_dt = datetime.now(timezone.utc) if is_email_verified else None
    
    user = User(
        email=normalized_email,
        user_uq_id=User.generate_user_uq_id(),
        profile_id=generate_profile_id(name),
        password=password,
        name=name,
        image=image,
        is_email_verified=is_email_verified,
        email_verified_dt=email_verified_dt
    )
    
    db.add(user)
    await db.commit()
    await db.refresh(user)
    
    logger.info(f"Created new user: {user.id}, email: {normalized_email}")
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> Optional[User]:
    """Verify email/password combination asynchronously"""
    from common.auth.password_utils import verify_password
    
    user = await get_user_by_email(db, email)
    if not user or not user.password:
        return None
    
    if not verify_password(password, user.password):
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
        existing_account.updated_at = datetime.now(timezone.utc)
        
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


async def verify_email_create_user(db: AsyncSession, email: str, token: str, password: str = None) -> Optional[User]:
    normalized_email = normalize_email(email)
    logger.info(f"Verifying email for {normalized_email} with token {token}")

    # Find the verification token
    result = await db.execute(
        select(VerificationToken).filter(
            and_(
                VerificationToken.identifier == normalized_email,
                VerificationToken.token == token,
                VerificationToken.expires > datetime.now(timezone.utc)
            )
        )
    )
    verification = result.scalars().first()
    
    if not verification or not verification.user_data:
        logger.warning(f"Invalid or expired token for {normalized_email}")
        return None
    
    logger.info(f"Token is valid. Processing verification...")
    
    # Get stored user data
    user_data = verification.user_data
    
    # Create user - create_user will handle checking if user already exists
    user = await create_user(
        db=db,
        email=normalized_email,
        password=user_data.get("password") or password,  # Use provided password or from user_data
        name=user_data.get("name"),
        is_email_verified=True  # Set this to True since we're verifying the email
    )
    
    if user_data.get("org_id") and user_data.get("role"):
        # Add user to organization
        new_member = OrganizationMember(
            org_id  = user_data.get("org_id"),
            user_id = user.id,
            role    = user_data.get("role")
        )
        
        db.add(new_member)
    
    # Delete the verification token regardless of whether user was created
    await db.delete(verification)
    await db.commit()
    
    if not user:
        logger.info(f"User with email {normalized_email} already exists")
    else:
        logger.info(f"Created verified user: {user.id}, email: {normalized_email}")
    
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


async def create_oauth_state(db: AsyncSession, state: str, provider: str, redirect_uri: str, nonce: str = None):
    """Create OAuth state for CSRF protection with optional nonce for replay protection"""
    # State expires in 10 minutes
    expires = datetime.now(timezone.utc) + timedelta(minutes=10)
    
    oauth_state = OAuthState(
        state=state,
        provider=provider,
        redirect_uri=redirect_uri,
        expires=expires,
        created_at=datetime.now(timezone.utc),
        nonce=nonce
    )
    
    db.add(oauth_state)
    await db.commit()
    await db.refresh(oauth_state)
    return oauth_state


async def get_oauth_state(db: AsyncSession, state: str):
    """Get OAuth state if valid and not expired"""
    result = await db.execute(
        select(OAuthState)
        .filter(
            and_(
                OAuthState.state == state,
                OAuthState.expires > datetime.now(timezone.utc)
            )
        )
    )
    return result.scalar_one_or_none()


async def delete_oauth_state(db: AsyncSession, state: str):
    """Delete OAuth state after use"""
    await db.execute(
        delete(OAuthState).where(OAuthState.state == state)
    )
    await db.commit()


async def get_account_by_provider_id(db: AsyncSession, provider: str, provider_account_id: str):
    """Get account by provider and provider account ID"""
    result = await db.execute(
        select(Account).filter(
            and_(
                Account.provider == provider,
                Account.provider_account_id == provider_account_id
            )
        )
    )
    return result.scalar_one_or_none()


async def get_user_active_org_data(db: AsyncSession, user_id: int) -> Dict[str, Any]:
    """
    Get user's active organization data for JWT token creation.

    For Kitsa admins the active org is stored in admin_active_org (checked first).
    For regular users the active org comes from OrganizationMember.is_active.
    """
    _no_org = {"active_org_id": None, "role": None, "org_type": None, "apps": []}
    try:
        # --- 1. Check admin_active_org first (single LEFT JOIN, one DB trip) ---
        admin_query = (
            select(AdminActiveOrg.org_id, Organization)
            .outerjoin(Organization, Organization.id == AdminActiveOrg.org_id)
            .where(AdminActiveOrg.user_id == user_id)
        )
        admin_result = await db.execute(admin_query)
        admin_row = admin_result.first()

        if admin_row is not None:
            # Row exists — this is a kitsa admin. Use whichever org they last switched to.
            _, organization = admin_row
            if organization is None:
                # org_id was NULL (admin explicitly cleared active org)
                return _no_org
            # If the admin has a real membership in this org, use their actual role.
            # Otherwise fall back to ADMIN (visiting-mode override).
            membership_query = select(OrganizationMember.role).where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.org_id == organization.id
            )
            membership_result = await db.execute(membership_query)
            membership_role_row = membership_result.first()
            effective_role = membership_role_row[0].value if membership_role_row else OrganizationRoleType.ADMIN.value
            # Fetch apps for this org
            from common.sqlalchemy_models.apps.app import AppList, OrgAppAccess
            apps_query = select(AppList.app_uq_name_id).join(OrgAppAccess).where(
                OrgAppAccess.org_id == organization.id,
                OrgAppAccess.is_active == True,
                AppList.is_active == True
            )
            apps_result = await db.execute(apps_query)
            app_ids = [row[0] for row in apps_result.fetchall()]
            return {
                "active_org_id": organization.id,
                "role": effective_role,
                "org_type": organization.org_type.value,
                "apps": app_ids
            }

        # --- 2. Regular user: fall through to OrganizationMember.is_active ---
        query = select(
            Organization,
            OrganizationMember.role
        ).join(OrganizationMember).where(
            OrganizationMember.user_id == user_id,
            OrganizationMember.is_active == True
        )
        result = await db.execute(query)
        org_data = result.first()

        if org_data:
            organization, role = org_data
            from common.sqlalchemy_models.apps.app import AppList, OrgAppAccess
            apps_query = select(AppList.app_uq_name_id).join(OrgAppAccess).where(
                OrgAppAccess.org_id == organization.id,
                OrgAppAccess.is_active == True,
                AppList.is_active == True
            )
            apps_result = await db.execute(apps_query)
            app_ids = [row[0] for row in apps_result.fetchall()]
            return {
                "active_org_id": organization.id,
                "role": role.value,
                "org_type": organization.org_type.value,
                "apps": app_ids
            }

        return _no_org

    except Exception as e:
        logger.warning(f"Error getting org data for user {user_id}: {str(e)}")
        return _no_org