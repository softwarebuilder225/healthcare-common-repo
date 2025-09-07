import jwt
import secrets
from datetime import datetime, timedelta, timezone
import logging
from typing import Dict, Optional, Tuple, Any, Literal

from common.auth.secrets import get_jwt_keys
from common.utils.config_settings import get_settings

logger = logging.getLogger(__name__)

# Token Configuration
ACCESS_TOKEN_EXPIRE_MINUTES = 15      # 15 minutes - short lived
REFRESH_TOKEN_EXPIRE_DAYS = 7         # 7 days - longer lived

TokenType = Literal["access", "refresh", "device"]

def get_project_and_stage():
    """Get project name and stage from settings or environment variables"""
    settings = get_settings()
    project_name = settings.PROJECT_NAME
    stage = settings.STAGE
    
    return project_name, stage

async def create_token_pair(
    data: Dict[str, Any], 
    db=None,
    device_fingerprint: Optional[str] = None,
    algorithm: str = "HS256"
) -> Tuple[str, str, datetime, datetime]:
    """
    Create access and refresh token pair with enhanced security
    
    Args:
        data: Payload data (must include 'sub' for user_id)
        db: Database session for fetching org data
        device_fingerprint: Browser/device fingerprint for binding
        algorithm: JWT algorithm to use
    
    Returns:
        Tuple of (access_token, refresh_token, access_expires, refresh_expires)
    """
    project_name, stage = get_project_and_stage()
    jwt_keys = get_jwt_keys(project_name, stage)
    
    # Base payload
    base_payload = data.copy()
    
    # Add organization data if available
    if db and "sub" in data:
        try:
            from common.auth.auth_service import get_user_active_org_data
            user_id = int(data["sub"])
            org_data = await get_user_active_org_data(db, user_id)
            base_payload.update(org_data)
        except Exception as e:
            logger.warning(f"Could not fetch org data for token creation: {str(e)}")
    
    # Generate unique token IDs
    access_jti = secrets.token_hex(16)
    refresh_jti = secrets.token_hex(16)
    
    # Calculate expiration times
    now = datetime.now(timezone.utc)
    access_expires = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    refresh_expires = now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    
    # Create access token payload
    access_payload = {
        **base_payload,
        "type": "access",
        "jti": access_jti,
        "iat": now,
        "exp": access_expires,
        "refresh_jti": refresh_jti,  # Link to refresh token
    }
    
    # Add device fingerprint if provided
    if device_fingerprint:
        access_payload["device"] = device_fingerprint
    
    # Create refresh token payload (minimal data for security)
    refresh_payload = {
        "sub": data["sub"],
        "type": "refresh", 
        "jti": refresh_jti,
        "access_jti": access_jti,  # Link to access token
        "iat": now,
        "exp": refresh_expires,
    }
    
    if device_fingerprint:
        refresh_payload["device"] = device_fingerprint
    
    # Encode tokens
    access_token = jwt.encode(access_payload, jwt_keys["key"], algorithm=algorithm)
    refresh_token = jwt.encode(refresh_payload, jwt_keys["key"], algorithm=algorithm)
    
    return access_token, refresh_token, access_expires, refresh_expires

def decode_token(
    token: str, 
    expected_type: Optional[TokenType] = None,
    algorithm: str = "HS256", 
    verify_signature: bool = True
) -> Dict[str, Any]:
    """
    Decode and verify a JWT token with type checking
    
    Args:
        token: The JWT token string
        expected_type: Expected token type ("access", "refresh", "device")
        algorithm: JWT algorithm to use
        verify_signature: Whether to verify the signature
    
    Returns:
        Decoded token payload
    
    Raises:
        jwt.PyJWTError: If token is invalid
        ValueError: If token type doesn't match expected
    """
    project_name, stage = get_project_and_stage()
    jwt_keys = get_jwt_keys(project_name, stage)
    
    options = {"verify_signature": verify_signature}
    
    # Try current key first
    try:
        payload = jwt.decode(token, jwt_keys["key"], algorithms=[algorithm], options=options)
    except jwt.PyJWTError as e:
        # Try previous key if available
        if jwt_keys.get("previous_key"):
            try:
                payload = jwt.decode(token, jwt_keys["previous_key"], algorithms=[algorithm], options=options)
            except jwt.PyJWTError:
                pass
        raise e
    
    # Verify token type if specified
    if expected_type:
        token_type = payload.get("type")
        if token_type != expected_type:
            raise ValueError(f"Expected {expected_type} token, got {token_type}")
    
    return payload

def verify_device_fingerprint(token_payload: Dict[str, Any], current_fingerprint: str) -> bool:
    """
    Verify device fingerprint matches token
    
    Args:
        token_payload: Decoded JWT payload
        current_fingerprint: Current request's device fingerprint
    
    Returns:
        True if fingerprints match or no fingerprint in token
    """
    token_fingerprint = token_payload.get("device")
    if not token_fingerprint:
        return True  # No device binding
    
    return token_fingerprint == current_fingerprint

async def refresh_token_pair(
    refresh_token: str,
    db=None,
    device_fingerprint: Optional[str] = None
) -> Tuple[str, str, datetime, datetime]:
    """
    Create new token pair using refresh token
    
    Args:
        refresh_token: Valid refresh token
        db: Database session
        device_fingerprint: Current device fingerprint
    
    Returns:
        Tuple of (new_access_token, new_refresh_token, access_expires, refresh_expires)
    
    Raises:
        jwt.PyJWTError: If refresh token is invalid
        ValueError: If device fingerprint doesn't match
    """
    # Decode and validate refresh token
    payload = decode_token(refresh_token, expected_type="refresh")
    
    # Verify device fingerprint if present
    if device_fingerprint and not verify_device_fingerprint(payload, device_fingerprint):
        raise ValueError("Device fingerprint mismatch")
    
    # Create new token pair
    user_data = {"sub": payload["sub"]}
    
    # TODO: Add to token blacklist (implement blacklist service)
    # await blacklist_token(payload["jti"])
    
    return await create_token_pair(user_data, db, device_fingerprint)

def extract_token_claims(token: str, verify: bool = False) -> Optional[Dict[str, Any]]:
    """
    Extract claims from token without full validation (for debugging)
    
    Args:
        token: JWT token
        verify: Whether to verify signature
    
    Returns:
        Token claims or None if invalid
    """
    try:
        return decode_token(token, verify_signature=verify)
    except Exception as e:
        logger.debug(f"Could not extract token claims: {e}")
        return None