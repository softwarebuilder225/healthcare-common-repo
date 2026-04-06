import jwt
import json
import base64
import secrets
from datetime import datetime, timedelta, timezone
import logging
from typing import Dict, Optional, Tuple, Any, Literal

import boto3

from common.auth.secrets import get_kms_key_arns, get_kms_public_key, invalidate_kms_arns_cache
from common.utils.config_settings import get_settings

logger = logging.getLogger(__name__)

# Import from centralized config instead of hardcoding
def get_token_config():
    """Get token configuration from centralized config"""
    try:
        from common.auth.config import TokenConstants
        return {
            "access_minutes": TokenConstants.ACCESS_TOKEN_EXPIRE_MINUTES,
            "refresh_days": TokenConstants.REFRESH_TOKEN_EXPIRE_DAYS
        }
    except ImportError:
        # Fallback to reasonable defaults for non-banking app
        logger.warning("TokenConstants not available, using fallback configuration")
        return {
            "access_minutes": 120,  # 2 hours - better for UX
            "refresh_days": 7       # 7 days
        }

TokenType = Literal["access", "refresh", "device"]


# ─────────────────────────────────────────────────────────────────────────────
# KMS JWT signing helper
# ─────────────────────────────────────────────────────────────────────────────

def _base64url_encode(data: bytes) -> str:
    """URL-safe base64 encoding without padding."""
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _jwt_json_default(obj):
    """JSON serializer for JWT payloads: datetime → Unix timestamp int."""
    if isinstance(obj, datetime):
        return int(obj.timestamp())
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def _kms_encode_jwt(payload: dict, key_arn: str) -> str:
    """
    Build and sign a JWT using AWS KMS RSASSA_PKCS1_V1_5_SHA_256 (RS256).

    PyJWT cannot delegate signing to an external service, so we construct the
    token manually:
        1. Encode header + payload as base64url JSON.
        2. Ask KMS to sign the joining string (MessageType='RAW').
        3. Append the base64url-encoded DER signature.

    The header includes a `kid` equal to the full KMS key ARN so verifiers
    can locate the correct public key unambiguously.
    """
    header  = {"alg": "RS256", "typ": "JWT", "kid": key_arn}

    header_b64  = _base64url_encode(json.dumps(header,  separators=(",", ":")).encode())
    payload_b64 = _base64url_encode(json.dumps(payload, separators=(",", ":"), default=_jwt_json_default).encode())
    signing_input = f"{header_b64}.{payload_b64}".encode()

    settings = get_settings()
    kms = boto3.client("kms", region_name=settings.ENV_REGION)

    response  = kms.sign(
        KeyId            = key_arn,
        Message          = signing_input,
        MessageType      = "RAW",
        SigningAlgorithm = "RSASSA_PKCS1_V1_5_SHA_256",
    )
    signature_b64 = _base64url_encode(response["Signature"])
    return f"{header_b64}.{payload_b64}.{signature_b64}"


def _decode_jwt_rs256(token: str, project_name: str, stage: str) -> dict:
    """
    Decode and verify an RS256 JWT.

    Looks up the public key by reading the `kid` claim from the unverified
    header, then fetches the RSA public key from the KMS cache.  On a cache
    miss for an unknown kid (e.g. just after key rotation) the SSM ARN cache
    is invalidated and one retry is attempted before raising.
    """
    try:
        unverified_header = jwt.get_unverified_header(token)
    except jwt.exceptions.DecodeError as e:
        raise jwt.PyJWTError(f"Could not decode JWT header: {e}") from e

    kid = unverified_header.get("kid")
    if not kid:
        raise jwt.PyJWTError("RS256 token is missing 'kid' in header")

    def _try_decode_with_kid(k: str) -> dict:
        public_key = get_kms_public_key(k)
        return jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            options={"leeway": 10},
        )

    try:
        return _try_decode_with_kid(kid)
    except (ValueError, Exception) as first_error:
        # kid not in cache or key ARN unrecognised — re-fetch SSM ARNs and retry once
        logger.debug(f"kid {kid} not found in cache, re-fetching SSM ARNs and retrying")
        invalidate_kms_arns_cache(project_name, stage)
        try:
            return _try_decode_with_kid(kid)
        except Exception:
            raise jwt.PyJWTError(f"RS256 verification failed for kid={kid}: {first_error}") from first_error

"""
TOKEN REFRESH STRATEGY GUIDE:

1. NORMAL TOKEN REFRESH (use refresh_access_token):
   - User's access token expires during normal browsing
   - No security events or permission changes
   - Only generates new access token, keeps same refresh token
   - Most common scenario (every 2 hours with current config)

2. PERMISSION/CONTEXT CHANGE (use create_token_pair):
   - User switches organizations (affects role/permissions)
   - User's role is updated by admin
   - User's organization membership changes
   - Generates both new access and refresh tokens with updated claims

3. SECURITY EVENTS (use refresh_token_pair with force_new_refresh=True):
   - Password change
   - Account compromise suspected
   - Logout from all devices
   - Admin forces token invalidation
   - Generates completely new token pair and invalidates old refresh token

4. INITIAL LOGIN (use create_token_pair):
   - User logs in with credentials
   - OAuth authentication completes
   - Email verification completes
   - Generates initial token pair

With current configuration (120 min access tokens):
- Users stay active for ~2 hours without any refreshes
- Proactive refresh happens in last 15 minutes of token life
- Refresh token keeps users logged in for up to 7 days
- Results in Facebook-like user experience with good security
"""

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
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Tuple[str, str, datetime, datetime]:
    """
    Create access and refresh token pair with enhanced security
    
    Args:
        data: Payload data (must include 'sub' for user_id)
        db: Database session for fetching org data
        device_fingerprint: Browser/device fingerprint for binding
        ip_address: Client IP address for session tracking
        user_agent: User agent string for session tracking
    
    Returns:
        Tuple of (access_token, refresh_token, access_expires, refresh_expires)
    """
    project_name, stage = get_project_and_stage()
    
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
    
    # Use centralized configuration
    token_config = get_token_config()
    
    # Calculate expiration times
    now = datetime.now(timezone.utc)
    access_expires = now + timedelta(minutes=token_config["access_minutes"])
    refresh_expires = now + timedelta(days=token_config["refresh_days"])
    
    logger.info(f"Creating tokens with {token_config['access_minutes']} min access, {token_config['refresh_days']} day refresh")
    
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
    
    # Encode tokens using KMS RS256
    kms_key_arns  = get_kms_key_arns(project_name, stage)
    current_key_arn = (kms_key_arns or {}).get("current", "")

    if not current_key_arn:
        raise ValueError("KMS current key ARN is not available")

    access_token  = _kms_encode_jwt(access_payload,  current_key_arn)
    refresh_token = _kms_encode_jwt(refresh_payload, current_key_arn)
    
    # Create Session Tracking Record
    if db and "sub" in data:
        try:
            from common.sqlalchemy_models.user.auth_tokens import TokenSession         
            user_id = int(data["sub"])
            
            # Create session record
            session = TokenSession(
                user_id=user_id,
                access_jti=access_jti,
                refresh_jti=refresh_jti,
                expires_at=access_expires,  # Access token expiry
                refresh_expires_at=refresh_expires,  # Refresh token expiry
                device_fingerprint=device_fingerprint,
                ip_address=ip_address,
                user_agent=user_agent,
                is_active="active",
                created_at=now,
                created_by=user_id
            )
            
            db.add(session)
            await db.commit()
            
            logger.info(f"Created session record for user {user_id}, access_jti: {access_jti}")
            
        except Exception as e:
            logger.error(f"Failed to create session record for user {data.get('sub')}: {str(e)}")
            # Don't fail token creation if session creation fails
            try:
                await db.rollback()
            except:
                pass
    
    return access_token, refresh_token, access_expires, refresh_expires

def decode_token(
    token: str, 
    expected_type: Optional[TokenType] = None,
    verify_signature: bool = True
) -> Dict[str, Any]:
    """
    Decode and verify a JWT token with type checking
    
    Args:
        token: The JWT token string
        expected_type: Expected token type ("access", "refresh", "device")
        verify_signature: Whether to verify the signature
    
    Returns:
        Decoded token payload
    
    Raises:
        jwt.PyJWTError: If token is invalid
        ValueError: If token type doesn't match expected
    """
    project_name, stage = get_project_and_stage()

    if not verify_signature:
        # Debugging path – decode without verification
        payload = jwt.decode(token, options={"verify_signature": False})
    else:
        payload = _decode_jwt_rs256(token, project_name, stage)
    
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

async def refresh_access_token(
    refresh_token: str,
    db=None,
    device_fingerprint: Optional[str] = None
) -> Optional[Tuple[str, str, datetime, datetime]]:
    """
    Create new access token using refresh token (keep refresh token unchanged)
    
    Args:
        refresh_token: Valid refresh token
        db: Database session
        device_fingerprint: Current device fingerprint
    
    Returns:
        Tuple of (new_access_token, same_refresh_token, access_expires, refresh_expires)
    
    Raises:
        jwt.PyJWTError: If refresh token is invalid
        ValueError: If device fingerprint doesn't match
    """
    try:
        # Decode and validate refresh token
        payload = decode_token(refresh_token, expected_type="refresh")
        
        # Verify device fingerprint if present
        if device_fingerprint and not verify_device_fingerprint(payload, device_fingerprint):
            raise ValueError("Device fingerprint mismatch")
        
        # Get user data for new access token
        user_data = {"sub": payload["sub"]}
        
        # Add organization data if available
        if db:
            try:
                from common.auth.auth_service import get_user_active_org_data
                user_id = int(payload["sub"])
                org_data = await get_user_active_org_data(db, user_id)
                user_data.update(org_data)
            except Exception as e:
                logger.warning(f"Could not fetch org data for token refresh: {str(e)}")
        
        # Create only new access token
        project_name, stage = get_project_and_stage()

        # Use centralized configuration
        token_config = get_token_config()
        
        # Generate new access token
        access_jti = secrets.token_hex(16)
        now = datetime.now(timezone.utc)
        access_expires = now + timedelta(minutes=token_config["access_minutes"])
        refresh_expires = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        
        # Create new access token payload
        access_payload = {
            **user_data,
            "type": "access",
            "jti": access_jti,
            "iat": now,
            "exp": access_expires,
            "refresh_jti": payload["jti"],  # Link to existing refresh token
        }
        
        # Add device fingerprint if provided
        if device_fingerprint:
            access_payload["device"] = device_fingerprint
        
        # Encode new access token via KMS RS256
        kms_key_arns    = get_kms_key_arns(project_name, stage)
        current_key_arn = (kms_key_arns or {}).get("current", "")

        if not current_key_arn:
            raise ValueError("KMS current key ARN is not available")

        new_access_token = _kms_encode_jwt(access_payload, current_key_arn)
        
        # UPDATE SESSION WITH NEW ACCESS TOKEN JTI ATOMICALLY
        if db and payload.get("jti"):  # refresh token JTI
            try:
                from common.sqlalchemy_models.user.auth_tokens import TokenSession
                from sqlalchemy import update, and_
                
                refresh_jti = payload["jti"]
                
                # Better error handling for session update
                update_result = await db.execute(
                    update(TokenSession)
                    .where(
                        and_(
                            TokenSession.refresh_jti == refresh_jti,
                            TokenSession.is_active == "active"
                        )
                    )
                    .values(
                        access_jti=access_jti,
                        expires_at=access_expires,
                        device_fingerprint=device_fingerprint,  # UPDATE device fingerprint on refresh
                        updated_at=now
                    )
                    .returning(TokenSession.access_jti, TokenSession.expires_at, TokenSession.user_id)
                )
                
                result = update_result.fetchone()
                if not result:
                    logger.info(f"No active session found for refresh_jti: {refresh_jti}")
                    return
                
                old_access_jti, old_expires_at, user_id = result
                await db.commit()
                logger.info(f"Updated session for user {payload['sub']}, new access_jti: {access_jti}")
                
                # BLACKLIST THE OLD ACCESS TOKEN FOR SECURITY
                if old_access_jti and old_access_jti != access_jti:
                    try:
                        from common.auth.token_blacklist import blacklist_token
                        
                        # Only blacklist if the old token hasn't expired yet
                        if old_expires_at > now:
                            await blacklist_token(
                                db, old_access_jti, user_id, old_expires_at, 
                                "token_refresh", token_type="access"
                            )
                            logger.debug(f"Blacklisted old access token during refresh")
                        
                    except Exception as blacklist_error:
                        logger.warning(f"Failed to blacklist old access token: {str(blacklist_error)}")
                        # Don't fail the refresh operation if blacklisting fails
                    
            except ValueError:
                # Re-raise session not found errors
                raise
            except Exception as e:
                logger.error(f"Failed to update session record during refresh: {str(e)}")
                try:
                    await db.rollback()
                except:
                    pass
                raise ValueError(f"Session update failed: {str(e)}")
        
        return new_access_token, refresh_token, access_expires, refresh_expires
        
    except (jwt.PyJWTError, ValueError) as e:
        logger.warning(f"Token refresh failed: {str(e)}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error in token refresh: {str(e)}")
        return None

async def refresh_token_pair(
    refresh_token: str,
    db=None,
    device_fingerprint: Optional[str] = None,
    force_new_refresh: bool = False
) -> Optional[Tuple[str, str, datetime, datetime]]:
    """
    Create new token pair using refresh token
    
    Args:
        refresh_token: Valid refresh token
        db: Database session
        device_fingerprint: Current device fingerprint
        force_new_refresh: Force generation of new refresh token (for security events)
    
    Returns:
        Tuple of (new_access_token, refresh_token, access_expires, refresh_expires)
    
    Raises:
        jwt.PyJWTError: If refresh token is invalid
        ValueError: If device fingerprint doesn't match
    """
    if force_new_refresh:
        # For security events (password change, logout all devices, etc.)
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
            
            # Verify device fingerprint if present
            if device_fingerprint and not verify_device_fingerprint(payload, device_fingerprint):
                raise ValueError("Device fingerprint mismatch")
            
            # Create completely new token pair
            user_data = {"sub": payload["sub"]}
            
            # BLACKLIST THE OLD REFRESH TOKEN (security event)
            if db:
                try:
                    from common.auth.token_blacklist import blacklist_token
                    user_id = int(payload["sub"])
                    old_refresh_jti = payload["jti"]
                    old_expires_at = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
                    
                    await blacklist_token(
                        db, old_refresh_jti, user_id, old_expires_at, 
                        "security_event_refresh", token_type="refresh"
                    )
                    logger.info(f"Blacklisted old refresh token during security event")
                    
                except Exception as blacklist_error:
                    logger.warning(f"Failed to blacklist old refresh token: {str(blacklist_error)}")
            
            return await create_token_pair(user_data, db, device_fingerprint)
            
        except Exception as e:
            logger.error(f"Failed to create new token pair: {str(e)}")
            return None
    else:
        # Normal refresh - only generate new access token
        return await refresh_access_token(refresh_token, db, device_fingerprint)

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


def set_auth_cookies(response, access_token: str, refresh_token: str, access_expires: datetime, refresh_expires: datetime):
    """
    Set authentication cookies on a FastAPI response.
    
    Args:
        response: FastAPI Response object (JSONResponse)
        access_token: JWT access token
        refresh_token: JWT refresh token  
        access_expires: Access token expiration datetime
        refresh_expires: Refresh token expiration datetime
    """
    from common.utils.config_settings import get_settings
    settings = get_settings()
    
    # Calculate max_age from expiration times
    now = datetime.now(timezone.utc)
    access_max_age = max(0, int((access_expires - now).total_seconds()))
    refresh_max_age = max(0, int((refresh_expires - now).total_seconds()))
    
    # Set access token cookie
    response.set_cookie(
        key="kitsa_access_token",
        value=access_token,
        httponly=True,
        secure=False if settings.RUN_LOCAL else True,
        samesite="lax",
        max_age=access_max_age,
        path="/"
    )
    
    # Set refresh token cookie
    response.set_cookie(
        key="kitsa_refresh_token",
        value=refresh_token,
        httponly=True,
        secure=False if settings.RUN_LOCAL else True,
        samesite="lax",
        max_age=refresh_max_age,
        path="/"
    )