from typing import Annotated, Optional, List
from fastapi import Depends, HTTPException, status, Request, WebSocket
from fastapi.security import HTTPBearer
import jwt
import secrets
import logging

from common.auth.jwt_utils import decode_token, verify_device_fingerprint, extract_token_claims
from common.sqlalchemy_models.user.org import OrgType

logger = logging.getLogger(__name__)

security = HTTPBearer(auto_error=False)

class AuthenticationError(HTTPException):
    """Custom authentication error"""
    def __init__(self, detail: str = "Authentication failed"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )

class AuthorizationError(HTTPException):
    """Custom authorization error"""
    def __init__(self, detail: str = "Insufficient permissions"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
        )

def extract_token_from_request(request: Request) -> Optional[str]:
    """
    Extract JWT token from cookie or Authorization header
    
    Priority:
    1. Cookie (kitsa_access_token)
    2. Authorization header (Bearer token)
    """
    # Try cookie first (preferred for web browsers)
    token = request.cookies.get("kitsa_access_token")
    if token:
        logger.debug("Token extracted from cookie")
        return token
    
    # Try Authorization header
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split("Bearer ")[1].strip()
        logger.debug("Token extracted from Authorization header")
        return token
    
    return None

def create_device_fingerprint(user_agent: str, ip_address: str) -> str:
    """Create a device fingerprint for token binding"""
    import hashlib
    # Make fingerprint deterministic by removing random component
    # This ensures the same user-agent + IP always produces the same fingerprint
    fingerprint_data = f"{user_agent}:{ip_address}"
    return hashlib.sha256(fingerprint_data.encode()).hexdigest()[:16]


def get_client_ip(request: Request) -> str:
    """Extract real client IP considering proxies and load balancers"""
    # Debug logging to see what headers we're receiving
    logger.debug(f"IP Headers: X-Forwarded-For={request.headers.get('x-forwarded-for')}, "
                f"X-Real-IP={request.headers.get('x-real-ip')}, "
                f"X-Client-IP={request.headers.get('x-client-ip')}")
    
    # Try X-Client-IP first (set by your Next.js middleware)
    client_ip = request.headers.get("x-client-ip")
    if client_ip and client_ip.strip():
        logger.debug(f"Using X-Client-IP: {client_ip}")
        return client_ip.strip()
    
    # Try X-Real-IP (also set by your Next.js middleware)
    real_ip = request.headers.get("x-real-ip")
    if real_ip and real_ip.strip():
        logger.debug(f"Using X-Real-IP: {real_ip}")
        return real_ip.strip()
    
    # Try X-Forwarded-For (for load balancers/CDNs before Next.js)
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for and forwarded_for.strip():
        # Take the first IP (original client IP)
        client_ip = forwarded_for.split(",")[0].strip()
        logger.debug(f"Using X-Forwarded-For first IP: {client_ip}")
        return client_ip
    
    # Fallback to direct connection IP (will be 127.0.0.1 from Next.js)
    fallback_ip = request.client.host if request.client else "unknown"
    logger.debug(f"Using fallback IP: {fallback_ip}")
    return fallback_ip

def get_user_agent(request: Request) -> str:
    """Extract user agent from request headers"""
    # First try to get the real user agent forwarded from Next.js
    real_user_agent = request.headers.get("X-User-Agent")
    if real_user_agent and real_user_agent != "unknown":
        return real_user_agent

    
    # Fallback to direct User-Agent header (which will be 'node' from Next.js)
    return request.headers.get("User-Agent", "unknown")

def extract_session_info_from_request(request: Request) -> tuple[str, str, str]:
    """Extract device fingerprint, IP address, and user agent from request"""
    device_fingerprint = create_device_fingerprint_from_request(request)
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)
    return device_fingerprint, ip_address, user_agent

def create_device_fingerprint_from_request(request: Request) -> str:
    """Create stable device fingerprint optimized for CloudFront routing
    
    Uses full User-Agent header instead of parsed browser_family for better stability.
    IP address is excluded because it changes with CloudFront routing.
    
    Components:
    - User-Agent: Full string (browser + OS + version) - very stable
    - Protocol: HTTPS/HTTP - stable per environment
    """
    import hashlib
    
    # Use full User-Agent instead of just browser_family for better uniqueness
    # This captures browser + OS + version, making it more stable and unique
    user_agent = get_user_agent(request) or "unknown"
    protocol = str(request.headers.get("X-Forwarded-Proto", "https"))
    
    components = [
        user_agent,  # Full UA string instead of just browser_family
        protocol,
    ]
    
    # Create fingerprint from stable components only
    fingerprint_data = "|".join(filter(None, components))
    return hashlib.sha256(fingerprint_data.encode('utf-8')).hexdigest()

def _extract_browser_family(user_agent: str) -> str:
    """Extract stable browser family from user agent"""
    if not user_agent or user_agent == "unknown":
        return "unknown"
    
    ua_lower = user_agent.lower()
    
    # Detect browser family (stable across versions)
    # Order matters - check most specific first
    if "edg/" in ua_lower or "edge/" in ua_lower:
        return "edge"
    elif "brave/" in ua_lower or "brave" in ua_lower:
        return "brave"
    elif "vivaldi/" in ua_lower:
        return "vivaldi"
    elif "arc/" in ua_lower or "arc" in ua_lower:
        return "arc"
    elif "chrome/" in ua_lower and "edg/" not in ua_lower:
        return "chrome" 
    elif "firefox/" in ua_lower or "fxios/" in ua_lower:
        return "firefox"
    elif "safari/" in ua_lower and "chrome/" not in ua_lower:
        return "safari"
    elif "opera/" in ua_lower or "opr/" in ua_lower or "opios/" in ua_lower:
        return "opera"
    elif "samsung" in ua_lower or "samsungbrowser" in ua_lower:
        return "samsung"
    elif "ucbrowser" in ua_lower or "uc browser" in ua_lower:
        return "uc"
    elif "miuibrowser" in ua_lower:
        return "miui"
    elif "yabrowser" in ua_lower:
        return "yandex"
    elif "duckduckgo" in ua_lower:
        return "duckduckgo"
    elif "focus" in ua_lower and "mobile" in ua_lower:
        return "firefox_focus"
    elif "crios/" in ua_lower:
        return "chrome_ios"
    elif "fxios/" in ua_lower:
        return "firefox_ios"
    elif "version/" in ua_lower and "mobile" in ua_lower and "safari" in ua_lower:
        return "safari_mobile"
    else:
        # For unrecognized browsers, return the full user agent for specificity
        return user_agent

async def authenticate_request(request: Request, require_auth: bool = True) -> Optional[dict]:
    """
    Core authentication logic for both REST and WebSocket
    
    Args:
        request: FastAPI Request object
        require_auth: Whether to raise exception if no valid token
    
    Returns:
        Decoded token payload or None
    
    Raises:
        AuthenticationError: If authentication fails and require_auth=True
    """
    token = extract_token_from_request(request)
    
    if not token:
        if require_auth:
            raise AuthenticationError("No authentication token provided")
        return None
    
    try:
        # Decode and validate access token
        payload = decode_token(token, expected_type="access")
        
        # Check if token is blacklisted (for security events like password changes)
        jti = payload.get("jti")
        if jti:
            try:
                # Import here to avoid circular dependencies
                from common.auth.token_blacklist import is_token_blacklisted
                from common.db.dependencies import get_db_session
                
                # Check blacklist using a new DB session
                async with get_db_session() as db:
                    if await is_token_blacklisted(db, jti):
                        logger.info(f"Blocked blacklisted token: {jti}")
                        raise AuthenticationError("Token has been revoked")
                        
            except ImportError:
                # Blacklist service not available, continue without checking
                logger.debug("Token blacklist service not available")
                pass
            except Exception as e:
                # Don't break authentication if blacklist check fails
                logger.warning(f"Blacklist check failed for token {jti}: {str(e)}")
                pass
        
        # Verify device fingerprint if present in token
        device_fingerprint = create_device_fingerprint_from_request(request)
        
        # Debug logging for device fingerprint
        token_device = payload.get("device")
        user_agent = get_user_agent(request)
        client_ip = get_client_ip(request)
        
        # Extract all fingerprint components for detailed logging
        browser_family = _extract_browser_family(user_agent)
        accept_language = request.headers.get("Accept-Language", "").split(",")[0].strip()
        protocol = str(request.headers.get("X-Forwarded-Proto", ""))
        
        logger.debug(f"Token device fingerprint: {token_device}")
        logger.debug(f"Current device fingerprint: {device_fingerprint}")
        logger.debug(f"User-Agent: {user_agent}")
        logger.debug(f"Client IP: {client_ip}")
        logger.debug(f"Browser family: {browser_family}")
        logger.debug(f"Accept-Language: {accept_language}")
        logger.debug(f"Protocol: {protocol}")
        
        if not verify_device_fingerprint(payload, device_fingerprint):
            # Enhanced error logging with all fingerprint components
            # IMPORTANT: Must match actual fingerprint calculation in create_device_fingerprint_from_request()
            fingerprint_components = [
                user_agent,  # ✅ Full UA string (not browser_family!)
                protocol
            ]
            fingerprint_data = "|".join(filter(None, fingerprint_components))
            
            # LOG WARNING instead of failing - CloudFront routing can cause false positives
            logger.warning(f"Device fingerprint mismatch (non-blocking) - Token: {token_device}, Current: {device_fingerprint}")
            logger.warning(f"Fingerprint calculation details:")
            logger.warning(f"  - User-Agent (full): '{user_agent}'")
            logger.warning(f"  - Browser family (for info only): '{browser_family}'")
            logger.warning(f"  - Client IP: '{client_ip}'")
            logger.warning(f"  - Protocol: '{protocol}'")
            logger.warning(f"  - Raw fingerprint data: '{fingerprint_data}'")
            logger.warning(f"  - X-User-Agent header: '{request.headers.get('X-User-Agent', 'Not present')}'")
            logger.warning(f"  - X-Client-IP header: '{request.headers.get('x-client-ip', 'Not present')}'")
            logger.warning(f"  - X-Real-IP header: '{request.headers.get('x-real-ip', 'Not present')}'")
            logger.warning(f"  - X-Forwarded-For header: '{request.headers.get('x-forwarded-for', 'Not present')}'")
            
            # SECURITY NOTE: We're allowing the request to continue despite mismatch
            # The token is still valid and properly signed. Fingerprint provides
            # additional binding but shouldn't block legitimate users.
            # Consider re-enabling strict checking if you see abuse in logs.
        
        return payload
        
    except jwt.ExpiredSignatureError:
        raise AuthenticationError("Token has expired")
    except jwt.InvalidTokenError as e:
        raise AuthenticationError(f"Invalid token: {str(e)}")
    except ValueError as e:
        raise AuthenticationError(str(e))
    except Exception as e:
        logger.error(f"Unexpected authentication error: {str(e)}")
        raise AuthenticationError("Authentication failed")

async def get_current_user_id(request: Request) -> int:
    """
    Extract current user ID from authenticated request
    
    Returns:
        User ID as integer
    
    Raises:
        AuthenticationError: If authentication fails
    """
    payload = await authenticate_request(request, require_auth=True)
    
    try:
        user_id = int(payload["sub"])
        return user_id
    except (KeyError, ValueError):
        raise AuthenticationError("Invalid user ID in token")

async def get_current_user_context(request: Request) -> dict:
    """
    Extract full user context from authenticated request
    
    Returns:
        Dict with user_id, active_org_id, role, org_type
    
    Raises:
        AuthenticationError: If authentication fails
    """
    payload = await authenticate_request(request, require_auth=True)
    
    return {
        "user_id": int(payload["sub"]),
        "active_org_id": payload.get("active_org_id"),
        "role": payload.get("role"),
        "org_type": payload.get("org_type"),
        "jti": payload.get("jti"),  # Token ID for blacklisting
    }

async def get_optional_user_context(request: Request) -> Optional[dict]:
    """
    Extract user context if authenticated, None otherwise
    
    Returns:
        User context dict or None
    """
    try:
        return await get_current_user_context(request)
    except AuthenticationError:
        return None


def is_kitsa_admin(user_context: dict) -> bool:
    """Return True when the caller is a Kitsa platform admin."""
    return (
        user_context.get("org_type") == "kitsa"
        and user_context.get("role") in ("admin", "superadmin")
    )


def require_role(allowed_roles: List[str], require_active_org: bool = True, allow_kitsa_admins: bool = False):
    """
    Decorator factory for role-based authorization
    
    Args:
        allowed_roles: List of allowed role names (superadmin, admin, member, viewer)
        require_active_org: Whether to require an active organization context
        allow_kitsa_admins: Whether to allow Kitsa admins/superadmins regardless of their role
    
    Returns:
        Dependency function that enforces role check
    """
    async def role_dependency(request: Request) -> dict:
        user_context = await get_current_user_context(request)
        user_role = user_context.get("role")
        active_org_id = user_context.get("active_org_id")
        org_type = user_context.get("org_type")
        
        # Check if active organization is required
        if require_active_org and not active_org_id:
            raise AuthorizationError("No active organization context required for this operation")
        
        # Kitsa admins and superadmins bypass role checks if allowed
        if allow_kitsa_admins and org_type == OrgType.KITSA.value and user_role in ["admin", "superadmin"]:
            return user_context
        
        # Check role authorization
        if user_role not in allowed_roles:
            org_context = f" in organization {active_org_id}" if active_org_id else ""
            raise AuthorizationError(
                f"Access denied{org_context}. Required roles: {allowed_roles}, your role: {user_role}"
            )
        
        return user_context
    
    return role_dependency

# Pre-configured role dependencies based on organization roles:
# Each organization has: superadmin > admin > member > viewer
# Note: Kitsa admins/superadmins have full access to all organization operations

# Organization superadmin access (highest privilege within an org)
# Kitsa admins/superadmins also have this access
require_org_superadmin = require_role(["superadmin"], allow_kitsa_admins=True)

# Organization admin access (admin and above)
# Kitsa admins/superadmins also have this access
require_org_admin = require_role(["admin", "superadmin"], allow_kitsa_admins=True)

# Organization member access (member and above)
# Kitsa admins/superadmins also have this access
require_org_member = require_role(["member", "admin", "superadmin"], allow_kitsa_admins=True)

# Organization viewer access (all roles - viewer and above)
# Kitsa admins/superadmins also have this access
require_org_viewer = require_role(["viewer", "member", "admin", "superadmin"], allow_kitsa_admins=True)

# Special case: Allow access without active org (for profile, auth routes, etc.)
require_any_authenticated_user = require_role(["viewer", "member", "admin", "superadmin"], require_active_org=False)

def require_kitsa_org_role(allowed_roles: List[str]):
    """
    Require specific role within a Kitsa organization
    
    Args:
        allowed_roles: List of allowed role names
    
    Returns:
        Dependency function that enforces Kitsa org role check
    """
    async def kitsa_role_dependency(request: Request) -> dict:
        user_context = await get_current_user_context(request)
        user_role = user_context.get("role")
        org_type = user_context.get("org_type")
        active_org_id = user_context.get("active_org_id")
        
        # Must have active organization
        if not active_org_id:
            raise AuthorizationError("Active organization required for this operation")
        
        # Must be in a Kitsa organization
        if org_type != OrgType.KITSA.value:
            raise AuthorizationError("Access restricted to Kitsa organization members")
        
        # Check role authorization
        if user_role not in allowed_roles:
            raise AuthorizationError(
                f"Access denied. Required Kitsa roles: {allowed_roles}, your role: {user_role}"
            )
        
        return user_context
    
    return kitsa_role_dependency

# Kitsa organization specific roles
require_kitsa_superadmin = require_kitsa_org_role(["superadmin"])
require_kitsa_admin = require_kitsa_org_role(["admin", "superadmin"])
require_kitsa_member = require_kitsa_org_role(["member", "admin", "superadmin"])
require_kitsa_viewer = require_kitsa_org_role(["viewer", "member", "admin", "superadmin"])

async def require_org_context(request: Request) -> dict:
    """
    Require user to have valid organization context
    
    Returns:
        User context with guaranteed org data
    
    Raises:
        AuthorizationError: If user has no active org
    """
    user_context = await get_current_user_context(request)
    
    if not user_context.get("active_org_id"):
        raise AuthorizationError("No active organization context")
    
    return user_context

# Type annotations for dependency injection
CurrentUserId = Annotated[int, Depends(get_current_user_id)]
CurrentUserContext = Annotated[dict, Depends(get_current_user_context)]
OptionalUserContext = Annotated[Optional[dict], Depends(get_optional_user_context)]

# Organization-level access (requires active organization)
OrgSuperAdminContext = Annotated[dict, Depends(require_org_superadmin)]
OrgAdminContext = Annotated[dict, Depends(require_org_admin)]
OrgMemberContext = Annotated[dict, Depends(require_org_member)]
OrgViewerContext = Annotated[dict, Depends(require_org_viewer)]
OrgContext = Annotated[dict, Depends(require_org_context)]

# Kitsa organization specific access
KitsaSuperAdminContext = Annotated[dict, Depends(require_kitsa_superadmin)]
KitsaAdminContext = Annotated[dict, Depends(require_kitsa_admin)]
KitsaMemberContext = Annotated[dict, Depends(require_kitsa_member)]
KitsaViewerContext = Annotated[dict, Depends(require_kitsa_viewer)]

# Authenticated user (no specific org role required)
AuthenticatedUserContext = Annotated[dict, Depends(require_any_authenticated_user)]

# WebSocket Authentication
class WebSocketAuth:
    """WebSocket authentication helper"""
    
    @staticmethod
    async def authenticate_websocket(websocket: WebSocket) -> dict:
        """
        Authenticate WebSocket connection using cookies
        
        Args:
            websocket: FastAPI WebSocket connection
        
        Returns:
            User context dict
        
        Raises:
            Exception: If authentication fails (caller should close connection)
        """
        # Extract token from cookie
        token = websocket.cookies.get("kitsa_access_token")
        if not token:
            raise Exception("No authentication token in cookie")
        
        try:
            # Decode and validate token
            payload = decode_token(token, expected_type="access")
            
            # Note: Device fingerprint verification is limited for WebSocket
            # since we don't have access to all headers consistently
            
            return {
                "user_id": int(payload["sub"]),
                "active_org_id": payload.get("active_org_id"),
                "role": payload.get("role"),
                "org_type": payload.get("org_type"),
                "jti": payload.get("jti"),
            }
            
        except jwt.ExpiredSignatureError:
            raise Exception("Token has expired")
        except jwt.InvalidTokenError as e:
            raise Exception(f"Invalid token: {str(e)}")
        except ValueError as e:
            raise Exception(str(e))
        except Exception as e:
            logger.error(f"WebSocket authentication error: {str(e)}")
            raise Exception("Authentication failed")
    
    @staticmethod
    async def require_websocket_role(websocket: WebSocket, allowed_roles: List[str]) -> dict:
        """
        Authenticate WebSocket and check role
        
        Args:
            websocket: WebSocket connection
            allowed_roles: List of allowed roles
        
        Returns:
            User context dict
        
        Raises:
            Exception: If authentication or authorization fails
        """
        user_context = await WebSocketAuth.authenticate_websocket(websocket)
        user_role = user_context.get("role")
        
        if user_role not in allowed_roles:
            raise Exception(f"Insufficient permissions. Required: {allowed_roles}, got: {user_role}")
        
        return user_context