import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from typing import Optional

from common.auth.jwt_utils import decode_token
from common.db.dependencies import DBSession
from common.auth.auth_service import verify_session

# OAuth2 password bearer for getting the token from Authorization header
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# Optional version that doesn't auto-error
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)

async def get_current_user_id(token: str = Depends(oauth2_scheme)) -> int:
    """
    Extract and validate user_id from JWT token

    Args:
        token: JWT token from Authorization header

    Returns:
        The user ID from the token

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

        return user_id

    except jwt.PyJWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )

async def get_optional_user_id(token: str = Depends(optional_oauth2_scheme)) -> Optional[int]:
    """
    Extract and validate user_id from JWT token, returning None if no valid token
    """
    try:
        # Decode JWT token
        payload = decode_token(token)

        # Get user ID from sub claim
        user_id = payload.get("sub")
        if user_id is None:
            return None

        # Convert to int if stored as string
        if isinstance(user_id, str) and user_id.isdigit():
            user_id = int(user_id)

        return user_id

    except jwt.PyJWTError:
        return None


async def get_current_user(token: str = Depends(oauth2_scheme), db: DBSession = Depends()):
    """Get and validate current user from token and database session"""
    # First get the user_id from token
    user_id = await get_current_user_id(token)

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