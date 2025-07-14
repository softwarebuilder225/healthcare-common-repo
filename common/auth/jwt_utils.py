import jwt
from datetime import datetime, timedelta, timezone
import logging
from typing import Dict, Optional, Tuple, Any

from common.auth.secrets import get_jwt_keys
from common.utils.config_settings import get_settings

logger = logging.getLogger(__name__)

def get_project_and_stage():
    """Get project name and stage from settings or environment variables"""
    settings = get_settings()
    project_name = settings.PROJECT_NAME
    stage = settings.STAGE
    
    return project_name, stage

async def create_access_token(
    data: Dict[str, Any], 
    db=None,
    algorithm: str = "HS256"
) -> Tuple[str, datetime]:
    """
    Create a new JWT access token with organization data
    
    Args:
        data: Payload data to include in the token (must include 'sub' for user_id)
        db: Database session for fetching org data (optional)
        algorithm: JWT algorithm to use
    
    Returns:
        Tuple of (token string, expiration datetime)
    """
    project_name, stage = get_project_and_stage()
    jwt_keys = get_jwt_keys(project_name, stage)
    
    to_encode = data.copy()
    
    # If db is provided and we have a user_id, fetch org data
    if db and "sub" in data:
        try:
            # Import here to avoid circular imports
            from common.auth.auth_service import get_user_active_org_data
            
            user_id = int(data["sub"])
            org_data = await get_user_active_org_data(db, user_id)
            to_encode.update(org_data)  # Add active_org_id, role, org_type
        except Exception as e:
            logger.warning(f"Could not fetch org data for token creation: {str(e)}")
            # Continue without org data - this is fine for users without orgs

    settings = get_settings()
    if hasattr(settings, 'ACCESS_TOKEN_EXPIRE_MINUTES'):
        expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        expire = datetime.now(timezone.utc) + timedelta(minutes=expire_minutes)
    else:
        # Default to 7 days
        expire = datetime.now(timezone.utc) + timedelta(days=7)
    
    to_encode.update({"exp": expire})
    
    # Always use the current key for signing
    encoded_jwt = jwt.encode(to_encode, jwt_keys["key"], algorithm=algorithm)
    return encoded_jwt, expire

def decode_token(
    token: str, 
    algorithm: str = "HS256", 
    verify_signature: bool = True
) -> Dict[str, Any]:
    """
    Decode and verify a JWT token
    
    Args:
        token: The JWT token string
        algorithm: JWT algorithm to use
        verify_signature: Whether to verify the signature
    
    Returns:
        Decoded token payload
    
    Raises:
        jwt.PyJWTError: If token is invalid
    """
    project_name, stage = get_project_and_stage()
    jwt_keys = get_jwt_keys(project_name, stage)
    
    # Configure options based on verify_signature flag
    options = {"verify_signature": verify_signature}
    
    # Try the current key first
    try:
        return jwt.decode(token, jwt_keys["key"], algorithms=[algorithm], options=options)
    except jwt.PyJWTError as e:
        # If there's a previous key and the current key failed, try the previous key
        if jwt_keys.get("previous_key"):
            try:
                return jwt.decode(token, jwt_keys["previous_key"], algorithms=[algorithm], options=options)
            except jwt.PyJWTError:
                # Both keys failed, re-raise the original exception
                pass
        # Re-raise the original exception
        raise e