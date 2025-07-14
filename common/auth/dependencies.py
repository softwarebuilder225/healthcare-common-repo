import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from typing import Optional, Dict, Any
from sqlalchemy.future import select

from common.auth.jwt_utils import decode_token
from common.db.dependencies import DBSession
from common.auth.auth_service import verify_session
from common.sqlalchemy_models.user.org import Organization, OrganizationMember, OrgType, OrganizationRoleType

# OAuth2 password bearer for getting the token from Authorization header
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# Optional version that doesn't auto-error
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)

async def make_current_user_id(
    db: DBSession,
    token: str = Depends(oauth2_scheme), 
) -> Dict[str, Any]:
    """
    Extract and validate user_id from JWT token and get organization info

    Args:
        token: JWT token from Authorization header
        db: Database session

    Returns:
        Dictionary with user_id, organization, role, and org_type

    Raises:
        HTTPException: If token is invalid or expired
    """
    try:
        # Decode JWT token
        payload = decode_token(token)

        # Get user ID from sub claim
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Convert to int if stored as string
        if isinstance(user_id, str) and user_id.isdigit():
            user_id = int(user_id)

        # Extract org data from JWT (may be None if user has no active org)
        role_str = payload.get("role")
        org_type_str = payload.get("org_type")
        
        return {
            "user_id": user_id,
            "active_org_id": payload.get("active_org_id"),
            "role": OrganizationRoleType(role_str) if role_str else None,
            "org_type": OrgType(org_type_str) if org_type_str else None
        }

    except jwt.PyJWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )

async def make_optional_user_id(
    db: DBSession,
    token: str = Depends(optional_oauth2_scheme),
) -> Dict[str, Any]:
    """
    Extract and validate user_id from JWT token and get organization info, returning empty values if no valid token

    Args:
        token: JWT token from Authorization header (optional)
        db: Database session

    Returns:
        Dictionary with user info (all fields can be None if not authenticated)
    """
    if token is None:
        return {
            "user_id": None,
            "active_org_id": None,
            "role": None,
            "org_type": None
        }
        
    try:
        # Decode JWT token
        payload = decode_token(token)

        # Get user ID from sub claim
        user_id = payload.get("sub")
        if user_id is None:
            return {
                "user_id": None,
                "active_org_id": None,
                "role": None,
                "org_type": None
            }

        # Convert to int if stored as string
        if isinstance(user_id, str) and user_id.isdigit():
            user_id = int(user_id)

        # Extract org data from JWT (may be None if user has no active org)
        role_str = payload.get("role")
        org_type_str = payload.get("org_type")
        
        return {
            "user_id": user_id,
            "active_org_id": payload.get("active_org_id"),
            "role": OrganizationRoleType(role_str) if role_str else None,
            "org_type": OrgType(org_type_str) if org_type_str else None
        }

    except jwt.PyJWTError:
        return {
            "user_id": None,
            "active_org_id": None,
            "role": None,
            "org_type": None
        }

async def get_current_user(token: str = Depends(oauth2_scheme), db: DBSession = Depends()):
    """Get and validate current user from token and database session"""
    # First get the user context
    user_context = await make_current_user_id(db,token)

    # Then verify the session is active
    session = await verify_session(db, token)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Return the user from the session
    user = session.user
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user

async def get_optional_user_id(user_context: Dict[str, Any] = Depends(make_optional_user_id)) -> Optional[int]:
    """Extract just the user_id from the user context"""
    return user_context["user_id"]

async def get_optional_user_active_org_id(user_context: Dict[str, Any] = Depends(make_optional_user_id)) -> Optional[int]:
    """Extract just the organization from the user context"""
    return user_context["active_org_id"]

async def get_optional_user_active_org_role(user_context: Dict[str, Any] = Depends(make_optional_user_id)) -> Optional[OrganizationRoleType]:
    """Extract just the role from the user context"""
    return user_context["role"]

async def get_optional_user_active_org_type(user_context: Dict[str, Any] = Depends(make_optional_user_id)) -> Optional[OrgType]:
    """Extract just the org_type from the user context"""
    return user_context["org_type"]

async def get_current_user_id(user_context: Dict[str, Any] = Depends(make_current_user_id)) -> Optional[int]:
    """Extract just the user_id from the user context"""
    return user_context["user_id"]

async def get_current_user_active_org_id(user_context: Dict[str, Any] = Depends(make_current_user_id)) -> Optional[int]:
    """Extract just the organization from the user context"""
    return user_context["active_org_id"]

async def get_current_user_active_org_role(user_context: Dict[str, Any] = Depends(make_current_user_id)) -> Optional[OrganizationRoleType]:
    """Extract just the role from the user context"""
    return user_context["role"]
    
async def get_current_user_active_org_type(user_context: Dict[str, Any] = Depends(make_current_user_id)) -> Optional[OrgType]:
    """Extract just the org_type from the user context"""
    return user_context["org_type"]